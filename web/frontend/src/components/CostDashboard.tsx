/**
 * CostDashboard.tsx — Token usage and cost savings visualization.
 * The "demo-killer" component — shows savings from model routing + prompt caching.
 * Status: SCAFFOLD — implemented in Step 20.
 */

import type { CostData } from "../types";

interface CostDashboardProps {
  data: CostData | null;
}

/** Cost dashboard showing actual vs baseline cost and savings percentage. */
export function CostDashboard({ data }: CostDashboardProps) {
  if (!data) {
    return (
      <div className="border border-gray-800 rounded-lg p-4">
        <h3 className="text-sm font-medium text-gray-400 mb-2">Cost Dashboard</h3>
        <div className="text-xs text-gray-600 italic">Cost data appears after run completes...</div>
      </div>
    );
  }

  return (
    <div className="border border-gray-800 rounded-lg p-4">
      <h3 className="text-sm font-medium mb-3">Cost Dashboard</h3>
      <div className="flex flex-col gap-2 text-sm">
        <div className="flex justify-between">
          <span className="text-gray-400">Run cost</span>
          <span className="text-gray-100">${data.actual.toFixed(4)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">Without optimizations</span>
          <span className="text-gray-400 line-through">${data.baseline.toFixed(4)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-green-400 font-medium">Savings</span>
          <span className="text-green-400 font-medium">{data.savings_pct.toFixed(0)}%</span>
        </div>
        {/* Savings progress bar */}
        <div className="h-2 bg-gray-800 rounded-full overflow-hidden mt-1">
          <div
            className="h-full bg-green-500 rounded-full transition-all duration-500"
            style={{ width: `${Math.min(data.savings_pct, 100)}%` }}
          />
        </div>
        {data.cache_hit_rate !== undefined && (
          <div className="flex justify-between text-xs text-gray-500 mt-1">
            <span>Cache hit rate</span>
            <span>{(data.cache_hit_rate * 100).toFixed(0)}%</span>
          </div>
        )}
      </div>
    </div>
  );
}
