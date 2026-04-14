/**
 * ToolCallLog.tsx — Displays tool calls Claude made during research.
 * Shows tool name, input parameters, output data, and duration.
 */
import { useState } from "react";
import type { ToolCall } from "../types";

interface ToolCallLogProps {
  toolCalls: ToolCall[];
}

const STATUS_COLORS: Record<ToolCall["status"], string> = {
  calling: "text-blue-400 animate-pulse",
  complete: "text-green-400",
  error: "text-red-400",
};

/** Scrollable log of tool calls made by Claude during the research node. */
export function ToolCallLog({ toolCalls }: ToolCallLogProps) {
  const [expanded, setExpanded] = useState<number | null>(null);

  if (toolCalls.length === 0) {
    return (
      <div className="text-sm text-gray-500 italic">
        Tool calls will appear here during research…
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-1.5 max-h-80 overflow-y-auto pr-1">
      {toolCalls.map((call, i) => (
        <div
          key={i}
          className="bg-gray-900 border border-gray-800 rounded p-2.5 text-xs font-mono cursor-pointer hover:border-gray-600 transition-colors"
          onClick={() => setExpanded(expanded === i ? null : i)}
        >
          {/* Header row */}
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <span className={`shrink-0 ${STATUS_COLORS[call.status]}`}>
                {call.status === "calling" ? "→" : call.status === "complete" ? "✓" : "✗"}
              </span>
              <span className="text-blue-300 font-semibold truncate">{call.tool}</span>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              {call.duration_ms !== undefined && (
                <span className="text-gray-500">{call.duration_ms}ms</span>
              )}
              <span className="text-gray-600">{expanded === i ? "▲" : "▼"}</span>
            </div>
          </div>

          {/* Expanded detail */}
          {expanded === i && (
            <div className="mt-2 pt-2 border-t border-gray-800 space-y-1.5">
              <div>
                <span className="text-gray-500">input: </span>
                <span className="text-gray-300 break-all">
                  {JSON.stringify(call.input, null, 0)}
                </span>
              </div>
              {call.output && (
                <div>
                  <span className="text-gray-500">output: </span>
                  <span className="text-gray-300 break-all">
                    {JSON.stringify(call.output).slice(0, 300)}
                    {JSON.stringify(call.output).length > 300 ? "…" : ""}
                  </span>
                </div>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
