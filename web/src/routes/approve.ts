/**
 * routes/approve.ts — POST /api/approve/:runId route handler.
 * Forwards approval decision to the Python agent engine to resume the workflow.
 * Status: SCAFFOLD — implemented in Step 18.
 */
import { Router, Request, Response } from "express";
import { approveRun } from "../proxy/agent-client";

const router = Router();

/**
 * POST /api/approve/:runId
 * Body: { approved: boolean, feedback?: string }
 * Response: { run_id: string, status: string }
 */
router.post("/:runId", async (req: Request, res: Response): Promise<void> => {
  const { runId } = req.params;
  const { approved, feedback } = req.body as { approved?: boolean; feedback?: string };

  if (approved === undefined || typeof approved !== "boolean") {
    res.status(400).json({ error: "approved (boolean) is required" });
    return;
  }

  try {
    const result = await approveRun(runId, { approved, feedback });
    res.json(result);
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : "Unknown error";
    console.error(`[POST /api/approve/${runId}] Error:`, message);
    res.status(502).json({ error: "Agent engine unavailable", detail: message });
  }
});

export default router;
