# d6-agentic-ops — Architecture

---

## System Layer Map

```
╔══════════════════════════════════════════════════════════════════════════════╗
║  BROWSER  ·  React + Vite  ·  :5173  ·  Docker                             ║
║                                                                              ║
║  ┌──────────────┐  ┌────────────────┐  ┌──────────────┐  ┌──────────────┐  ║
║  │ OnboardForm  │  │ WorkflowStatus │  │ ApprovalGate │  │  ReportView  │  ║
║  └──────────────┘  └────────────────┘  └──────────────┘  └──────────────┘  ║
║  ┌──────────────┐  ┌────────────────┐  ┌──────────────┐                    ║
║  │ ToolCallLog  │  │  MemoryPanel   │  │CostDashboard │                    ║
║  └──────────────┘  └────────────────┘  └──────────────┘                    ║
║             │  useSSE.ts hook  ·  EventSource  ·  fetch                    ║
╚═════════════╪════════════════════════════════════════════════════════════════╝
              │  HTTP + SSE  via  Vite proxy  /api/*
╔═════════════╪════════════════════════════════════════════════════════════════╗
║  EXPRESS API  ·  TypeScript/Node  ·  :3001  ·  Docker                      ║
║                                                                              ║
║  POST /api/onboard   POST /api/approve/:id   GET /api/status/:id (SSE)      ║
║  GET  /api/clients   GET  /api/health                                        ║
║             │  axios  ·  agent-client.ts                                    ║
╚═════════════╪════════════════════════════════════════════════════════════════╝
              │  HTTP  ·  http://agent-engine:8000
╔═════════════╪════════════════════════════════════════════════════════════════╗
║  FASTAPI AGENT ENGINE  ·  Python/uvicorn  ·  :8000  ·  Docker              ║
║                                                                              ║
║  POST /run   POST /approve/{id}   GET /stream/{id}  (SSE)  GET /health      ║
║             │  asyncio.Task  ·  asyncio.Queue (SSE queues)                 ║
║  ┌──────────┴─────────────────────────────────────────────────┐             ║
║  │  LANGGRAPH  StateGraph  ·  MemorySaver checkpointer        │             ║
║  │                                                             │             ║
║  │  ┌─────────────┐    interrupt    ┌────────────┐            │             ║
║  │  │  research   │ ─────before──► │  approve   │            │             ║
║  │  │    node     │                └─────┬──────┘            │             ║
║  │  └─────────────┘                      │ if approved        │             ║
║  │                                        ▼                   │             ║
║  │                               ┌────────────────┐           │             ║
║  │                               │  report  node  │           │             ║
║  │                               └────────────────┘           │             ║
║  └─────────────────────────────────────────────────────────────┘             ║
║             │  call_llm()  ·  LLM_PROVIDER env var                          ║
╚═════════════╪════════════════════════════════════════════════════════════════╝
              │
    ┌─────────┴──────────────────────────────────┐
    │                                            │
    ▼  LLM_PROVIDER=anthropic                   ▼  embed_text()
╔══════════════════╗  ╔══════════════════╗  ╔═════════════════════════════════╗
║  ANTHROPIC       ║  ║  GOOGLE GEMINI   ║  ║  VOYAGE AI  ·  Embeddings       ║
║  Claude Haiku    ║  ║  gemini-2.0-flash║  ║  voyage-3  ·  1024 dims         ║
║  Claude Sonnet   ║  ║  gemini-1.5-pro  ║  ╚═════════════════════════════════╝
╚══════════════════╝  ╚══════════════════╝       │
╔══════════════════╗                             │  pgvector INSERT
║  AWS BEDROCK     ║  ◄── LLM_PROVIDER=bedrock  ▼
║  Claude 3.5 Haiku║  ╔═══════════════════════════════════════════════════════╗
║  Claude 3.5 Sonnet   ║  SUPABASE / POSTGRES + pgvector  ·  :54321  ·  Docker ║
╚══════════════════╝  ║                                                       ║
                      ║  ┌───────────┐ ┌──────────┐ ┌───────┐ ┌──────────┐  ║
                      ║  │  memories │ │   runs   │ │ evals │ │dead_ltrs │  ║
                      ║  │ (vectors) │ │(workflow)│ │(judge)│ │(failures)│  ║
                      ║  └───────────┘ └──────────┘ └───────┘ └──────────┘  ║
                      ╚═══════════════════════════════════════════════════════╝

╔══════════════════════════════════════════════════════════════════════════════╗
║  LANGFUSE  ·  cloud.langfuse.com  ·  External SaaS                         ║
║  Traces · Spans · Generations · Scores · Events                             ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

---

## End-to-End Request Flow

```mermaid
sequenceDiagram
    actor User
    participant FE as React Frontend<br/>:5173
    participant EX as Express API<br/>:3001
    participant FA as FastAPI Engine<br/>:8000
    participant LG as LangGraph<br/>MemorySaver
    participant LLM as LLM Provider<br/>(Claude/Gemini/Bedrock)
    participant VA as Voyage AI<br/>Embeddings
    participant DB as pgvector / Supabase<br/>:54321
    participant LF as Langfuse<br/>cloud

    User->>FE: Select client → click Start
    FE->>EX: POST /api/onboard { client_name }
    EX->>FA: POST /run { client_name }
    FA->>DB: INSERT INTO runs (id, status='started')
    FA-->>EX: { run_id, status: "started" }
    EX-->>FE: { run_id }

    FE->>EX: GET /api/status/{run_id}  (SSE)
    EX->>FA: GET /stream/{run_id}      (SSE proxy)
    Note over FA: asyncio.Queue created<br/>background Task spawned

    FA->>LF: start_trace("onboard-Nike-{run_id}")
    FA->>LF: start_span("research-node")

    loop Tool-Use Loop (max 6 turns)
        FA->>LLM: call_llm(task="tool_selection", tools)
        LLM-->>FA: tool_use blocks
        FA->>LF: log_generation(tokens, cache_hit, latency_ms)
        FA-->>FE: SSE: tool_called
        FA->>FA: dispatch_tool() → loads data/tools/*.json
        FA->>LF: span("tool-get_client_info")
        FA-->>FE: SSE: tool_result
    end

    LLM-->>FA: end_turn + research JSON
    FA->>VA: embed_text(research_json)
    VA-->>FA: 1024-dim vector
    FA->>DB: INSERT INTO memories (embedding::vector)
    FA-->>FE: SSE: memory_stored
    FA-->>FE: SSE: research_complete
    FA->>DB: UPDATE runs SET status='awaiting_approval'
    FA->>LF: end_span("research-node")

    FA-->>FE: SSE: approval_required + research data
    Note over FE: ApprovalGate renders<br/>shows research summary

    User->>FE: Click Approve / Reject + feedback
    FE->>EX: POST /api/approve/:runId { approved, feedback }
    EX->>FA: POST /approve/{run_id}
    FA->>LG: graph.update_state({ approved, feedback })
    FA->>DB: UPDATE runs SET status='approved'
    Note over FA: new background Task spawned<br/>for report phase

    FA->>LF: start_trace("onboard-Nike-{run_id}")
    FA->>LF: start_span("report-node")
    FA->>VA: embed_text(research_json) — query vector
    VA-->>FA: 1024-dim vector
    FA->>DB: SELECT memories ORDER BY cosine similarity
    DB-->>FA: top-k memories + time-decay scores
    FA-->>FE: SSE: memory_retrieved

    FA->>LLM: call_llm(task="report_generation")
    LLM-->>FA: structured report JSON
    FA->>LF: log_generation(tokens, latency_ms)
    FA-->>FE: SSE: report_ready

    FA->>LLM: call_llm(task="eval_judging")  — LLM-as-judge
    LLM-->>FA: { completeness, actionability, accuracy, clarity, overall }
    FA->>DB: INSERT INTO evals (run_id, scores)
    FA->>LF: log_score(completeness, 4.2) × 5 dimensions
    FA-->>FE: SSE: eval_complete

    FA->>VA: embed_text(report_json)
    FA->>DB: INSERT INTO memories (report embedding)
    FA->>LF: log_event("cost-summary")
    FA->>LF: end_span + flush
    FA-->>FE: SSE: run_complete + cost_summary
    FA->>DB: UPDATE runs SET status='complete', report, eval_scores, cost_summary

    FA-->>FE: SSE: workflow_completed + report + eval_scores
    Note over FE: ReportView + CostDashboard render
```

---

## LangGraph Workflow

```mermaid
flowchart TD
    START([▶ START]) --> R

    R["🔍 research_node
    ───────────────────
    Load prompts via PromptManager
    Route model via ModelRouter
    Build prompt-cache prefix
    Agentic tool-use loop ×6 max
    Store research → pgvector
    Emit SSE events"]

    R -->|research complete| INT

    INT{{"⏸ interrupt_before
    ─────────────────
    Graph pauses here
    SSE: approval_required"}}

    INT -->|human approves| A
    INT -->|human rejects| END2([⛔ END — rejected])

    A["✅ approve_node
    ───────────────────
    Reads approved + feedback
    from injected LangGraph state
    Routes to report or END"]

    A -->|approved = True| REP
    A -->|approved = False| END2

    REP["📄 report_node
    ───────────────────
    Retrieve time-decayed memories
    Render report prompt
    Call LLM → structured JSON
    LLM-as-judge eval (1–5)
    Store report → pgvector
    Log cost summary
    Emit SSE events"]

    REP --> END1([✅ END — complete])

    style START fill:#22c55e,color:#fff,stroke:none
    style END1 fill:#22c55e,color:#fff,stroke:none
    style END2 fill:#ef4444,color:#fff,stroke:none
    style INT fill:#f59e0b,color:#fff,stroke:none
    style R fill:#3b82f6,color:#fff,stroke:none
    style A fill:#8b5cf6,color:#fff,stroke:none
    style REP fill:#3b82f6,color:#fff,stroke:none
```

---

## LLM Provider Routing

```
┌──────────────────────────────────────────────────────────────────────────┐
│  llm/client.py  —  binds call_llm once at startup (no runtime branching) │
├──────────────────┬───────────────────────┬───────────────────────────────┤
│  LLM_PROVIDER    │  Module               │  SDK call                     │
├──────────────────┼───────────────────────┼───────────────────────────────┤
│  anthropic       │  llm/claude.py        │  anthropic.messages.create()  │
│                  │                       │  + cache_control prefix       │
├──────────────────┼───────────────────────┼───────────────────────────────┤
│  google          │  llm/gemini.py        │  genai.generate_content()     │
│                  │                       │  + message format translation │
├──────────────────┼───────────────────────┼───────────────────────────────┤
│  bedrock         │  llm/bedrock.py       │  boto3 converse()             │
│                  │                       │  via asyncio.to_thread()      │
└──────────────────┴───────────────────────┴───────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────┐
│  model_router.get_model(task)  —  all names from config.py / .env        │
├─────────────────────┬────────────────────┬──────────────┬────────────────┤
│  Task               │  anthropic         │  google      │  bedrock       │
├─────────────────────┼────────────────────┼──────────────┼────────────────┤
│  tool_selection     │  Claude Haiku      │  2.0-flash   │  Haiku v1      │
│  report_generation  │  Claude Sonnet     │  1.5-pro     │  Sonnet v2     │
│  eval_judging       │  Claude Haiku      │  2.0-flash   │  Haiku v1      │
└─────────────────────┴────────────────────┴──────────────┴────────────────┘
  Fast/cheap model for tool loops.  Quality model only for report + eval.
```

---

## Langfuse Trace Tree

Every run produces this tree in `cloud.langfuse.com`:

```
╔══ Trace: "onboard-{client_name}-{run_id}" ════════════════════════════════╗
║                                                                            ║
║  ├─┬─ Span: "research-node"                                               ║
║  │ ├─── Generation: "{provider}-research-turn-1"                          ║
║  │ │         model · input_tokens · output_tokens · cache_hit · latency   ║
║  │ ├─┬─ Span: "tool-get_client_info"                                      ║
║  │ │ │       input: { client_name } · output: {...} · duration_ms         ║
║  │ │ └─ [end]                                                              ║
║  │ ├─── Generation: "{provider}-research-turn-2"                          ║
║  │ ├─┬─ Span: "tool-get_competitors"                                      ║
║  │ │ └─ [end]                                                              ║
║  │ ├─── Generation: "{provider}-research-turn-3"  (end_turn)              ║
║  │ └─ [end]                                                                ║
║  │                                                                         ║
║  ├─┬─ Span: "report-node"                                                 ║
║  │ ├─── Generation: "{provider}-report"                                   ║
║  │ │         model · input_tokens · output_tokens · cache_hit · latency   ║
║  │ └─ [end]                                                                ║
║  │                                                                         ║
║  ├─── Score: completeness   ████████░░  4.0 / 5                           ║
║  ├─── Score: actionability  ███████░░░  3.5 / 5                           ║
║  ├─── Score: accuracy       █████████░  4.2 / 5                           ║
║  ├─── Score: clarity        █████████░  4.5 / 5                           ║
║  ├─── Score: overall        ████████░░  4.1 / 5                           ║
║  │                                                                         ║
║  └─── Event: "cost-summary"                                               ║
║            total_cost_usd · baseline_cost_usd · savings_% · cache_hit_%  ║
╚════════════════════════════════════════════════════════════════════════════╝
```

---

## Memory System (pgvector)

```
┌─────────────────────────────────────────────────────────────────────────┐
│  STORE  (research_node + report_node)                                   │
│                                                                         │
│  content ──► embed_text() ──► Voyage AI "voyage-3" ──► 1024-dim vector │
│                                                                         │
│  INSERT INTO memories (client_name, content, content_type,             │
│                        embedding::vector(1024), metadata::jsonb)       │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│  RETRIEVE  (report_node)                                                │
│                                                                         │
│  query ──► embed_text() ──► query_vector                               │
│                                                                         │
│  1. Cosine similarity search (ivfflat index):                          │
│     SELECT *, 1-(embedding <=> $query_vec) AS similarity               │
│     ORDER BY embedding <=> $query_vec  LIMIT pre_filter_k              │
│                                                                         │
│  2. Time-decay re-ranking:                                             │
│     final_score = similarity × exp(−λ × age_days / half_life)         │
│     λ = ln(2)  ·  half_life = 30 days  (configurable)                 │
│                                                                         │
│     age_days=0   → multiplier = 1.00  (just stored)                   │
│     age_days=30  → multiplier = 0.50  (half-life)                     │
│     age_days=60  → multiplier = 0.25                                   │
│                                                                         │
│  3. Sort by final_score → return top_k                                 │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## SSE Event Stream Protocol

```
  research_node                 routes.py                 report_node
       │                            │                          │
       │──── tool_called ──────────►│──────────────────────────────────► ToolCallLog.tsx
       │──── tool_result ──────────►│──────────────────────────────────► ToolCallLog.tsx
       │──── memory_stored ────────►│──────────────────────────────────► MemoryPanel.tsx
       │──── research_complete ────►│──────────────────────────────────► WorkflowStatus.tsx
       │                            │──── approval_required ───────────► ApprovalGate.tsx
       │                            │        (graph paused)
       │                 [user approves]
       │                            │──── (report task starts)
       │                            │                          │
       │                            │◄─── memory_retrieved ───│──────── MemoryPanel.tsx
       │                            │◄─── report_ready ───────│──────── ReportView.tsx
       │                            │◄─── eval_complete ──────│──────── ReportView.tsx (scores)
       │                            │◄─── run_complete ───────│──────── CostDashboard.tsx
       │                            │──── workflow_completed ──────────► App.tsx (terminal)
```

| Event | Emitted By | Consumer |
|---|---|---|
| `tool_called` | `research_node` | `ToolCallLog.tsx` |
| `tool_result` | `research_node` | `ToolCallLog.tsx` |
| `memory_stored` | `research_node` | `MemoryPanel.tsx` |
| `research_complete` | `research_node` | `WorkflowStatus.tsx` |
| `approval_required` | `routes.py` | `ApprovalGate.tsx` |
| `memory_retrieved` | `report_node` | `MemoryPanel.tsx` |
| `report_ready` | `report_node` | `ReportView.tsx` |
| `eval_complete` | `report_node` | `ReportView.tsx` |
| `run_complete` | `report_node` | `CostDashboard.tsx` |
| `workflow_completed` | `routes.py` | `App.tsx` — closes stream |
| `workflow_error` | `routes.py` on exception | `App.tsx` — error UI |
| `workflow_rejected` | `routes.py` on reject | `App.tsx` — closes stream |

---

## Error Path — Dead Letter Queue

```mermaid
flowchart LR
    N["research_node\nor report_node"] -->|unhandled exception| DLQ

    DLQ["send_to_dlq()
    ─────────────────
    Classify error type:
    • auth_expired
    • rate_limited
    • llm_error
    • timeout
    • unknown"]

    DLQ --> DB1["INSERT INTO dead_letters
    run_id · error_type
    error_message · context"]

    DLQ --> DB2["UPDATE runs
    status = 'error'
    error_message = ..."]

    DLQ --> SSE["SSE: workflow_error
    → browser shows
      error state"]

    style N fill:#3b82f6,color:#fff,stroke:none
    style DLQ fill:#ef4444,color:#fff,stroke:none
    style DB1 fill:#6b7280,color:#fff,stroke:none
    style DB2 fill:#6b7280,color:#fff,stroke:none
    style SSE fill:#f59e0b,color:#fff,stroke:none
```

---

## Docker Service Topology

```
╔═══════════════════════════════════════════════════════════════════════╗
║  docker-compose.yml                                                   ║
║                                                                       ║
║  ┌─────────────────────────────────────────────────────────────────┐  ║
║  │  frontend  :5173  (Vite + React)                                │  ║
║  │  API_TARGET=http://web:3001                                     │  ║
║  │  depends_on: web                                                │  ║
║  └──────────────────────────┬────────────────────────────────────┘  ║
║                             │  /api/* proxy                          ║
║  ┌──────────────────────────▼────────────────────────────────────┐  ║
║  │  web  :3001  (Express / TypeScript)                           │  ║
║  │  depends_on: agent-engine                                     │  ║
║  └──────────────────────────┬────────────────────────────────────┘  ║
║                             │  http://agent-engine:8000              ║
║  ┌──────────────────────────▼────────────────────────────────────┐  ║
║  │  agent-engine  :8000  (FastAPI / uvicorn — no --reload)       │  ║
║  │  depends_on: postgres                                         │  ║
║  └──────────────────────────┬────────────────────────────────────┘  ║
║                             │  asyncpg  ·  supabase_admin            ║
║  ┌──────────────────────────▼────────────────────────────────────┐  ║
║  │  postgres + pgvector  :54321  (supabase/postgres image)       │  ║
║  │  user: supabase_admin  ·  2 volumes: data + config            │  ║
║  └────────────────────────────────────────────────────────────────┘  ║
╚═══════════════════════════════════════════════════════════════════════╝

  All inter-service calls use Docker service hostnames — never localhost.
  Langfuse runs externally at cloud.langfuse.com (no Docker container).
  Voyage AI runs externally (embedding API calls from agent-engine).
```

---

## Production Optimizations

```
┌─────────────────────────────────────────────────────────────────────────┐
│  1. MODEL ROUTING  (model_router.py)                           ~65% $$  │
│     tool_selection → Haiku / gemini-flash  (fast + cheap)              │
│     report_generation → Sonnet / gemini-pro  (quality only when needed)│
├─────────────────────────────────────────────────────────────────────────┤
│  2. PROMPT CACHING  (prompt_cache.py)  ·  Anthropic only       ~70% $$  │
│     cache_control on: system prompt + tool schemas (static)            │
│     NOT cached:  client brief + research data (dynamic per call)       │
├─────────────────────────────────────────────────────────────────────────┤
│  3. COST TRACKER  (cost_tracker.py)                             OBSERVE │
│     Logs every token: actual cost vs baseline (top model, no cache)    │
│     Summary: total_usd · savings_usd · savings_% · cache_hit_rate      │
├─────────────────────────────────────────────────────────────────────────┤
│  4. LLM-AS-JUDGE  (eval_judge.py)                               QUALITY │
│     Auto-scores every report on 5 dims (1–5 scale)                     │
│     Scores stored in evals table + sent to Langfuse                    │
├─────────────────────────────────────────────────────────────────────────┤
│  5. DEAD LETTER QUEUE  (dead_letter.py)                        RESILIENCE│
│     Captures failed runs with error classification                      │
│     Prevents infinite retries of permanent failures                    │
└─────────────────────────────────────────────────────────────────────────┘
```
