# agent-engine/api/ — FastAPI Routes Tracker

## Purpose
FastAPI route handlers for the agent engine. Receives requests from the Express proxy,
manages run lifecycle, and streams SSE events.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| routes.py | All FastAPI route handlers | ✅ | Step 17 |
| schemas.py | Pydantic request/response models | ✅ | Step 17 |

## API Contracts

### POST /run
Request:
```json
{ "client_name": "Nike" }
```
Response:
```json
{ "run_id": "uuid", "status": "started" }
```
Action: Inserts run in DB, starts LangGraph workflow async, returns immediately.

### POST /approve/{run_id}
Request:
```json
{ "approved": true, "feedback": "Looks good" }
```
Response:
```json
{ "run_id": "uuid", "status": "approved" | "rejected" }
```
Action: Resumes LangGraph thread with approval decision via interrupt mechanism.

### GET /stream/{run_id}
Response: `text/event-stream` (SSE)
Format: `data: {json event}\n\n`
Action: Streams events from run's event queue until workflow_completed or workflow_error.

### GET /health
Response:
```json
{ "status": "ok", "db": "ok" | "error", "version": "1.0.0" }
```

## Pydantic Schemas (schemas.py)
- `OnboardRequest`: client_name: str
- `OnboardResponse`: run_id: str, status: str
- `ApproveRequest`: approved: bool, feedback: Optional[str]
- `ApproveResponse`: run_id: str, status: str
- `SSEEvent`: type: str, **data fields (varies by event type)

## SSE Reconnect Resilience
`event_generator` in `stream_run` has two layers of reconnect handling:

1. **Replay on reconnect** (top of generator): if `db_status` is `awaiting_approval`,
   `complete`, `rejected`, or `error` at connection time, replay all past events from
   LangGraph state and re-emit the terminal/gate event.

2. **DB-poll fallback** (queue loop): when `asyncio.wait_for(queue.get(), 10s)` times
   out, the generator polls the DB. If the run is in a terminal state but the queue is
   empty (e.g., the `workflow_completed` event was consumed by a now-dead generator),
   the terminal event is synthesised from LangGraph state and emitted.

This means a browser reconnect will always receive the `workflow_completed` event
within ≤10 s of the workflow completing, regardless of when the SSE connection dropped.

## Config Keys Used
| Key | Used in | Default |
|-----|---------|---------|
| `SSE_POLL_TIMEOUT_SECONDS` | event_generator sentinel drain | 0.5 |
| `settings.cors_origins` | CORS middleware | localhost:5173, 3001 |

## Maintainability Rules
- Route handlers are thin — all logic in graph/ and optimizations/
- All validation via Pydantic schemas
- CORS configured via settings.cors_origins from config.py
- SSE timeout from settings.sse_poll_timeout_seconds — not hardcoded
- Error responses follow consistent { "error": "...", "detail": "..." } format

## Dependencies
- Depends on: graph/workflow.py, db/client.py, config.py
- Called by: web/src/proxy/agent-client.ts
