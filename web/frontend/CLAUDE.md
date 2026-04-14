# web/frontend/ — React Frontend Tracker

## Purpose
Single-page React dashboard with real-time workflow visualization via SSE.
Tailwind CSS via CDN. Shows workflow progress, tool calls, approval gate,
memory activity, report, and cost savings.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| src/App.tsx | Main layout: left sidebar + right panel | ✅ | Step 21 |
| src/types.ts | Shared TypeScript types for SSE events + state | ✅ | Step 19 |
| src/hooks/useSSE.ts | Server-Sent Events React hook | ✅ | Step 19 |
| src/components/OnboardForm.tsx | Client dropdown (from /api/clients) + start button | ✅ | Step 20 |
| src/components/WorkflowStatus.tsx | Node progress indicator | ✅ | Step 20 |
| src/components/ApprovalGate.tsx | Research summary + approve/reject | ✅ | Step 20 |
| src/components/ToolCallLog.tsx | Tool calls Claude made + results | ✅ | Step 20 |
| src/components/MemoryPanel.tsx | Stored + retrieved memory entries | ✅ | Step 20 |
| src/components/ReportView.tsx | Final onboarding report | ✅ | Step 20 |
| src/components/CostDashboard.tsx | Token usage + savings percentage | ✅ | Step 20 |
| package.json | Vite + React dependencies | ✅ | |
| vite.config.ts | Vite config with proxy to Express | ✅ | Step 21 |
| index.html | Entry point, Tailwind CDN | ✅ | Step 21 |

## UI Layout
```
┌──────────────────────────────────────────────────────────────┐
│  d6-agent-ops                                    [Langfuse ↗]│
├───────────────┬──────────────────────────────────────────────┤
│               │                                              │
│  New Client   │  ┌─────────┐   ┌─────────┐   ┌─────────┐  │
│  [__________] │  │Research │ → │ Approve │ → │ Report  │  │
│  [  Start  ]  │  └─────────┘   └─────────┘   └─────────┘  │
│               │                                              │
│  Past Runs    │  Tool Calls / Approval Gate / Report        │
│  • Nike ✅    │  (context-sensitive right panel)            │
│  • Tesla ⏸️   │                                              │
│               │  Memory Panel + Cost Dashboard              │
└───────────────┴──────────────────────────────────────────────┘
```

## Node Status Colors
- gray = pending
- blue = running (animate-pulse)
- green = complete
- red = error
- amber = awaiting approval

## SSE Event Types Consumed
See root spec for full event protocol. Key events:
- `workflow_started` → initialize state
- `node_started` / `node_completed` → update node status
- `tool_called` / `tool_result` → update ToolCallLog
- `approval_required` → show ApprovalGate
- `memory_stored` / `memory_retrieved` → update MemoryPanel
- `eval_completed` → update ReportView with scores
- `cost_summary` → update CostDashboard
- `workflow_completed` → show final report

## Running
**Always run via Docker — never run locally.**
```bash
docker compose up          # starts all services including frontend on :5173
docker compose up frontend # start frontend only (requires web + agent-engine already up)
```
To kill a stray local process: `pkill -f "vite"` (NOT `lsof -ti:5173 | xargs kill` — that kills Docker's port proxy).

## Maintainability Rules
- No `any` types — all SSE events typed in types.ts
- No inline styles — Tailwind classes only
- No direct fetch in components — use hooks/useSSE.ts + api utilities
- Every component has a JSDoc comment block
- Client list loaded from `GET /api/clients` — never hardcoded in frontend

## Known LLM Output Quirks
- **`recommendations` may be objects, not strings**: Gemini (and potentially other
  providers) returns `recommendations` as `[{area, priority, rationale, recommendation}]`
  rather than `string[]`. `ReportView.tsx` normalises each item: prefers the
  `.recommendation` string field, falls back to `.text`, then `JSON.stringify`.
  Never render recommendation items as `{rec}` directly — React throws
  "Objects are not valid as a React child" and crashes the entire tree.
- **`evalScores` dimensions may be missing**: all `.toFixed()` calls use `?? 0`
  in case the eval judge returned partial or empty scores.

## Dependencies
- Depends on: web/ Express server (via Docker service `web:3001`, proxied by Vite)
- Proxy target controlled by `API_TARGET` env var (set to `http://web:3001` in docker-compose)
- Tailwind CSS via CDN (no build step needed for Tailwind)
