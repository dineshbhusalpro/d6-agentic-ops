/**
 * routes/status.ts — GET /api/status/:runId SSE proxy.
 * Proxies the Server-Sent Events stream from the Python agent engine
 * to the browser. Handles connection lifecycle and cleanup.
 * Status: SCAFFOLD — implemented in Step 18.
 */
import { Router, Request, Response } from "express";
import { getStreamUrl } from "../proxy/agent-client";
import http from "http";
import https from "https";

const router = Router();

/**
 * GET /api/status/:runId
 * Response: text/event-stream (SSE proxy from Python engine)
 */
router.get("/:runId", (req: Request, res: Response): void => {
  const { runId } = req.params;

  // Set SSE headers
  res.setHeader("Content-Type", "text/event-stream");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader("Connection", "keep-alive");
  res.setHeader("X-Accel-Buffering", "no"); // Disable nginx buffering
  res.flushHeaders();

  const streamUrl = getStreamUrl(runId);
  const url = new URL(streamUrl);
  const transport = url.protocol === "https:" ? https : http;

  // Track whether the client (browser) initiated the close so we don't send a
  // spurious workflow_error back to a browser that already disconnected.
  // React StrictMode double-mounts useSSE: the first EventSource opens and
  // closes immediately, triggering proxyReq.destroy() → proxyRes "aborted" error.
  // Without this guard the error handler writes workflow_error back to the
  // browser's half-open socket, which the browser processes and shows in the UI.
  let clientDisconnected = false;

  const proxyReq = transport.request(
    { hostname: url.hostname, port: url.port, path: url.pathname, method: "GET" },
    (proxyRes) => {
      proxyRes.on("data", (chunk: Buffer) => {
        if (!res.writableEnded) res.write(chunk);
      });

      proxyRes.on("end", () => {
        if (!res.writableEnded) res.end();
      });

      proxyRes.on("error", (err) => {
        // Only handle if the error originated upstream (Python), not from our own destroy.
        if (clientDisconnected) return;
        console.error(`[SSE proxy ${runId}] Upstream error:`, err.message);
        // Close the response cleanly — do NOT inject a fake workflow_error event.
        // "aborted" / "socket hang up" are transport errors (e.g. uvicorn hot-reload,
        // StrictMode double-mount teardown), not real workflow failures.
        // The browser's EventSource will auto-reconnect; Python's replay logic will
        // re-emit any pending events (e.g. approval_required) on reconnect.
        if (!res.writableEnded) {
          res.end();
        }
      });
    }
  );

  proxyReq.on("error", (err) => {
    if (clientDisconnected) return;
    console.error(`[SSE proxy ${runId}] Connection error:`, err.message);
    if (!res.writableEnded) {
      res.write(`data: ${JSON.stringify({ type: "workflow_error", error: "Agent engine unreachable" })}\n\n`);
      res.end();
    }
  });

  // Clean up when client disconnects
  req.on("close", () => {
    clientDisconnected = true;
    proxyReq.destroy();
  });

  proxyReq.end();
});

export default router;
