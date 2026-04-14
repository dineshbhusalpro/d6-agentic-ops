# d6-agent-ops — Master Project Tracker

## Purpose
Working demo prototype for Senior AI Engineer interview at Digital Six Australia.
Demonstrates: LangGraph + Multi-LLM (Claude/Gemini/Bedrock) + pgvector + Langfuse + Docker + TypeScript + Python.

## Architecture Summary
```
Browser (React/Vite:5173)
  → Express API (TypeScript:3001)
    → FastAPI Agent Engine (Python:8000)
      → LangGraph Workflow (research → approve → report)
        → llm/ package (Anthropic Claude OR Google Gemini OR AWS Bedrock — set via LLM_PROVIDER)
        → pgvector (Supabase:54321)
        → Langfuse (cloud.langfuse.com)
```

## Build Order & Status

| # | Step | Layer | What | Status |
|---|------|-------|------|--------|
| 1 | Project scaffold | Both | Folders, configs, CLAUDE.md files | ✅ |
| 2 | Config | Python | config.py with Pydantic settings | ✅ |
| 3 | Database | Python | 001_init.sql, Supabase client, setup script | ✅ |
| 4 | Data layer | Python | 5 client JSONs, 4 tool data JSONs, defaults.json | ✅ |
| 5 | Prompt system | Python | PromptManager, system/node/template prompts | ✅ |
| 6 | Mock tools | Python | 4 tool functions + registry with LLM schemas | ✅ |
| 7 | Model router | Python | ModelRouter class reading from config (all providers via suffix map) | ✅ |
| 8 | Prompt cache | Python | build_cached_messages function | ✅ |
| 9 | Cost tracker | Python | CostTracker class with per-call logging + summary | ✅ |
| 10 | LLM integration | Python | llm/ package: claude.py + gemini.py + client.py router | ✅ |
| 11 | Langfuse tracing | Python | Client setup, trace/span/generation decorators | ✅ |
| 12 | Memory: store | Python | Generate embeddings + store in pgvector | ✅ |
| 13 | Memory: retrieve | Python | Semantic search with time-decay re-ranking | ✅ |
| 14 | LangGraph workflow | Python | StateGraph with 3 nodes, interrupt on approve | ✅ |
| 15 | Eval judge | Python | LLM-as-judge using eval prompt, evals table | ✅ |
| 16 | Dead letter queue | Python | Failed run capture with error classification | ✅ |
| 17 | FastAPI routes | Python | /run, /approve/{id}, /stream/{id}, /health | ✅ |
| 18 | Express proxy | TypeScript | AgentClient, 3 routes proxying to Python | ✅ |
| 19 | Frontend types + hook | TypeScript | Shared types, useSSE hook | ✅ |
| 20 | Frontend components | TypeScript | All 7 components including CostDashboard | ✅ |
| 21 | Frontend App | TypeScript | Main layout wiring everything together | ✅ |
| 22 | Dockerfiles | Both | Python Dockerfile, Node Dockerfile, frontend Dockerfile | ✅ |
| 23 | End-to-end test | Both | docker compose up, full flow working | ✅ |

## Quick Commands
```bash
# Start all services (ALWAYS use Docker — never run frontend locally)
docker compose up

# Kill any stray local process on 5173 (use pkill, not lsof — lsof can kill Docker's proxy)
pkill -f "vite" 2>/dev/null || true

# Start backend services only for development (without Docker)
# IMPORTANT: do NOT use --reload if running the agent engine standalone — it clears
# in-memory LangGraph MemorySaver + SSE queues on any file change mid-run.
cd agent-engine && uvicorn main:app --port 8000
cd web && npm run dev                  # Express on 3001
# NOTE: frontend runs ONLY in Docker (docker compose up frontend)

# Run DB migrations
python scripts/setup_db.py

# Seed mock data
python scripts/seed_mock_data.py

# Run Playwright E2E tests (requires all Docker services running)
cd scripts/e2e && npx playwright test
cd scripts/e2e && npx playwright test --headed   # visible browser
cd scripts/e2e && npx playwright show-report     # open last HTML report
```

