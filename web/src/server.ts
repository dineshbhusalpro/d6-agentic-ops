/**
 * server.ts — Express entry point for the d6-agent-ops web layer.
 * Mounts API routes and serves the React frontend in production.
 * Port: 3001 (configured via WEB_PORT env var).
 */
import express from "express";
import cors from "cors";
import { config } from "./config";
import onboardRouter from "./routes/onboard";
import approveRouter from "./routes/approve";
import statusRouter from "./routes/status";
import clientsRouter from "./routes/clients";
import { checkHealth } from "./proxy/agent-client";

const app = express();

// ── Middleware ───────────────────────────────────────────────
app.use(
  cors({
    origin: config.corsOrigins,
    methods: ["GET", "POST", "OPTIONS"],
    allowedHeaders: ["Content-Type", "Authorization"],
  })
);
app.use(express.json());

// ── Routes ───────────────────────────────────────────────────
app.use("/api/onboard", onboardRouter);
app.use("/api/approve", approveRouter);
app.use("/api/status", statusRouter);
app.use("/api/clients", clientsRouter);

/** Health check — also checks agent engine connectivity. */
app.get("/api/health", async (_req, res) => {
  const agentHealthy = await checkHealth();
  res.json({
    status: "ok",
    agent_engine: agentHealthy ? "ok" : "unreachable",
    timestamp: new Date().toISOString(),
  });
});

// ── Start ─────────────────────────────────────────────────────
app.listen(config.port, () => {
  console.log(`[web] Express running on port ${config.port}`);
  console.log(`[web] Agent engine: ${config.agentEngineUrl}`);
});

export default app;
