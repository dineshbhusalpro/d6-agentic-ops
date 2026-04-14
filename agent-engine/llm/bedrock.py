"""
llm/bedrock.py — AWS Bedrock Converse API wrapper.

Handles all Bedrock-specific logic: message format translation, tool schema
conversion, and response normalization. Returns BedrockResponse objects that
expose the same interface as ClaudeResponse so callers are provider-agnostic.

Never called directly — always invoked through llm/client.py → llm/__init__.py.

Supported models (set via env vars — see config.py):
    Fast:    anthropic.claude-3-5-haiku-20241022-v1:0
    Quality: anthropic.claude-3-5-sonnet-20241022-v2:0

boto3 is imported lazily inside _get_client() so startup never fails if the
package is not installed or AWS credentials are absent.
"""
import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from config import settings
from optimizations.model_router import TaskType, model_router
from optimizations.cost_tracker import CostTracker

logger = logging.getLogger(__name__)

# Lazy — initialized once at first call
_client: Any = None


def _get_client() -> Any:
    """Return the Bedrock Runtime boto3 client, initializing it on first use."""
    global _client
    if _client is None:
        try:
            import boto3  # type: ignore[import]
        except ImportError as exc:
            raise ImportError(
                "boto3 is required for the 'bedrock' provider. "
                "Install it with: pip install 'boto3>=1.35.0' "
                "or reinstall the project with: pip install -e '.[bedrock]'"
            ) from exc

        kwargs: dict[str, Any] = {"service_name": "bedrock-runtime", "region_name": settings.aws_region}
        if settings.aws_access_key_id:
            kwargs["aws_access_key_id"] = settings.aws_access_key_id
        if settings.aws_secret_access_key:
            kwargs["aws_secret_access_key"] = settings.aws_secret_access_key

        _client = boto3.client(**kwargs)
    return _client


# ── Fake block types (mirror Anthropic SDK object interface) ──

@dataclass
class _TextBlock:
    """Anthropic-compatible text block for Bedrock responses."""

    type: str = "text"
    text: str = ""

    def model_dump(self) -> dict[str, Any]:
        return {"type": self.type, "text": self.text}


@dataclass
class _ToolUseBlock:
    """Anthropic-compatible tool_use block for Bedrock responses."""

    type: str = "tool_use"
    id: str = ""
    name: str = ""
    input: dict[str, Any] = field(default_factory=dict)

    def model_dump(self) -> dict[str, Any]:
        return {"type": self.type, "id": self.id, "name": self.name, "input": dict(self.input)}


# ── Unified response type (mirrors ClaudeResponse interface) ──

@dataclass
class BedrockResponse:
    """
    Unified LLM response for Bedrock Converse calls.
    Exposes the same interface as ClaudeResponse so callers need no changes.
    """

    content: list[Any]
    stop_reason: str        # "end_turn" | "tool_use" | "max_tokens"
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    latency_ms: int

    @property
    def cache_hit(self) -> bool:
        """Bedrock caching not used — always False."""
        return False

    def first_text(self) -> str:
        """Return text of the first text block, or empty string."""
        for block in self.content:
            if hasattr(block, "type") and block.type == "text":
                return block.text if hasattr(block, "text") else ""
        return ""

    def tool_use_blocks(self) -> list[Any]:
        """Return all tool_use content blocks."""
        return [b for b in self.content if hasattr(b, "type") and b.type == "tool_use"]


# ── Message / tool translation helpers ───────────────────────

