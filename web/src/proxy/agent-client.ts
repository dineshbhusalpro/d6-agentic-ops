/**
 * proxy/agent-client.ts — HTTP client for the Python agent engine.
 * All requests from Express to the Python FastAPI engine go through here.
 * Status: SCAFFOLD — implemented in Step 18.
 */
import axios from "axios";
import { config } from "../config";

const client = axios.create({
  baseURL: config.agentEngineUrl,
  timeout: 30_000,
  headers: { "Content-Type": "application/json" },
});

export interface StartRunRequest {
  client_name: string;
}

export interface StartRunResponse {
  run_id: string;
  status: string;
}

export interface ApproveRunRequest {
  approved: boolean;
  feedback?: string;
}

export interface ApproveRunResponse {
  run_id: string;
  status: string;
}

/**
 * Start a new onboarding workflow run.
 */
export async function startRun(req: StartRunRequest): Promise<StartRunResponse> {
  const { data } = await client.post<StartRunResponse>("/run", req);
  return data;
}

/**
 * Submit an approval decision for a paused run.
 */
export async function approveRun(
  runId: string,
  req: ApproveRunRequest
): Promise<ApproveRunResponse> {
  const { data } = await client.post<ApproveRunResponse>(`/approve/${runId}`, req);
  return data;
}

/**
 * Get the base URL for the SSE stream endpoint (used for proxying).
 */
export function getStreamUrl(runId: string): string {
  return `${config.agentEngineUrl}/stream/${runId}`;
}

/**
 * Fetch the list of clients with enriched mock data.
 */
export async function listClients(): Promise<string[]> {
  const { data } = await client.get<{ clients: string[] }>("/clients");
  return data.clients;
}

/**
 * Health check — returns true if agent engine is reachable.
 */
export async function checkHealth(): Promise<boolean> {
  try {
    await client.get("/health", { timeout: 5_000 });
    return true;
  } catch {
    return false;
  }
}
