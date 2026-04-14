# agent-engine/tracing/ — Langfuse Observability Tracker

## Purpose
Langfuse client setup and helper functions for creating traces, spans, and generations.
Every LLM call and tool execution is wrapped in a Langfuse trace for full observability.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| langfuse_client.py | Client setup + trace/span/generation helpers | ✅ | Step 11 |

## Full Trace Tree Structure
```
Trace: "onboard-{client_name}-{run_id}"
├── Span: "research-node"
│   ├── Generation: "claude-tool-selection" (model, tokens, cache_hit)
│   ├── Span: "tool-get_client_info" (input, output, duration_ms)
│   ├── Span: "tool-get_competitors" (input, output, duration_ms)
│   └── Span: "tool-get_market_data" (input, output, duration_ms)
├── Span: "memory-store" (content_preview, embedding_dims)
├── Span: "approval-node"
│   └── Event: "human-decision" (approved, feedback, timestamp)
├── Span: "memory-retrieve" (query, result_count, decay_applied)
├── Span: "report-node"
│   └── Generation: "claude-report" (model, tokens, cache_hit)
├── Span: "eval-judge"
│   ├── Generation: "claude-eval" (model, tokens)
│   └── Score: completeness, actionability, accuracy, clarity, overall
└── Event: "cost-summary" (actual_usd, baseline_usd, savings_pct)
```

## Langfuse Client API (langfuse_client.py)
```python
class LangfuseTracer:
    def start_trace(self, run_id: str, client_name: str) -> Trace
    def start_span(self, trace: Trace, name: str, input: dict = None) -> Span
    def end_span(self, span: Span, output: dict = None) -> None
    def log_generation(self, span: Span, name: str, model: str,
                       input_tokens: int, output_tokens: int,
                       cache_hit: bool, latency_ms: int) -> None
    def log_score(self, trace: Trace, name: str, value: float) -> None
    def log_event(self, trace: Trace, name: str, data: dict) -> None
    def end_trace(self, trace: Trace) -> None
```

## Every Generation Must Include
- model: str (which Claude model was used)
- input_tokens: int
- output_tokens: int
- latency_ms: int
- cache_hit: bool (True if response includes cache_read_input_tokens > 0)

## Maintainability Rules
- All Langfuse credentials from config.py (never hardcoded)
- tracer singleton — one client per process
- Graceful degradation — if Langfuse is unreachable, log warning but don't fail the run
- All span names use kebab-case consistently

## Dependencies
- Depends on: config.py (for Langfuse API keys + host)
- Called by: graph/nodes/*.py, optimizations/eval_judge.py
