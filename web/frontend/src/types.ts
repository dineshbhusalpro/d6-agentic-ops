/**
 * types.ts — Shared TypeScript types for SSE events and application state.
 * All SSE event shapes must be defined here — no inline type definitions in components.
 */

// ── SSE Event Types ──────────────────────────────────────────

export type NodeName = "research" | "approve" | "report";
export type NodeStatus = "pending" | "running" | "complete" | "error" | "awaiting_approval";
export type WorkflowStatus =
  | "idle"
  | "started"
  | "researching"
  | "awaiting_approval"
  | "approved"
  | "rejected"
  | "generating_report"
  | "complete"
  | "error";

export interface SSEEventBase {
  type: string;
}

export interface WorkflowStartedEvent extends SSEEventBase {
  type: "workflow_started";
  run_id: string;
  client_name: string;
}

export interface NodeStartedEvent extends SSEEventBase {
  type: "node_started";
  node: NodeName;
  timestamp: string;
}

export interface NodeCompletedEvent extends SSEEventBase {
  type: "node_completed";
  node: NodeName;
  summary?: string;
}

export interface ToolCalledEvent extends SSEEventBase {
  type: "tool_called";
  tool: string;
  input: Record<string, unknown>;
}

export interface ToolResultEvent extends SSEEventBase {
  type: "tool_result";
  tool: string;
  output: Record<string, unknown>;
  duration_ms: number;
}

export interface MemoryStoredEvent extends SSEEventBase {
  type: "memory_stored";
  content_preview: string;
  embedding_dims: number;
}

export interface MemoryRetrievedEvent extends SSEEventBase {
  type: "memory_retrieved";
  count: number;
  top_match?: string;
  decay_applied: boolean;
}

export interface ApprovalRequiredEvent extends SSEEventBase {
  type: "approval_required";
  run_id: string;
  research_summary: ResearchSummary;
}

export interface ApprovalReceivedEvent extends SSEEventBase {
  type: "approval_received";
  approved: boolean;
  feedback?: string;
}

export interface EvalCompletedEvent extends SSEEventBase {
  type: "eval_completed";
  scores: EvalScores;
}

export interface CostSummaryEvent extends SSEEventBase {
  type: "cost_summary";
  actual: number;
  baseline: number;
  savings_pct: number;
  cache_hit_rate?: number;
}

export interface WorkflowCompletedEvent extends SSEEventBase {
  type: "workflow_completed";
  run_id: string;
  report: OnboardingReport;
}

export interface WorkflowErrorEvent extends SSEEventBase {
  type: "workflow_error";
  error: string;
  sent_to_dlq: boolean;
}

export type SSEEvent =
  | WorkflowStartedEvent
  | NodeStartedEvent
  | NodeCompletedEvent
  | ToolCalledEvent
  | ToolResultEvent
  | MemoryStoredEvent
  | MemoryRetrievedEvent
  | ApprovalRequiredEvent
  | ApprovalReceivedEvent
  | EvalCompletedEvent
  | CostSummaryEvent
  | WorkflowCompletedEvent
  | WorkflowErrorEvent;

// ── Domain Types ─────────────────────────────────────────────

export interface ToolCall {
  tool: string;
  input: Record<string, unknown>;
  output?: Record<string, unknown>;
  duration_ms?: number;
  status: "calling" | "complete" | "error";
}

export interface ResearchSummary {
  client_name: string;
  key_findings: string[];
  recommended_channels: string[];
  competitors: string[];
  market_position?: string;
  tools_used: string[];
}

export interface EvalScores {
  completeness: number;
  actionability: number;
  accuracy: number;
  clarity: number;
  overall: number;
  issues?: string[];
  suggestions?: string[];
}

export interface OnboardingReport {
  executive_summary: string;
  client_overview: Record<string, unknown>;
  competitive_analysis: Record<string, unknown>;
  recommendations: string[];
  channel_strategy: Record<string, unknown>;
  next_steps: string[];
  generated_at: string;
}

export interface MemoryEntry {
  content_preview: string;
  type: "stored" | "retrieved";
  similarity?: number;
  decay_score?: number;
  age_days?: number;
}

export interface CostData {
  actual: number;
  baseline: number;
  savings_pct: number;
  cache_hit_rate?: number;
}

// ── UI State ──────────────────────────────────────────────────

export interface NodeState {
  research: NodeStatus;
  approve: NodeStatus;
  report: NodeStatus;
}

export interface AppState {
  runId: string | null;
  clientName: string | null;
  workflowStatus: WorkflowStatus;
  nodeStatus: NodeState;
  toolCalls: ToolCall[];
  memories: MemoryEntry[];
  researchSummary: ResearchSummary | null;
  report: OnboardingReport | null;
  evalScores: EvalScores | null;
  costData: CostData | null;
  error: string | null;
}

// ── API Request/Response ──────────────────────────────────────

export interface OnboardRequest {
  client_name: string;
}

export interface OnboardResponse {
  run_id: string;
  status: string;
}

export interface ApproveRequest {
  approved: boolean;
  feedback?: string;
}

export interface ApproveResponse {
  run_id: string;
  status: string;
}
