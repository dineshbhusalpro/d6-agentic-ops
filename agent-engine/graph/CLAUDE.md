# agent-engine/graph/ — LangGraph Workflow Tracker

## Purpose
LangGraph StateGraph orchestration. Defines the 3-node workflow with human-in-the-loop
interrupt. Manages state transitions and event emission.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| workflow.py | StateGraph definition + compilation | ✅ | Step 14 |
| state.py | OnboardingState TypedDict | ✅ | Step 14 |
| nodes/research.py | Research node — LLM + tools | ✅ | Step 14 |
| nodes/approve.py | Human-in-the-loop interrupt | ✅ | Step 14 |
| nodes/report.py | Report generation node | ✅ | Step 14 |

## Graph Flow
```
START
  ↓
research_node
  - Load prompt via PromptManager
  - Route model via ModelRouter (→ fast model for active provider)
  - Build cacheable prefix via PromptCache (Anthropic only)
  - Call LLM with 4 tools via llm.call_llm()
  - Loop up to MAX_TOOL_TURNS_PER_RESEARCH times (from config)
  - Store results as embeddings in pgvector
  - Emit tool_called / tool_result SSE events
  - Log cost via CostTracker
  - Langfuse span: "{llm_provider}-research-turn-N"
  ↓
approve_node  ← interrupt_before here
  - Emit approval_required SSE event
  - PAUSE — wait for POST /approve/{run_id}
  - Resume with approved: bool, feedback: str
  ↓ (if approved)
report_node
  - Retrieve time-decayed memories from pgvector
  - Load report prompt via PromptManager
  - Route model via ModelRouter (→ quality model for active provider)
  - Call LLM via llm.call_llm() with LLM_REPORT_MAX_TOKENS
  - Run LLM-as-judge eval (with LLM_EVAL_MAX_TOKENS)
  - Log cost via CostTracker
  - Emit report SSE events
  - Langfuse span: "{llm_provider}-report"
  ↓
END
```

## OnboardingState Shape
```python
class OnboardingState(TypedDict):
    client_name: str             # "Nike"
    run_id: str                  # UUID string
    research: Optional[dict]     # Raw research output from LLM
    tool_calls: list[dict]       # [{tool, input, output, duration_ms}]
    approved: Optional[bool]     # None until approval received
    feedback: Optional[str]      # Human feedback text
    memories_stored: list[dict]  # Embeddings stored this run
    memories_retrieved: list[dict]  # Memories retrieved for report
    report: Optional[dict]       # Structured report output
    eval_scores: Optional[dict]  # {completeness, actionability, accuracy, clarity, overall}
    status: str                  # Current workflow status
    events: list[dict]           # SSE events queue (consumed by /stream)
    cost_tracker: dict           # Token counts + model usage per call
```

## Node Rules (apply to all 3 nodes)
1. Load prompts via PromptManager (never inline text)
2. Get model via ModelRouter (never hardcode model name)
3. Import `call_llm` from `llm` package — never import provider clients directly
4. Wrap LLM calls in Langfuse traces (span name includes `settings.llm_provider`)
5. Log cost via CostTracker
6. Emit SSE events to state.events list
7. Handle errors with try/except → dead letter queue on permanent failure

## Config Keys Used by Nodes
| Key | Used in | Default |
|-----|---------|---------|
| `MAX_TOOL_TURNS_PER_RESEARCH` | research.py while loop | 6 |
| `LLM_REPORT_MAX_TOKENS` | report.py call_llm | 8096 |
| `LLM_EVAL_MAX_TOKENS` | eval_judge.py call_llm | 1024 |
| `LLM_DEFAULT_MAX_TOKENS` | llm/claude.py, llm/gemini.py default | 4096 |

## Maintainability Rules
- workflow.py only defines graph structure — no business logic
- Each node is self-contained in its own file
- State is the only communication channel between nodes
- Events list is append-only (nodes add, API drains)

## Dependencies
- Depends on: llm/, tools/registry.py, prompts/manager.py, optimizations/*, memory/*, tracing/
- Called by: api/routes.py
