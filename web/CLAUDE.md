# web/ — TypeScript Layer Tracker

## Purpose
Express.js API server that acts as the "nervous system" — receives signals from the browser,
proxies them to the Python agent engine, and streams SSE events back to the client.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| src/server.ts | Express entry point, port 3001 | ✅ | Step 18 |
| src/config/index.ts | Env var loading | ✅ | Step 18 |
| src/proxy/agent-client.ts | HTTP client to Python engine | ✅ | Step 18 |
| src/routes/onboard.ts | POST /api/onboard | ✅ | Step 18 |
| src/routes/approve.ts | POST /api/approve/:runId | ✅ | Step 18 |
| src/routes/status.ts | GET /api/status/:runId (SSE proxy) | ✅ | Step 18 |
| package.json | Dependencies | ✅ | |
| tsconfig.json | TypeScript config | ✅ | |
| Dockerfile | Node container | ✅ | Step 22 |

## API Contracts

### POST /api/onboard
Request: `{ "client_name": "Nike" }`
Response: `{ "run_id": "uuid", "status": "started" }`
Action: Forwards to Python `POST /run`

### POST /api/approve/:runId
Request: `{ "approved": true, "feedback": "optional string" }`
Response: `{ "run_id": "uuid", "status": "approved" }`
Action: Forwards to Python `POST /approve/{run_id}`

### GET /api/status/:runId
Response: `text/event-stream` (SSE proxy)
Action: Proxies Python `GET /stream/{run_id}` SSE stream

### GET /api/health
Response: `{ "status": "ok", "agent_engine": "ok" | "unreachable" }`

## Maintainability Rules
- No `any` TypeScript types — use types from `src/types.ts`
- All env vars loaded through `src/config/index.ts`
- Agent engine URL always from config, never hardcoded
- Every route handler has JSDoc comment

## Dependencies
- Depends on: agent-engine (Python FastAPI running on port 8000)
- Consumed by: web/frontend (React app on port 5173)
