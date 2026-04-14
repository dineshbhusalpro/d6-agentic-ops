/**
 * WorkflowStatus.tsx — 3-node workflow progress indicator.
 * Shows research → approve → report with color-coded status.
 */

import { Fragment } from "react";
import type { NodeState, NodeStatus } from "../types";

interface WorkflowStatusProps {
  nodeStatus: NodeState;
}

const NODE_LABELS: Record<string, string> = {
  research: "Research",
  approve: "Approve",
  report: "Report",
};

function nodeClasses(status: NodeStatus): string {
  switch (status) {
    case "running":
      return "bg-blue-900 border-blue-500 text-blue-300 animate-pulse";
    case "complete":
      return "bg-green-900 border-green-500 text-green-300";
    case "error":
      return "bg-red-900 border-red-600 text-red-300";
    case "awaiting_approval":
      return "bg-amber-900 border-amber-500 text-amber-300";
    default:
      return "bg-gray-800 border-gray-700 text-gray-500";
  }
}

function nodeIcon(status: NodeStatus): string {
  switch (status) {
    case "complete":        return "✓";
    case "error":           return "✗";
    case "awaiting_approval": return "⏸";
    case "running":         return "●";
    default:                return "○";
  }
}

/** Horizontal 3-step workflow progress indicator. */
export function WorkflowStatus({ nodeStatus }: WorkflowStatusProps) {
  const nodes = (["research", "approve", "report"] as const);

  return (
    <div className="flex items-center gap-2">
      {nodes.map((node, i) => (
        <Fragment key={node}>
          <div className="flex flex-col items-center gap-1 min-w-[72px]">
            <div
              className={`w-12 h-12 rounded-lg border-2 flex items-center justify-center text-lg font-bold transition-all duration-300 ${nodeClasses(nodeStatus[node])}`}
            >
              {nodeIcon(nodeStatus[node])}
            </div>
            <span className="text-xs text-gray-400">{NODE_LABELS[node]}</span>
          </div>
          {i < 2 && (
            <div className="flex-1 h-px bg-gray-700 mb-5" />
          )}
        </Fragment>
      ))}
    </div>
  );
}
