/**
 * routes/clients.ts — GET /api/clients route handler.
 * Returns the list of clients that have enriched mock data in the agent engine.
 */
import { Router, Request, Response } from "express";
import { listClients } from "../proxy/agent-client";

const router = Router();

/**
 * GET /api/clients
 * Response: { clients: string[] }
 */
router.get("/", async (_req: Request, res: Response): Promise<void> => {
  try {
    const clients = await listClients();
    res.json({ clients });
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : "Unknown error";
    console.error("[GET /api/clients] Error:", message);
    res.status(502).json({ error: "Agent engine unavailable", detail: message });
  }
});

export default router;
