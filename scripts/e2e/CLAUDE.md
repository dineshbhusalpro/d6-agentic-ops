# scripts/e2e/ — Playwright E2E Test Suite

## Purpose
Browser-level end-to-end tests for the full onboarding workflow.
Requires all Docker services to be running (`docker compose up`).

## File Status

| File | Purpose |
|------|---------|
| playwright.config.ts | Config: baseURL=:5173, timeout=300s, headless=true |
| tests/onboarding.spec.ts | 4 tests covering the full onboarding workflow |

## Running Tests
```bash
# All services must be running first:
docker compose up -d

# Run all tests (headless)
cd scripts/e2e && npx playwright test

# Run with visible browser
cd scripts/e2e && npx playwright test --headed

# Open the last HTML report
cd scripts/e2e && npx playwright show-report
```

## Test Coverage

| Test | What it checks |
|------|----------------|
| idle state shows welcome prompt | h1, Start Onboarding button, Enter a client name text |
| client dropdown loads options from API | select element populated from GET /api/clients |
| full onboarding run: research → approve → report | Nike: research → approval gate → approve → report renders with Cost Dashboard |
| reject flow shows rejection banner | Spotify: research → approval gate → reject → rejection banner |

## Timing Budget
| Phase | Timeout |
|-------|---------|
| Per-test overall | 300 s |
| Research → approval gate | 90 s |
| Report generation | 180 s |
| Short UI assertions | 5–15 s |

Report generation can take 2–3 min because:
- LLM call (Gemini 1.5 Pro or Anthropic Sonnet)
- Voyage AI embedding (3 RPM rate limit on free tier)
- LLM-as-judge eval call

## Key Selectors
- `page.getByRole("button", { name: "Start Onboarding" })` — avoids matching the `<strong>` in idle text
- `page.getByRole("heading", { name: "Awaiting Approval" })` — targets the `<h3>` in ApprovalGate, not the header badge
- `page.locator("text=Onboarding Report")` — section heading rendered when `showReport` is true
- `page.locator("text=Cost Dashboard")` — use full heading, not `text=Cost` (too broad)

## React StrictMode Notes
Development Vite server runs with React StrictMode. This causes `useSSE` to create two
EventSource connections in rapid succession (mount → unmount → remount). The first
connection is torn down immediately. The backend SSE proxy (`web/src/routes/status.ts`)
handles the resulting "aborted" transport error by calling `res.end()` rather than
injecting a fake `workflow_error` event, allowing the browser to auto-reconnect cleanly.
