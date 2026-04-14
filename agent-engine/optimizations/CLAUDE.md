# agent-engine/optimizations/ — Production Optimizations Tracker

## Purpose
5 production-quality optimizations that differentiate this demo. These are the
"I bring things they haven't thought of" differentiators for the interview.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| model_router.py | Route LLM calls to cheapest sufficient model (provider-aware) | ✅ | Step 7 |
| prompt_cache.py | Build Anthropic cache_control prefix | ✅ | Step 8 |
| cost_tracker.py | Per-call token logging + savings calculation (multi-provider) | ✅ | Step 9 |
| eval_judge.py | LLM-as-judge auto-scoring of reports | ✅ | Step 15 |
| dead_letter.py | Failed run capture + error classification | ✅ | Step 16 |

## Estimated Cost Impact

| Optimization | Mechanism | Estimated Savings |
|-------------|-----------|-------------------|
| Model routing | Fast model for simple tasks, quality model only when needed | 60-70% |
| Prompt caching | Cache static system prompt + tool schemas (Anthropic only) | 60-80% on input |
| Combined | Both applied to research node | ~75% vs naive |
| Dead letter | Prevents infinite retries of unfixable errors | Cost containment |
| Eval judge | Auto-flags bad reports before human review | Quality assurance |

## Model Router Logic
All model names come from config.py — none hardcoded here.
The router is provider-aware: picks the `_gemini` variant of each setting when `LLM_PROVIDER=google`.

```
Task Type          → Anthropic model (env)              → Gemini model (env)
tool_selection     → MODEL_TOOL_SELECTION                → MODEL_TOOL_SELECTION_GEMINI
data_extraction    → MODEL_DATA_EXTRACTION               → MODEL_DATA_EXTRACTION_GEMINI
report_generation  → MODEL_REPORT_GENERATION             → MODEL_REPORT_GENERATION_GEMINI
eval_judging       → MODEL_EVAL_JUDGE                    → MODEL_EVAL_JUDGE_GEMINI
default            → MODEL_DEFAULT                       → MODEL_DEFAULT_GEMINI
```

When `ENABLE_MODEL_ROUTING=false`, all tasks use the provider's default model.

## Prompt Cache Structure (Anthropic only — skipped for Gemini)
```python
# Cached (static across all calls):
system_prompt = agent_identity + tool_instructions + safety_guidelines

# Not cached (dynamic per call):
user_content = client_brief + research_data + memory_context
```

## CostTracker Summary Output
Baseline model is selected dynamically from config — never hardcoded:
- `LLM_PROVIDER=anthropic` → baseline is `MODEL_DEFAULT` (Sonnet)
- `LLM_PROVIDER=google`    → baseline is `MODEL_DEFAULT_GEMINI` (gemini-1.5-pro)

```python
{
    "total_cost_usd": 0.003,
    "baseline_cost_usd": 0.015,  # cost if all calls used the provider's top model, no caching
    "savings_usd": 0.012,
    "savings_percentage": 80,
    "cache_hit_rate": 0.85,      # always 0.0 for Gemini
    "model_breakdown": {
        "gemini-2.0-flash": {"calls": 3, "input_tokens": 5000, "output_tokens": 800},
        "gemini-1.5-pro":   {"calls": 1, "input_tokens": 3000, "output_tokens": 1500}
    }
}
```

## Dead Letter Queue Error Types
- `auth_expired` — API key invalid/expired
- `rate_limited` — 429 from LLM API
- `llm_error` — Non-retryable LLM error (invalid request, content policy)
- `timeout` — Tool or LLM call exceeded timeout
- `unknown` — Unclassified error

## Eval Judge Dimensions (1-5 scale)
- **completeness**: Did the report cover all key areas?
- **actionability**: Are recommendations specific and actionable?
- **accuracy**: Is the data consistent with research inputs?
- **clarity**: Is the writing clear and well-structured?
- **overall**: Weighted average (equal weights)

## Maintainability Rules
- All thresholds (eval_min, flag_threshold, cost_alert) from config.py
- All model names from config.py — never hardcoded in optimizer files
- Baseline model from config.py — `_baseline_model()` reads `settings.llm_provider`
- CostTracker is stateful per run — instantiated in state, not global
- Dead letter classification is deterministic (no LLM used for classification)
- eval_judge.py uses `settings.llm_eval_max_tokens` — not hardcoded

## Dependencies
- model_router.py: Depends on config.py
- prompt_cache.py: Depends on prompts/manager.py, config.py
- cost_tracker.py: Depends on config.py
- eval_judge.py: Depends on llm/, prompts/manager.py, tracing/langfuse_client.py, config.py, db/client.py
- dead_letter.py: Depends on db/client.py, config.py