## Key Design Decisions
1. **Hybrid Python/TS**: Python owns AI (LangGraph most mature), TS owns HTTP/UI
2. **Multi-LLM**: `llm/` package routes to Anthropic, Google Gemini, or AWS Bedrock via `LLM_PROVIDER` env var
3. **No inline prompts**: All LLM text in prompts/*.txt, loaded via PromptManager
4. **No inline data**: All mock responses in data/*.json, loaded by tool functions
5. **No magic strings**: All model names/thresholds/limits in config.py Pydantic settings
6. **Prompt versioning**: v1.txt → v2.txt, never edit existing versions
7. **Everything from .env**: Models, token limits, pool sizes, timeouts — all overridable

## Known Gotchas
- **No `--reload` in Docker**: agent-engine uses in-memory `MemorySaver` + `_sse_queues`.
  `--reload` wipes both on any file change, killing in-flight workflows. docker-compose
  runs uvicorn without `--reload`; the volume mount still reflects code changes but
  requires a container restart to pick them up.
- **supabase/postgres image uses `supabase_admin`**, not `postgres`. Health checks,
  psql commands, and `pg_isready` must use `-U supabase_admin`.
- **SSE reconnect resilience**: the `event_generator` in `api/routes.py` polls the DB
  every 10 s when the queue is idle, so a reconnect after workflow completion will
  replay `workflow_completed` from LangGraph state within 10 s even if the queue
  sentinel was already consumed.
- **LLM report shape varies by provider**: Gemini may return `recommendations` as
  `[{area, recommendation, ...}]` objects instead of plain strings. `ReportView.tsx`
  normalises both forms.
- **Langfuse SDK must be pinned to `<3.0.0`**: v3+ removed the low-level
  `.trace()` / `.span()` / `.generation()` stateful API. `pyproject.toml` pins
  `langfuse>=2.36.0,<3.0.0`. Do not bump this without rewriting `tracing/langfuse_client.py`
  to use the v3 `@observe` decorator pattern.
- **Amazon Nova models need explicit pricing entries**: `cost_tracker.py` has no
  fallback for unknown models — it silently returns $0. Any new Bedrock model added to
  `.env` must also get a `PRICING` entry in `optimizations/cost_tracker.py`.
- **asyncpg returns JSONB columns as strings**: `dict(row["jsonb_col"])` raises
  `dictionary update sequence element #0 has length 1`. Always deserialise with
  `json.loads(val) if isinstance(val, str) else dict(val)`. Affects any `pool.fetch()`
  result that includes a JSONB column (e.g. `memories.metadata`).
- **Eval judge wraps JSON in markdown code fences**: despite instructions, LLMs sometimes
  return ` ```json ... ``` ` instead of bare JSON. `eval_judge.py` strips the opening
  fence line and trailing ` ``` ` before `json.loads()`. Fixed in
  `optimizations/eval_judge.py` lines 68–70.

## Environment Variables (key ones)
```bash
LLM_PROVIDER=bedrock             # 'anthropic' | 'google' | 'bedrock'
ANTHROPIC_API_KEY=sk-ant-...     # required when LLM_PROVIDER=anthropic
GOOGLE_API_KEY=AIza...           # required when LLM_PROVIDER=google
AWS_ACCESS_KEY_ID=...            # required when LLM_PROVIDER=bedrock (or use IAM role)
AWS_SECRET_ACCESS_KEY=...        # required when LLM_PROVIDER=bedrock (or use IAM role)
AWS_REGION=us-east-1             # Bedrock region (default: us-east-1)

VOYAGE_API_KEY=...               # required for embeddings (always, regardless of LLM_PROVIDER)

# Model routing — Anthropic
MODEL_TOOL_SELECTION=claude-haiku-4-5-20251001
MODEL_REPORT_GENERATION=claude-sonnet-4-20250514
MODEL_EVAL_JUDGE=claude-haiku-4-5-20251001
MODEL_DEFAULT=claude-sonnet-4-20250514

# Model routing — Google Gemini
MODEL_TOOL_SELECTION_GEMINI=gemini-2.0-flash
MODEL_REPORT_GENERATION_GEMINI=gemini-1.5-pro

# Model routing — AWS Bedrock (current active config)
MODEL_TOOL_SELECTION_BEDROCK=us.amazon.nova-lite-v1:0
MODEL_DATA_EXTRACTION_BEDROCK=us.amazon.nova-lite-v1:0
MODEL_REPORT_GENERATION_BEDROCK=us.amazon.nova-pro-v1:0
MODEL_EVAL_JUDGE_BEDROCK=us.amazon.nova-lite-v1:0
MODEL_DEFAULT_BEDROCK=us.amazon.nova-pro-v1:0

# Tuning
LLM_DEFAULT_MAX_TOKENS=4096
LLM_REPORT_MAX_TOKENS=8096
LLM_EVAL_MAX_TOKENS=1024
MAX_TOOL_TURNS_PER_RESEARCH=6
DB_POOL_MIN_SIZE=2
DB_POOL_MAX_SIZE=10
SSE_POLL_TIMEOUT_SECONDS=0.5
```

## Resume Protocol
When told "resume" or "continue" or "next":
1. Check this table for first ⬜ or 🔨 step
2. Read that module's CLAUDE.md for detailed status
3. Build next incomplete item
4. Update ALL relevant CLAUDE.md files
5. Report: what built, what's next, any issues

## Module Tracker

| Module | CLAUDE.md Location | Status |
|--------|--------------------|--------|
| Web layer | web/CLAUDE.md | ✅ |
| Frontend | web/frontend/CLAUDE.md | ✅ |
| Agent engine | agent-engine/CLAUDE.md | ✅ |
| API routes | agent-engine/api/CLAUDE.md | ✅ |
| Graph/workflow | agent-engine/graph/CLAUDE.md | ✅ |
| LLM package | agent-engine/llm/CLAUDE.md | ✅ |
| Tools | agent-engine/tools/CLAUDE.md | ✅ |
| Data layer | agent-engine/data/CLAUDE.md | ✅ |
| Prompts | agent-engine/prompts/CLAUDE.md | ✅ |
| Memory | agent-engine/memory/CLAUDE.md | ✅ |
| Tracing | agent-engine/tracing/CLAUDE.md | ✅ |
| Optimizations | agent-engine/optimizations/CLAUDE.md | ✅ |
| Database | agent-engine/db/CLAUDE.md | ✅ |
