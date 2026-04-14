# agent-engine/ — Python AI Layer Tracker

## Purpose
FastAPI server hosting the LangGraph agentic workflow. "The brain" — thinks, reasons,
remembers, and optimizes. Owns all AI logic, observability, memory, and cost tracking.
Supports multiple LLM providers (Anthropic Claude, Google Gemini, AWS Bedrock) via the `llm/` package.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| main.py | FastAPI entry point, port 8000 | ✅ | Step 17 |
| config.py | All Pydantic settings (models, limits, pool, timeouts) | ✅ | Step 2 |
| llm/\_\_init\_\_.py | Package entry — exports call_llm, LLMResponse | ✅ | Multi-LLM |
| llm/client.py | Provider router — bootstraps active provider at startup | ✅ | Multi-LLM |
| llm/claude.py | Anthropic Claude wrapper — routing + caching + cost (lazy import) | ✅ | Multi-LLM |
| llm/gemini.py | Google Gemini wrapper — message translation + cost (lazy import) | ✅ | Multi-LLM |
| llm/bedrock.py | AWS Bedrock Converse wrapper — message translation + asyncio.to_thread | ✅ | Multi-LLM |
| pyproject.toml | Python dependencies — provider SDKs as optional extras | ✅ | |
| Dockerfile | Python container | ✅ | Step 22 |

## Key Design Decisions
1. **PromptManager** loads all LLM text from prompts/*.txt — never inline
2. **ModelRouter** selects model per task type from config.py — never hardcoded, provider-aware
3. **CostTracker** logs every token, compares to the active provider's top model as baseline
4. **LangGraph interrupt** on approve_node — workflow pauses, resumes on POST
5. **Time-decayed memory** — cosine similarity × exp(-λ × age) for retrieval
6. **Langfuse traces** wrap every LLM call and tool execution, labelled by active provider
7. **llm/ package** — `from llm import call_llm` routes to Claude or Gemini at startup

## Architecture Flow
```
POST /run
  → create run in DB
  → start LangGraph thread (async)
  → return run_id

LangGraph thread:
  research_node → [interrupt] approve_node → report_node

GET /stream/{run_id}
  → SSE stream of events from state.events queue

POST /approve/{run_id}
  → resume LangGraph thread with approval decision
```

## LLM Provider Routing
```
.env: LLM_PROVIDER=google
  → llm/client.py imports call_gemini from llm/gemini.py
  → model_router picks gemini-* models from settings (_gemini suffix)
  → cost_tracker uses gemini-1.5-pro as baseline

.env: LLM_PROVIDER=anthropic
  → llm/client.py imports call_claude from llm/claude.py
  → model_router picks claude-* models from settings (no suffix)
  → cost_tracker uses claude-sonnet-4-20250514 as baseline

.env: LLM_PROVIDER=bedrock
  → llm/client.py imports call_bedrock from llm/bedrock.py
  → model_router picks bedrock model IDs from settings (_bedrock suffix)
  → cost_tracker uses anthropic.claude-3-5-sonnet-20241022-v2:0 as baseline
  → boto3 calls run in asyncio.to_thread() (SDK is synchronous)
```

Each provider's SDK is imported lazily — startup never fails if an unused SDK is absent.

## Maintainability Rules
- config.py is the ONLY place for settings/thresholds/model names/limits
- prompts/ is the ONLY place for LLM prompt text
- data/ is the ONLY place for mock responses
- llm/ is the ONLY place for provider-specific API code
- Every .py file starts with module docstring
- Every function has docstring + type hints

## Module Dependencies
```
main.py
  → api/routes.py
    → graph/workflow.py
      → graph/nodes/research.py
        → llm/                     ← provider selected at startup
          → llm/claude.py OR llm/gemini.py
        → tools/registry.py
        → prompts/manager.py
        → optimizations/model_router.py
        → optimizations/prompt_cache.py
        → optimizations/cost_tracker.py
        → tracing/langfuse_client.py
        → memory/store.py
      → graph/nodes/approve.py
      → graph/nodes/report.py
        → llm/
        → memory/retrieve.py
        → optimizations/eval_judge.py
          → llm/
        → optimizations/cost_tracker.py
    → db/client.py
    → optimizations/dead_letter.py
```
