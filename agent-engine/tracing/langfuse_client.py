"""
tracing/langfuse_client.py — Langfuse observability client and helpers.
Wraps every LLM call and tool execution in Langfuse traces.
Gracefully degrades — if Langfuse is unreachable, runs continue untraced.
"""
import logging
from typing import Any, Optional
from config import settings

logger = logging.getLogger(__name__)


class LangfuseTracer:
    """
    Thin wrapper around the Langfuse SDK for d6-agent-ops.
    Provides typed helpers for traces, spans, generations, and scores.

    All credentials come from config.py (settings.langfuse_*).
    Graceful degradation: methods return None if client is not initialized.
    """

    def __init__(self) -> None:
        """Initialize the Langfuse client from settings."""
        self._client: Any = None
        try:
            from langfuse import Langfuse  # type: ignore[import-untyped]

            self._client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                host=settings.langfuse_host,
            )
            logger.info("Langfuse tracing enabled (host=%s)", settings.langfuse_host)
        except Exception as exc:
            logger.warning("Langfuse init failed — tracing disabled: %s", exc)

    @property
    def _enabled(self) -> bool:
        return self._client is not None

    def start_trace(self, run_id: str, client_name: str) -> Optional[Any]:
        """Start a new top-level Langfuse trace for a workflow run."""
        if not self._enabled:
            return None
        try:
            return self._client.trace(
                id=run_id,
                name=f"onboard-{client_name}-{run_id}",
                metadata={"client_name": client_name, "run_id": run_id},
            )
        except Exception as exc:
            logger.warning("start_trace failed: %s", exc)
            return None

    def start_span(
        self,
        trace: Any,
        name: str,
        input_data: dict | None = None,
    ) -> Optional[Any]:
        """Start a child span within a trace."""
        if not self._enabled or trace is None:
            return None
        try:
            return trace.span(name=name, input=input_data or {})
        except Exception as exc:
            logger.warning("start_span(%s) failed: %s", name, exc)
            return None

    def end_span(self, span: Any, output: dict | None = None) -> None:
        """End a span with optional output data."""
        if span is None:
            return
        try:
            span.end(output=output or {})
        except Exception as exc:
            logger.warning("end_span failed: %s", exc)

    def log_generation(
        self,
        parent: Any,
        name: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cache_hit: bool,
        latency_ms: int,
        prompt: str = "",
        completion: str = "",
    ) -> None:
        """Log an LLM generation with token counts and cache info."""
        if not self._enabled or parent is None:
            return
        try:
            parent.generation(
                name=name,
                model=model,
                input=prompt,
                output=completion,
                usage={
                    "input": input_tokens,
                    "output": output_tokens,
                },
                metadata={
                    "cache_hit": cache_hit,
                    "latency_ms": latency_ms,
                },
            )
        except Exception as exc:
            logger.warning("log_generation(%s) failed: %s", name, exc)

    def log_score(self, trace: Any, name: str, value: float) -> None:
        """Log an evaluation score on a trace (e.g., completeness=4.0)."""
        if not self._enabled or trace is None:
            return
        try:
            self._client.score(
                trace_id=trace.id,
                name=name,
                value=value,
            )
        except Exception as exc:
            logger.warning("log_score(%s) failed: %s", name, exc)

    def log_event(self, trace: Any, name: str, data: dict) -> None:
        """Log a custom event on a trace (e.g., cost-summary, human-decision)."""
        if not self._enabled or trace is None:
            return
        try:
            trace.event(name=name, metadata=data)
        except Exception as exc:
            logger.warning("log_event(%s) failed: %s", name, exc)

    def end_trace(self, trace: Any) -> None:
        """Flush and close a trace."""
        if not self._enabled or trace is None:
            return
        try:
            self._client.flush()
        except Exception as exc:
            logger.warning("end_trace flush failed: %s", exc)


# Module-level singleton — import this: from tracing.langfuse_client import tracer
tracer = LangfuseTracer()
