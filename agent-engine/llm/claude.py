"""
llm/claude.py — Anthropic Claude API wrapper.
Wires together: ModelRouter, PromptCache, CostTracker, and the Anthropic SDK.

anthropic is imported lazily inside _get_client() so startup never fails if the
package is not installed or ANTHROPIC_API_KEY is absent.
"""
import logging
import time
from dataclasses import dataclass
from typing import Any, Optional

from config import settings
from optimizations.model_router import TaskType, model_router
from optimizations.prompt_cache import build_system_with_cache
from optimizations.cost_tracker import CostTracker

logger = logging.getLogger(__name__)

# Shared async client — initialized lazily on first call
_client: Any = None


def _get_client() -> Any:
    """Return the Anthropic async client, initializing it on first use."""
    global _client
    if _client is None:
        try:
            import anthropic  # type: ignore[import]
        except ImportError as exc:
            raise ImportError(
                "anthropic is required for the 'anthropic' provider. "
                "Install it with: pip install 'anthropic>=0.40.0' "
                "or reinstall the project with: pip install -e '.[anthropic]'"
            ) from exc
        if not settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set in .env")
        _client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    return _client


@dataclass
class ClaudeResponse:
    """Structured result from a Claude API call."""

    content: list[Any]      # Raw content blocks (text, tool_use, etc.)
    stop_reason: str        # "end_turn" | "tool_use" | "max_tokens"
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    latency_ms: int

    @property
    def cache_hit(self) -> bool:
        """True if any tokens were served from the prompt cache."""
        return self.cache_read_tokens > 0

    def first_text(self) -> str:
        """Return the text of the first TextBlock, or empty string."""
        for block in self.content:
            if hasattr(block, "type") and block.type == "text":
                return block.text
        return ""

    def tool_use_blocks(self) -> list[Any]:
        """Return all ToolUseBlock content blocks."""
        return [b for b in self.content if hasattr(b, "type") and b.type == "tool_use"]


async def call_claude(
    task: TaskType,
    system_prefix: str,
    messages: list[dict[str, Any]],
    tools: Optional[list[dict[str, Any]]] = None,
    cost_tracker: Optional[CostTracker] = None,
    max_tokens: int = settings.llm_default_max_tokens,
) -> ClaudeResponse:
    """
    Make a Claude API call with model routing, prompt caching, and cost logging.

    Args:
        task: Task type used by ModelRouter to select the cheapest sufficient model
        system_prefix: Static system prompt (cache_control-wrapped if caching enabled)
        messages: Conversation messages list (role/content dicts)
        tools: Optional list of Claude tool schemas (Anthropic format)
        cost_tracker: If provided, logs token usage for this call
        max_tokens: Maximum output tokens (default 4096)

    Returns:
        ClaudeResponse with content blocks, usage counters, and latency
    """
    client = _get_client()
    model = model_router.get_model(task)
    system_blocks = build_system_with_cache(system_prefix)

    kwargs: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "system": system_blocks,
        "messages": messages,
    }
    if tools:
        kwargs["tools"] = tools

    start_ms = time.monotonic()
    response = await client.messages.create(**kwargs)
    latency_ms = int((time.monotonic() - start_ms) * 1000)

    usage = response.usage
    cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
    cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    input_tokens = usage.input_tokens
    output_tokens = usage.output_tokens

    if cost_tracker is not None:
        cost_tracker.log_call(
            model=model,
            task=task,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read,
            cache_write_tokens=cache_write,
        )

    logger.debug(
        "claude call: model=%s task=%s in=%d out=%d cache_read=%d latency=%dms",
        model, task, input_tokens, output_tokens, cache_read, latency_ms,
    )

    return ClaudeResponse(
        content=response.content,
        stop_reason=response.stop_reason,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
        latency_ms=latency_ms,
    )
