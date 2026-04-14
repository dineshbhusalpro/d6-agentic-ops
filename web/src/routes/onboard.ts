/**
 * routes/onboard.ts — POST /api/onboard route handler.
 * Receives client name from the browser, forwards to Python agent engine.
 * Status: SCAFFOLD — implemented in Step 18.
 */
import { Router, Request, Response } from "express";
import { startRun } from "../proxy/agent-client";

const router = Router();

/**
 * POST /api/onboard
 * Body: { client_name: string }
 * Response: { run_id: string, status: string }
 */
router.post("/", async (req: Request, res: Response): Promise<void> => {
  const { client_name } = req.body as { client_name?: string };

  if (!client_name || typeof client_name !== "string" || client_name.trim() === "") {
    res.status(400).json({ error: "client_name is required" });
    return;
  }

  try {
    const result = await startRun({ client_name: client_name.trim() });
    res.json(result);
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : "Unknown error";
    console.error("[POST /api/onboard] Error:", message);
    res.status(502).json({ error: "Agent engine unavailable", detail: message });
  }
});

export default router;
