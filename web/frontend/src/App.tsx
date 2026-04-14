/**
 * App.tsx — Main application layout and state orchestrator.
 * Left sidebar: OnboardForm.  Right panel: workflow progress + context view.
 * Bottom strip: MemoryPanel + CostDashboard.
 * All SSE event handling lives here — components are pure/display only.
 */
import { useState, useCallback } from "react";
import { useSSE } from "./hooks/useSSE";
import { OnboardForm } from "./components/OnboardForm";
import { WorkflowStatus } from "./components/WorkflowStatus";
import { ApprovalGate } from "./components/ApprovalGate";
import { ToolCallLog } from "./components/ToolCallLog";
import { MemoryPanel } from "./components/MemoryPanel";
import { ReportView } from "./components/ReportView";
import { CostDashboard } from "./components/CostDashboard";
import type {
  AppState,
  NodeState,
  ResearchSummary,
  ToolCall,
  MemoryEntry,
  OnboardingReport,
  EvalScores,
  CostData,
} from "./types";

// ── Initial state ─────────────────────────────────────────────────────────────

const INITIAL_NODE_STATUS: NodeState = {
  research: "pending",
  approve: "pending",
  report: "pending",
};

const INITIAL_STATE: AppState = {
  runId: null,
  clientName: null,
  workflowStatus: "idle",
  nodeStatus: INITIAL_NODE_STATUS,
  toolCalls: [],
  memories: [],
  researchSummary: null,
  report: null,
  evalScores: null,
  costData: null,
  error: null,
};

// ── Helper: extract ResearchSummary from raw research dict ────────────────────

function toResearchSummary(clientName: string, research: Record<string, unknown>): ResearchSummary {
  const asStrArr = (v: unknown): string[] =>
    Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];

  return {
    client_name: clientName,
    key_findings: asStrArr(research.key_findings ?? research.findings),
    recommended_channels: asStrArr(research.recommended_channels ?? research.channels),
    competitors: asStrArr(research.competitors),
    market_position: typeof research.market_position === "string" ? research.market_position : undefined,
    tools_used: asStrArr(research.tools_used),
  };
}

// ── Main component ─────────────────────────────────────────────────────────────

