/**
 * ReportView.tsx — Renders the final onboarding report with eval scores.
 * Shows executive summary, recommendations, channel strategy, and LLM-as-judge scores.
 */
import { useState } from "react";
import type { OnboardingReport, EvalScores } from "../types";

interface ReportViewProps {
  report: OnboardingReport;
  evalScores?: EvalScores;
}

const SCORE_COLOR = (score: number): string => {
  if (score >= 4) return "text-green-400";
  if (score >= 3) return "text-amber-400";
  return "text-red-400";
};

const EVAL_LABELS: Record<string, string> = {
  completeness:   "Completeness",
  actionability:  "Actionability",
  accuracy:       "Accuracy",
  clarity:        "Clarity",
  overall:        "Overall",
};

/** Final structured onboarding report with LLM-as-judge eval scores. */
export function ReportView({ report, evalScores }: ReportViewProps) {
  const [showRaw, setShowRaw] = useState(false);

  return (
    <div className="flex flex-col gap-4">
      {/* Eval scores */}
      {evalScores && (
        <div className="border border-gray-700 rounded-lg p-3">
          <p className="text-xs font-medium text-gray-400 mb-2 uppercase tracking-wide">
            LLM-as-Judge Scores
          </p>
          <div className="grid grid-cols-5 gap-2 text-center">
            {(["completeness", "actionability", "accuracy", "clarity", "overall"] as const).map((dim) => (
              <div key={dim} className="flex flex-col items-center gap-0.5">
                <span className={`text-lg font-bold ${SCORE_COLOR(evalScores[dim] ?? 0)}`}>
                  {(evalScores[dim] ?? 0).toFixed(1)}
                </span>
                <span className="text-xs text-gray-600">{EVAL_LABELS[dim]}</span>
              </div>
            ))}
          </div>
          {evalScores.issues && evalScores.issues.length > 0 && (
            <div className="mt-2 pt-2 border-t border-gray-800">
              <p className="text-xs text-amber-400 mb-1">Issues flagged:</p>
              <ul className="text-xs text-gray-400 list-disc list-inside space-y-0.5">
                {evalScores.issues.map((issue, i) => <li key={i}>{issue}</li>)}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Executive summary */}
      <div className="border border-gray-700 rounded-lg p-3">
        <p className="text-xs font-medium text-gray-400 mb-1 uppercase tracking-wide">
          Executive Summary
        </p>
        <p className="text-sm text-gray-200 leading-relaxed">
          {report.executive_summary ?? "No summary available."}
        </p>
      </div>

      {/* Recommendations */}
      {Array.isArray(report.recommendations) && report.recommendations.length > 0 && (
        <div className="border border-gray-700 rounded-lg p-3">
          <p className="text-xs font-medium text-gray-400 mb-2 uppercase tracking-wide">
            Recommendations
          </p>
          <ol className="text-sm text-gray-200 list-decimal list-inside space-y-1">
            {report.recommendations.map((rec, i) => {
              // LLMs sometimes return recommendation objects instead of plain strings
              const text =
                typeof rec === "string"
                  ? rec
                  : (rec as Record<string, unknown>).recommendation as string
                    ?? (rec as Record<string, unknown>).text as string
                    ?? JSON.stringify(rec);
              return <li key={i}>{text}</li>;
            })}
          </ol>
        </div>
      )}

      {/* Next steps */}
      {Array.isArray(report.next_steps) && report.next_steps.length > 0 && (
        <div className="border border-gray-700 rounded-lg p-3">
          <p className="text-xs font-medium text-gray-400 mb-2 uppercase tracking-wide">
            Next Steps
          </p>
          <ol className="text-sm text-gray-200 list-decimal list-inside space-y-1">
            {report.next_steps.map((step, i) => {
              const text =
                typeof step === "string"
                  ? step
                  : (step as Record<string, unknown>).text as string
                    ?? JSON.stringify(step);
              return <li key={i}>{text}</li>;
            })}
          </ol>
        </div>
      )}

      {/* Raw JSON toggle */}
      <button
        className="text-xs text-gray-600 hover:text-gray-400 text-left transition-colors"
        onClick={() => setShowRaw(!showRaw)}
      >
        {showRaw ? "▲ Hide raw JSON" : "▼ Show raw JSON"}
      </button>
      {showRaw && (
        <pre className="text-xs text-gray-400 bg-gray-900 border border-gray-800 rounded p-3 overflow-auto max-h-60">
          {JSON.stringify(report, null, 2)}
        </pre>
      )}
    </div>
  );
}