def _messages_to_bedrock(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Translate Anthropic-format messages → Bedrock Converse messages format.

    Role mapping:   "assistant" → "assistant",  "user" → "user"
    Block mapping:
        text        → {"text": "..."}
        tool_use    → {"toolUse": {"toolUseId": ..., "name": ..., "input": {...}}}
        tool_result → {"toolResult": {"toolUseId": ..., "content": [{"text": "..."}]}}
    """
    result: list[dict[str, Any]] = []
    for msg in messages:
        role = msg["role"]  # "user" | "assistant" — same in Bedrock
        content = msg["content"]
        parts: list[dict[str, Any]] = []

        if isinstance(content, str):
            parts.append({"text": content})
        elif isinstance(content, list):
            for block in content:
                if not isinstance(block, dict):
                    block = block.model_dump() if hasattr(block, "model_dump") else {}
                btype = block.get("type", "")

                if btype == "text":
                    parts.append({"text": block.get("text", "")})

                elif btype == "tool_use":
                    parts.append({
                        "toolUse": {
                            "toolUseId": block.get("id", f"call_{uuid.uuid4().hex[:16]}"),
                            "name": block["name"],
                            "input": block.get("input", {}),
                        }
                    })

                elif btype == "tool_result":
                    raw = block.get("content", "")
                    # Bedrock wants content as a list of typed blocks
                    if isinstance(raw, str):
                        tool_content: list[dict[str, Any]] = [{"text": raw}]
                    elif isinstance(raw, dict):
                        tool_content = [{"json": raw}]
                    else:
                        tool_content = [{"text": str(raw)}]

                    parts.append({
                        "toolResult": {
                            "toolUseId": block.get("tool_use_id", ""),
                            "content": tool_content,
                        }
                    })

        if parts:
            result.append({"role": role, "content": parts})
    return result


def _tools_to_bedrock(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Convert Anthropic tool schemas → Bedrock toolSpec format.
    Anthropic uses "input_schema"; Bedrock uses "inputSchema": {"json": ...}.
    """
    specs = []
    for t in tools:
        spec: dict[str, Any] = {
            "toolSpec": {
                "name": t["name"],
                "description": t.get("description", ""),
            }
        }
        if "input_schema" in t:
            spec["toolSpec"]["inputSchema"] = {"json": t["input_schema"]}
        specs.append(spec)
    return specs


def _blocks_from_bedrock(content_blocks: list[dict[str, Any]]) -> list[Any]:
    """
    Convert Bedrock Converse response content blocks → Anthropic-compatible block objects.
    """
    blocks: list[Any] = []
    for block in content_blocks:
        if "text" in block:
            blocks.append(_TextBlock(text=block["text"]))
        elif "toolUse" in block:
            tu = block["toolUse"]
            blocks.append(_ToolUseBlock(
                id=tu.get("toolUseId", f"call_{uuid.uuid4().hex[:16]}"),
                name=tu.get("name", ""),
                input=tu.get("input", {}),
            ))
    return blocks


def _map_stop_reason(bedrock_reason: str) -> str:
    """Map Bedrock stopReason → our normalized stop_reason string."""
    mapping = {
        "end_turn": "end_turn",
        "tool_use": "tool_use",
        "max_tokens": "max_tokens",
        "stop_sequence": "end_turn",
    }
    return mapping.get(bedrock_reason, "end_turn")


# ── Public call function ──────────────────────────────────────

async def call_bedrock(
    task: TaskType,
    system_prefix: str,
    messages: list[dict[str, Any]],
    tools: Optional[list[dict[str, Any]]] = None,
    cost_tracker: Optional[CostTracker] = None,
    max_tokens: int = settings.llm_default_max_tokens,
) -> BedrockResponse:
    """
    Make a Bedrock Converse API call with model routing and cost logging.
    Accepts Anthropic-format messages and tools — translates internally.
    boto3 is synchronous; the call runs in a thread pool via asyncio.to_thread().

    Args:
        task: Task type used by ModelRouter to pick the Bedrock model
        system_prefix: Static system prompt passed as system content
        messages: Conversation messages in Anthropic format
        tools: Optional tool schemas in Anthropic format
        cost_tracker: If provided, logs token usage for this call
        max_tokens: Maximum output tokens (default from settings)

    Returns:
        BedrockResponse with Anthropic-compatible content blocks
    """
    client = _get_client()
    model = model_router.get_model(task)

    bedrock_messages = _messages_to_bedrock(messages)

    kwargs: dict[str, Any] = {
        "modelId": model,
        "messages": bedrock_messages,
        "inferenceConfig": {"maxTokens": max_tokens},
    }
    if system_prefix:
        kwargs["system"] = [{"text": system_prefix}]
    if tools:
        kwargs["toolConfig"] = {"tools": _tools_to_bedrock(tools)}

    start_ms = time.monotonic()
    # boto3 is synchronous — run in thread pool to not block the event loop
    response = await asyncio.to_thread(client.converse, **kwargs)
    latency_ms = int((time.monotonic() - start_ms) * 1000)

    output_msg = response.get("output", {}).get("message", {})
    content_blocks = output_msg.get("content", [])
    blocks = _blocks_from_bedrock(content_blocks)

    raw_stop = response.get("stopReason", "end_turn")
    stop = _map_stop_reason(raw_stop)

    usage = response.get("usage", {})
    input_tokens = usage.get("inputTokens", 0)
    output_tokens = usage.get("outputTokens", 0)

    if cost_tracker is not None:
        cost_tracker.log_call(
            model=model,
            task=task,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    logger.debug(
        "bedrock call: model=%s task=%s in=%d out=%d stop=%s latency=%dms",
        model, task, input_tokens, output_tokens, stop, latency_ms,
    )

    return BedrockResponse(
        content=blocks,
        stop_reason=stop,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=0,
        cache_write_tokens=0,
        latency_ms=latency_ms,
    )
