/**
 * E2E test: full onboarding workflow
 *
 * Flow:
 *   1. Load homepage → see idle state
 *   2. Select a client → click Start Onboarding
 *   3. Watch Research node go running → complete
 *   4. Approve the research at the human-in-the-loop gate
 *   5. Watch Report node complete
 *   6. Assert final report is visible
 *
 * Notes:
 *   - React.StrictMode in development causes double-mount of effects.
 *     The SSE EventSource may briefly disconnect and reconnect; the backend
 *     replay logic re-emits approval_required on reconnect, so we just need
 *     to wait long enough for the gate to appear.
 *   - We allow up to 90 s for the LLM-backed research phase to complete.
 */

import { test, expect } from "@playwright/test";

// ── tests ─────────────────────────────────────────────────────────────────────

test.describe("d6-agent-ops onboarding workflow", () => {

  test("idle state shows welcome prompt", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("h1")).toContainText("d6-agent-ops");
    // Use role selector to avoid strict-mode match against the <strong> in the welcome text
    await expect(page.getByRole("button", { name: "Start Onboarding" })).toBeVisible();
    await expect(page.locator("text=Enter a client name")).toBeVisible();
  });

  test("client dropdown loads options from API", async ({ page }) => {
    await page.goto("/");
    const select = page.locator("select");
    await expect(select).toBeVisible({ timeout: 10_000 });
    const options = await select.locator("option").allTextContents();
    expect(options.filter((o) => o !== "Select a client…").length).toBeGreaterThan(0);
  });

  test("full onboarding run: research → approve → report", async ({ page }) => {
    await page.goto("/");

    // ── 1. Select a client ──────────────────────────────────────────────────
    const select = page.locator("select");
    await expect(select).toBeVisible({ timeout: 10_000 });
    await select.selectOption({ label: "Nike" });

    // ── 2. Start the run ────────────────────────────────────────────────────
    await page.getByRole("button", { name: "Start Onboarding" }).click();

    // ── 3. Workflow Progress section appears once the run starts ────────────
    await expect(page.locator("text=Workflow Progress")).toBeVisible({ timeout: 15_000 });

    // ── 4. Wait for approval gate ───────────────────────────────────────────
    // May take up to 90 s for research to complete. After research the backend
    // emits approval_required; if the SSE connection drops (hot-reload / StrictMode
    // double-mount) the backend replays the event on reconnect.
    // ApprovalGate renders an <h3> with this text; the header badge also shows it — use heading role
    await expect(page.getByRole("heading", { name: "Awaiting Approval" })).toBeVisible({ timeout: 90_000 });

    // Gate should mention the client
    await expect(page.locator("text=Research complete for")).toBeVisible({ timeout: 5_000 });

    // Header badge should say "Awaiting Approval"
    await expect(page.locator("header")).toContainText("Awaiting Approval", { timeout: 5_000 });

    // ── 5. Approve ──────────────────────────────────────────────────────────
    await page.getByRole("button", { name: /Approve/ }).click();

    // Header flips to generating / complete state
    await expect(
      page.locator("header").getByText(/Generating Report|Complete/)
    ).toBeVisible({ timeout: 15_000 });

    // ── 6. Report appears ───────────────────────────────────────────────────
    // Allow up to 3 min: report node calls the LLM + Voyage AI (subject to
    // rate limits) and the SSE connection may reconnect once before delivery.
    await expect(page.locator("text=Onboarding Report")).toBeVisible({ timeout: 180_000 });
    await expect(page.locator("header")).toContainText("Complete", { timeout: 5_000 });

    // Cost dashboard should be visible
    await expect(page.locator("text=Cost Dashboard")).toBeVisible();
  });

  test("reject flow shows rejection banner", async ({ page }) => {
    await page.goto("/");

    const select = page.locator("select");
    await expect(select).toBeVisible({ timeout: 10_000 });
    await select.selectOption({ label: "Spotify" });
    await page.getByRole("button", { name: "Start Onboarding" }).click();

    // Wait for approval gate
    // ApprovalGate renders an <h3> with this text; the header badge also shows it — use heading role
    await expect(page.getByRole("heading", { name: "Awaiting Approval" })).toBeVisible({ timeout: 90_000 });

    // Reject
    await page.getByRole("button", { name: /Reject/ }).click();

    // Rejection banner should appear
    await expect(page.locator("text=Run rejected")).toBeVisible({ timeout: 15_000 });
    await expect(page.locator("header")).toContainText("Rejected", { timeout: 5_000 });
  });

});
