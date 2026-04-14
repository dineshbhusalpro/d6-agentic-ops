/**
 * MemoryPanel.tsx — Shows stored and retrieved pgvector memories.
 * Displays content previews, similarity scores, and time-decay info.
 */

import type { MemoryEntry } from "../types";

interface MemoryPanelProps {
  memories: MemoryEntry[];
}

/** Panel showing pgvector memory storage and retrieval activity. */
export function MemoryPanel({ memories }: MemoryPanelProps) {
  const stored = memories.filter((m) => m.type === "stored");
  const retrieved = memories.filter((m) => m.type === "retrieved");

  if (memories.length === 0) {
    return (
      <div className="text-xs text-gray-600 italic">
        Memory activity appears here during the run…
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2 text-xs">
      {/* Summary badges */}
      <div className="flex gap-3">
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-purple-500 inline-block" />
          <span className="text-gray-400">
            <span className="text-gray-200 font-medium">{stored.length}</span> stored
          </span>
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-teal-500 inline-block" />
          <span className="text-gray-400">
            <span className="text-gray-200 font-medium">{retrieved.length}</span> retrieved
          </span>
        </span>
      </div>

      {/* Stored entries */}
      {stored.map((m, i) => (
        <div key={`stored-${i}`} className="flex items-start gap-2 bg-purple-950/20 border border-purple-900/40 rounded px-2 py-1.5">
          <span className="text-purple-400 shrink-0">↑</span>
          <span className="text-gray-300 truncate">{m.content_preview}</span>
          {m.age_days !== undefined && (
            <span className="text-gray-600 shrink-0 ml-auto">{m.age_days}d</span>
          )}
        </div>
      ))}

      {/* Retrieved entries */}
      {retrieved.map((m, i) => (
        <div key={`retrieved-${i}`} className="flex items-start gap-2 bg-teal-950/20 border border-teal-900/40 rounded px-2 py-1.5">
          <span className="text-teal-400 shrink-0">↓</span>
          <span className="text-gray-300 truncate">{m.content_preview}</span>
          {m.similarity !== undefined && (
            <span className="text-gray-600 shrink-0 ml-auto">
              sim={m.similarity.toFixed(2)}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}
