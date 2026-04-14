"""
optimizations/cost_tracker.py — Per-call token logging and cost calculation.
Tracks actual cost (with routing + caching) vs baseline (Sonnet, no cache).
Status: SCAFFOLD — implemented in Step 9.
"""
from dataclasses import dataclass, field
from typing import Any


# Approximate pricing per 1M tokens (USD)
PRICING: dict[str, dict[str, float]] = {
    # ── Anthropic ────────────────────────────────────────────
    "claude-haiku-4-5-20251001": {
        "input": 0.80,
        "output": 4.00,
        "cache_read": 0.08,
        "cache_write": 1.00,
    },
    "claude-sonnet-4-20250514": {
        "input": 3.00,
        "output": 15.00,
        "cache_read": 0.30,
        "cache_write": 3.75,
    },
    # ── AWS Bedrock (Anthropic models via Bedrock) ────────────
    "anthropic.claude-3-5-haiku-20241022-v1:0": {
        "input": 1.00,
        "output": 5.00,
        "cache_read": 0.0,
        "cache_write": 0.0,
    },
    "anthropic.claude-3-5-sonnet-20241022-v2:0": {
        "input": 3.00,
        "output": 15.00,
        "cache_read": 0.0,
        "cache_write": 0.0,
    },
    # ── AWS Bedrock (Amazon Nova models) ─────────────────────
    "us.amazon.nova-lite-v1:0": {
        "input": 0.06,
        "output": 0.24,
        "cache_read": 0.0,
        "cache_write": 0.0,
    },
    "us.amazon.nova-pro-v1:0": {
        "input": 0.80,
        "output": 3.20,
        "cache_read": 0.0,
        "cache_write": 0.0,
    },
    "amazon.nova-lite-v1:0": {
        "input": 0.06,
        "output": 0.24,
        "cache_read": 0.0,
        "cache_write": 0.0,
    },
    "amazon.nova-pro-v1:0": {
        "input": 0.80,
        "output": 3.20,
        "cache_read": 0.0,
        "cache_write": 0.0,
    },
    # ── Google Gemini ─────────────────────────────────────────
    "gemini-2.0-flash": {
        "input": 0.10,
        "output": 0.40,
        "cache_read": 0.025,
        "cache_write": 0.0,
    },
    "gemini-1.5-flash": {
        "input": 0.075,
        "output": 0.30,
        "cache_read": 0.02,
        "cache_write": 0.0,
    },
    "gemini-1.5-pro": {
        "input": 1.25,
        "output": 5.00,
        "cache_read": 0.31,
        "cache_write": 0.0,
    },
}

def _baseline_model() -> str:
    """
    Return the baseline model ID for cost comparison.
    Delegates to model_router.get_baseline_model() which reads the active provider
    from settings — no model names are hardcoded here.
    Baseline = the most capable (expensive) model for the active provider,
    i.e. what the run would cost if model routing were disabled.
    """
    from optimizations.model_router import model_router
    return model_router.get_baseline_model()


def _fallback_pricing() -> dict[str, float]:
    """Return pricing for unknown models — fall back to the active provider's default."""
    return PRICING.get(_baseline_model(), {"input": 0.0, "output": 0.0, "cache_read": 0.0, "cache_write": 0.0})


@dataclass
class CallRecord:
    """Record of a single LLM API call."""

    model: str
    task: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    @property
    def cache_hit(self) -> bool:
        """True if any tokens were served from cache."""
        return self.cache_read_tokens > 0


@dataclass
class CostTracker:
    """
    Accumulates token usage across all LLM calls in a workflow run.
    Calculates actual cost and baseline cost for savings comparison.

    Usage:
        tracker = CostTracker()
        tracker.log_call(model="claude-haiku-...", task="tool_selection",
                         input_tokens=500, output_tokens=100)
        summary = tracker.get_summary()
    """

    calls: list[CallRecord] = field(default_factory=list)

    def log_call(
        self,
        model: str,
        task: str,
        input_tokens: int,
        output_tokens: int,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
    ) -> None:
        """
        Record a completed LLM API call.

        Args:
            model: Anthropic model ID used
            task: Task type (for reporting)
            input_tokens: Number of input tokens consumed
            output_tokens: Number of output tokens generated
            cache_read_tokens: Tokens served from Anthropic's prompt cache
            cache_write_tokens: Tokens written to Anthropic's prompt cache
        """
        self.calls.append(
            CallRecord(
                model=model,
                task=task,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cache_read_tokens=cache_read_tokens,
                cache_write_tokens=cache_write_tokens,
            )
        )

    def get_summary(self) -> dict[str, Any]:
        """
        Calculate and return cost summary for the CostDashboard.

        Returns:
            {
                "total_cost_usd": float,
                "baseline_cost_usd": float,
                "savings_usd": float,
                "savings_percentage": float,
                "cache_hit_rate": float,
                "model_breakdown": {model: {calls, input_tokens, output_tokens}},
            }
        """
        total_cost = 0.0
        baseline_cost = 0.0
        model_breakdown: dict[str, dict[str, int]] = {}
        cache_hits = 0

        # Baseline model comes from config — no hardcoded model names here
        baseline_pricing = PRICING.get(_baseline_model(), _fallback_pricing())

        for record in self.calls:
            pricing = PRICING.get(record.model, _fallback_pricing())

            # Actual cost: standard input + cache_read (cheaper) + cache_write + output
            actual = (
                record.input_tokens * pricing["input"] / 1_000_000
                + record.cache_read_tokens * pricing["cache_read"] / 1_000_000
                + record.cache_write_tokens * pricing["cache_write"] / 1_000_000
                + record.output_tokens * pricing["output"] / 1_000_000
            )
            total_cost += actual

            # Baseline: all tokens at the provider's top model rate, no caching
            total_input = record.input_tokens + record.cache_read_tokens + record.cache_write_tokens
            baseline = (
                total_input * baseline_pricing["input"] / 1_000_000
                + record.output_tokens * baseline_pricing["output"] / 1_000_000
            )
            baseline_cost += baseline

            if record.cache_hit:
                cache_hits += 1

            # Aggregate per-model breakdown
            mb = model_breakdown.setdefault(
                record.model, {"calls": 0, "input_tokens": 0, "output_tokens": 0}
            )
            mb["calls"] += 1
            mb["input_tokens"] += record.input_tokens + record.cache_read_tokens
            mb["output_tokens"] += record.output_tokens

        savings = baseline_cost - total_cost
        savings_pct = (savings / baseline_cost * 100) if baseline_cost > 0 else 0.0
        cache_hit_rate = (cache_hits / len(self.calls)) if self.calls else 0.0

        return {
            "total_cost_usd": round(total_cost, 6),
            "baseline_cost_usd": round(baseline_cost, 6),
            "savings_usd": round(savings, 6),
            "savings_percentage": round(savings_pct, 1),
            "cache_hit_rate": round(cache_hit_rate, 3),
            "model_breakdown": model_breakdown,
        }
