# d6-agent-ops

A working prototype of an **AI-powered client onboarding agent** built for the Digital Six Australia Senior AI Engineer interview.

Demonstrates: LangGraph agentic workflow + Claude API with optimizations + pgvector semantic memory + Langfuse observability + human-in-the-loop approval + real-time SSE streaming.

---

## What It Does

1. Enter a client name (Nike, Tesla, Airbnb, Spotify, Stripe) and click Start Onboarding
2. The AI agent autonomously selects and calls relevant research tools
3. The workflow **pauses** — you approve or reject the research summary
4. If approved, a structured onboarding report is auto-generated and scored
5. Real-time progress streams to the UI via Server-Sent Events
6. Cost dashboard shows token savings from model routing + prompt caching

---

## Architecture

```
Browser (React/Vite:5173)
  → Express API (TypeScript:3001)
    → FastAPI Agent Engine (Python:8000)
      → LangGraph: research → [human approve] → report
        → Claude API (Anthropic)
        → pgvector (Supabase PostgreSQL:54321)
        → Langfuse (observability)
```

## Key Differentiators

| Optimization | Impact |
|---|---|
| **Model routing** | Haiku for tools/eval, Sonnet only for report | ~65% cost reduction |
| **Prompt caching** | Static system prompt cached across all calls | ~75% input token savings |
| **Time-decayed memory** | Recent memories score higher in retrieval | Better relevance |
| **LLM-as-judge eval** | Every report auto-scored before human review | Quality gating |
| **Dead letter queue** | Failed runs captured + classified for retry | Production resilience |

---

## Quick Start

### Prerequisites
- Docker + Docker Compose
- Anthropic API key
- Langfuse account (free tier works)
- Voyage AI API key (for embeddings)

### Setup

```bash
# 1. Clone and configure
git clone <repo>
cd d6-agent-ops
cp .env.example .env
# Edit .env with your API keys

# 2. Start everything
docker compose up

# 3. Open the UI
open http://localhost:5173
```

### Development (without Docker)

```bash
# Terminal 1: Database
docker compose up supabase-db

# Terminal 2: Agent Engine
cd agent-engine
pip install -e ".[dev]"
python scripts/setup_db.py
uvicorn main:app --reload --port 8000

# Terminal 3: Express API
cd web
npm install
npm run dev

# Terminal 4: React Frontend
cd web/frontend
npm install
npm run dev
```

---

## Project Structure

```
d6-agent-ops/
├── agent-engine/          # Python: LangGraph + Claude + pgvector + Langfuse
│   ├── graph/             # LangGraph workflow (research → approve → report)
│   ├── tools/             # Mock tools Claude can call
│   ├── data/              # Mock client profiles + tool responses (JSON)
│   ├── prompts/           # All LLM prompts as versioned .txt files
│   ├── memory/            # pgvector semantic memory with time decay
│   ├── tracing/           # Langfuse observability
│   ├── optimizations/     # Model routing, caching, eval, DLQ, cost tracking
│   └── db/                # Supabase client + migrations
└── web/                   # TypeScript: Express API + React frontend
    ├── src/               # Express routes + proxy client
    └── frontend/          # React dashboard with SSE streaming
```

---

## Observability

Open Langfuse dashboard to see full trace trees:
- Every LLM call with model, tokens, latency, cache hits
- Tool call spans with inputs/outputs
- Eval scores logged as metrics
- Cost summary as trace events

---

## Prompt Versioning

Prompts live in `agent-engine/prompts/nodes/*/`. Never edit existing versions:
- Iterate by creating `v2.txt`, `v3.txt`
- Track changes in `CHANGELOG.md`
- Store metadata (avg eval score) in `v{N}_meta.json`

---

## Environment Variables

See `.env.example` for all required and optional variables with descriptions.