export default function App() {
  const [state, setState] = useState<AppState>(INITIAL_STATE);

  // ── SSE event handler ────────────────────────────────────────────────────
  const handleEvent = useCallback((rawEvent: unknown) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const e = rawEvent as Record<string, any>;

    setState((prev) => {
      switch (e.type) {

        case "tool_called":
          return {
            ...prev,
            nodeStatus: { ...prev.nodeStatus, research: "running" },
            toolCalls: [
              ...prev.toolCalls,
              { tool: e.tool as string, input: e.input ?? {}, status: "calling" } satisfies ToolCall,
            ],
          };

        case "tool_result": {
          // Update the most-recent "calling" entry for this tool
          let matched = false;
          const updated = [...prev.toolCalls].reverse().map((tc) => {
            if (!matched && tc.tool === e.tool && tc.status === "calling") {
              matched = true;
              return { ...tc, output: e.output ?? {}, duration_ms: e.duration_ms as number, status: "complete" as const };
            }
            return tc;
          }).reverse();
          return { ...prev, toolCalls: updated };
        }

        case "research_complete":
          return {
            ...prev,
            nodeStatus: { ...prev.nodeStatus, research: "complete" },
          };

        case "approval_required": {
          const research = (e.research ?? {}) as Record<string, unknown>;
          const summary = toResearchSummary(prev.clientName ?? "", research);
          return {
            ...prev,
            workflowStatus: "awaiting_approval",
            nodeStatus: { ...prev.nodeStatus, research: "complete", approve: "awaiting_approval" },
            researchSummary: summary,
          };
        }

        case "human_decision":
          return {
            ...prev,
            workflowStatus: e.approved ? "generating_report" : "rejected",
            nodeStatus: {
              ...prev.nodeStatus,
              approve: e.approved ? "complete" : "error",
              report: e.approved ? "running" : "pending",
            },
          };

        case "memory_stored": {
          const storedEntry: MemoryEntry = {
            type: "stored",
            content_preview: e.content_preview as string ?? "Research stored",
          };
          return { ...prev, memories: [...prev.memories, storedEntry] };
        }

        case "memory_retrieved":
          if ((e.count as number) > 0) {
            const entry: MemoryEntry = {
              type: "retrieved",
              content_preview: `${e.count as number} memor${(e.count as number) === 1 ? "y" : "ies"} retrieved via time-decay search`,
            };
            return { ...prev, memories: [...prev.memories, entry] };
          }
          return prev;

        case "report_ready":
          return {
            ...prev,
            nodeStatus: { ...prev.nodeStatus, report: "running" },
          };

        case "eval_complete":
          if (e.scores) {
            return { ...prev, evalScores: e.scores as EvalScores };
          }
          return prev;

        case "run_complete": {
          const cs = (e.cost_summary ?? {}) as Record<string, number>;
          const costData: CostData = {
            actual: cs.total_cost_usd ?? 0,
            baseline: cs.baseline_cost_usd ?? 0,
            savings_pct: cs.savings_percentage ?? 0,
            cache_hit_rate: cs.cache_hit_rate,
          };
          return { ...prev, costData };
        }

        case "workflow_completed": {
          const report = (e.report ?? null) as OnboardingReport | null;
          const evalScores = (e.eval_scores ?? prev.evalScores) as EvalScores | null;
          return {
            ...prev,
            workflowStatus: "complete",
            nodeStatus: { ...prev.nodeStatus, report: "complete" },
            report,
            evalScores: evalScores ?? prev.evalScores,
          };
        }

        case "workflow_error":
          return {
            ...prev,
            workflowStatus: "error",
            error: e.error as string,
            nodeStatus: {
              research: prev.nodeStatus.research === "running" ? "error" : prev.nodeStatus.research,
              approve: prev.nodeStatus.approve,
              report: prev.nodeStatus.report === "running" ? "error" : prev.nodeStatus.report,
            },
          };

        case "workflow_rejected":
          return { ...prev, workflowStatus: "rejected" };

        default:
          return prev;
      }
    });
  }, []);

  useSSE(state.runId, { onEvent: handleEvent as Parameters<typeof useSSE>[1]["onEvent"] });

  // ── Handlers ──────────────────────────────────────────────────────────────

  const handleStarted = useCallback((runId: string, clientName: string) => {
    setState({
      ...INITIAL_STATE,
      runId,
      clientName,
      workflowStatus: "started",
      nodeStatus: { research: "running", approve: "pending", report: "pending" },
    });
  }, []);

  const handleDecision = useCallback(async (approved: boolean, feedback?: string) => {
    if (!state.runId) return;
    try {
      const res = await fetch(`/api/approve/${state.runId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved, feedback }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setState((prev) => ({
        ...prev,
        workflowStatus: approved ? "generating_report" : "rejected",
        nodeStatus: {
          ...prev.nodeStatus,
          approve: approved ? "complete" : "error",
          report: approved ? "running" : "pending",
        },
      }));
    } catch (err) {
      setState((prev) => ({ ...prev, error: err instanceof Error ? err.message : "Approval failed" }));
    }
  }, [state.runId]);

  // ── Derived display state ─────────────────────────────────────────────────

  const isRunning = state.workflowStatus !== "idle" && state.workflowStatus !== "complete"
    && state.workflowStatus !== "error" && state.workflowStatus !== "rejected";

  const showApproval = state.workflowStatus === "awaiting_approval" && state.researchSummary;
  const showReport = state.workflowStatus === "complete" && state.report;
  const showTools = !showApproval && !showReport && state.toolCalls.length > 0;

  const STATUS_LABEL: Record<string, string> = {
    idle: "Ready",
    started: "Starting…",
    researching: "Researching…",
    awaiting_approval: "Awaiting Approval",
    approved: "Approved",
    rejected: "Rejected",
    generating_report: "Generating Report…",
    complete: "Complete",
    error: "Error",
  };

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100 flex flex-col">

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <header className="border-b border-gray-800 px-6 py-3 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <h1 className="text-base font-semibold tracking-tight">d6-agent-ops</h1>
          {state.workflowStatus !== "idle" && (
            <span className="text-xs text-gray-500 bg-gray-900 border border-gray-700 rounded px-2 py-0.5">
              {STATUS_LABEL[state.workflowStatus] ?? state.workflowStatus}
            </span>
          )}
        </div>
        <a
          href="https://cloud.langfuse.com"
          target="_blank"
          rel="noopener noreferrer"
          className="text-xs text-gray-500 hover:text-gray-300 transition-colors"
        >
          Langfuse ↗
        </a>
      </header>

      {/* ── Body ───────────────────────────────────────────────────────── */}
      <div className="flex flex-1 overflow-hidden">

        {/* Left sidebar */}
        <aside className="w-56 border-r border-gray-800 p-4 flex flex-col gap-6 shrink-0">
          <div>
            <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
              New Client
            </p>
            <OnboardForm onStarted={handleStarted} disabled={isRunning} />
          </div>

          {state.clientName && (
            <div>
              <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
                Current Run
              </p>
              <div className="text-sm text-gray-300">{state.clientName}</div>
              <div className="text-xs text-gray-600 mt-0.5 truncate">{state.runId}</div>
            </div>
          )}
        </aside>

        {/* Right content */}
        <main className="flex-1 overflow-y-auto p-6 flex flex-col gap-6">

          {/* Workflow node progress */}
          {state.workflowStatus !== "idle" && (
            <section>
              <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-3">
                Workflow Progress
              </p>
              <WorkflowStatus nodeStatus={state.nodeStatus} />
            </section>
          )}

          {/* Error banner */}
          {state.error && (
            <div className="border border-red-800 bg-red-950/20 rounded-lg px-4 py-3 text-sm text-red-400">
              {state.error}
            </div>
          )}

          {/* Rejected banner */}
          {state.workflowStatus === "rejected" && (
            <div className="border border-gray-700 bg-gray-900 rounded-lg px-4 py-3 text-sm text-gray-400">
              Run rejected. Start a new onboarding run from the sidebar.
            </div>
          )}

          {/* Context panel: tools / approval gate / report */}
          {showTools && (
            <section>
              <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
                Tool Calls
              </p>
              <ToolCallLog toolCalls={state.toolCalls} />
            </section>
          )}

          {showApproval && state.researchSummary && (
            <section>
              <ApprovalGate
                runId={state.runId!}
                summary={state.researchSummary}
                onDecision={handleDecision}
              />
              {/* Still show tools above the gate after research */}
              {state.toolCalls.length > 0 && (
                <div className="mt-4">
                  <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
                    Tool Calls
                  </p>
                  <ToolCallLog toolCalls={state.toolCalls} />
                </div>
              )}
            </section>
          )}

          {showReport && state.report && (
            <section>
              <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
                Onboarding Report — {state.clientName}
              </p>
              <ReportView report={state.report} evalScores={state.evalScores ?? undefined} />
            </section>
          )}

          {/* Idle welcome */}
          {state.workflowStatus === "idle" && (
            <div className="flex-1 flex items-center justify-center text-center text-gray-600">
              <div>
                <p className="text-2xl mb-2">🤖</p>
                <p className="text-sm">Enter a client name and click <strong className="text-gray-400">Start Onboarding</strong> to begin.</p>
              </div>
            </div>
          )}

          {/* Bottom strip: memory + cost */}
          {state.workflowStatus !== "idle" && (
            <div className="grid grid-cols-2 gap-4 mt-auto">
              <section className="border border-gray-800 rounded-lg p-3">
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-2">
                  Memory (pgvector)
                </p>
                <MemoryPanel memories={state.memories} />
              </section>
              <CostDashboard data={state.costData} />
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
