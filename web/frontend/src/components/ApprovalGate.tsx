/**
 * ApprovalGate.tsx — Research summary display with Approve/Reject buttons.
 * Shown when the workflow pauses at the human-in-the-loop checkpoint.
 */
import { useState } from "react";
import type { ResearchSummary } from "../types";

interface ApprovalGateProps {
  runId: string;
  summary: ResearchSummary;
  onDecision: (approved: boolean, feedback?: string) => void;
}

/** Approval gate shown during human-in-the-loop interrupt. */
export function ApprovalGate({ summary, onDecision }: ApprovalGateProps) {
  const [feedback, setFeedback] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleDecision = async (approved: boolean) => {
    setSubmitting(true);
    await onDecision(approved, feedback || undefined);
  };

  return (
    <div className="border border-amber-700 rounded-lg p-4 bg-amber-950/20 flex flex-col gap-4">
      <div className="flex items-center gap-2">
        <span className="text-amber-400 text-lg">⏸</span>
        <h3 className="font-medium text-amber-400">Awaiting Approval</h3>
      </div>

      <div className="text-sm text-gray-300">
        Research complete for <strong className="text-white">{summary.client_name}</strong>.
      </div>

      {/* Key findings */}
      {summary.key_findings.length > 0 && (
        <div>
          <p className="text-xs font-medium text-gray-400 mb-1 uppercase tracking-wide">Key Findings</p>
          <ul className="text-sm text-gray-300 list-disc list-inside space-y-1">
            {summary.key_findings.slice(0, 4).map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Recommended channels */}
      {summary.recommended_channels.length > 0 && (
        <div>
          <p className="text-xs font-medium text-gray-400 mb-1 uppercase tracking-wide">Recommended Channels</p>
          <div className="flex flex-wrap gap-1">
            {summary.recommended_channels.map((ch, i) => (
              <span key={i} className="bg-blue-900/40 border border-blue-700 rounded px-2 py-0.5 text-xs text-blue-300">
                {ch}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Competitors */}
      {summary.competitors.length > 0 && (
        <div>
          <p className="text-xs font-medium text-gray-400 mb-1 uppercase tracking-wide">Competitors</p>
          <div className="flex flex-wrap gap-1">
            {summary.competitors.map((c, i) => (
              <span key={i} className="bg-gray-800 border border-gray-700 rounded px-2 py-0.5 text-xs text-gray-300">
                {c}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Tools used */}
      {summary.tools_used.length > 0 && (
        <p className="text-xs text-gray-500">
          Tools used: {summary.tools_used.join(", ")}
        </p>
      )}

      {/* Optional feedback */}
      <textarea
        className="bg-gray-800 border border-gray-700 rounded px-3 py-2 text-sm w-full focus:outline-none focus:border-amber-500 resize-none"
        rows={2}
        placeholder="Optional feedback for the report generation…"
        value={feedback}
        onChange={(e) => setFeedback(e.target.value)}
        disabled={submitting}
      />

      <div className="flex gap-2">
        <button
          className="flex-1 bg-green-700 hover:bg-green-600 text-white rounded px-4 py-2 text-sm font-medium disabled:opacity-50 transition-colors"
          onClick={() => handleDecision(true)}
          disabled={submitting}
        >
          ✓ Approve
        </button>
        <button
          className="flex-1 bg-red-800 hover:bg-red-700 text-white rounded px-4 py-2 text-sm font-medium disabled:opacity-50 transition-colors"
          onClick={() => handleDecision(false)}
          disabled={submitting}
        >
          ✗ Reject
        </button>
      </div>
    </div>
  );
}
