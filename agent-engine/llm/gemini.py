"""
llm/gemini.py — Google Gemini API wrapper.

Handles all Gemini-specific logic: message format translation, tool schema
conversion, and response normalization. Returns GeminiResponse objects that
expose the same interface as ClaudeResponse so callers are provider-agnostic.

Never called directly — always invoked through llm/client.py → llm/__init__.py.
"""
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from config import settings
from optimizations.model_router import TaskType, model_router
from optimizations.cost_tracker import CostTracker

logger = logging.getLogger(__name__)

# Lazy — initialized once at first call if GOOGLE_API_KEY is set
_client: Any = None


def _get_client() -> Any:
    """Return the Gemini async client, initializing it on first use."""
    global _client
    if _client is None:
        if not settings.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY is not set in .env")
        from google import genai  # type: ignore[import]
        _client = genai.Client(api_key=settings.google_api_key)
    return _client


# ── Fake block types (mirror Anthropic SDK object interface) ──

@dataclass
class _TextBlock:
    """Anthropic-compatible text block for Gemini responses."""

    type: str = "text"
    text: str = ""

    def model_dump(self) -> dict[str, Any]:
        return {"type": self.type, "text": self.text}


@dataclass
class _ToolUseBlock:
    """Anthropic-compatible tool_use block for Gemini responses."""

    type: str = "tool_use"
    id: str = ""
    name: str = ""
    input: dict[str, Any] = field(default_factory=dict)

    def model_dump(self) -> dict[str, Any]:
        return {"type": self.type, "id": self.id, "name": self.name, "input": dict(self.input)}


# ── Unified response type (mirrors ClaudeResponse interface) ──

@dataclass
class GeminiResponse:
    """
    Unified LLM response for Gemini calls.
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
        """Gemini caching not used — always False."""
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

def _build_id_to_name(messages: list[dict[str, Any]]) -> dict[str, str]:
    """
    Scan messages to build a {tool_use_id: tool_name} map.
    Needed when translating tool_result → Gemini function_response:
    Gemini requires the tool name, but Anthropic tool_result only stores the id.
    """
    mapping: dict[str, str] = {}
    for msg in messages:
        content = msg.get("content", [])
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    mapping[block["id"]] = block["name"]
    return mapping


def _messages_to_gemini(
    messages: list[dict[str, Any]],
    id_to_name: dict[str, str],
) -> list[dict[str, Any]]:
    """
    Translate Anthropic-format messages → Gemini contents format.

    Role mapping:   "assistant" → "model",  "user" → "user"
    Block mapping:
        text        → {"text": "..."}
        tool_use    → {"function_call": {"name": ..., "args": ...}}
        tool_result → {"function_response": {"name": ..., "response": ...}}
    """
    contents: list[dict[str, Any]] = []
    for msg in messages:
        role = "model" if msg["role"] == "assistant" else "user"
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
                        "function_call": {
                            "name": block["name"],
                            "args": block.get("input", {}),
                        }
                    })

                elif btype == "tool_result":
                    tool_use_id = block.get("tool_use_id", "")
                    name = id_to_name.get(tool_use_id, tool_use_id)
                    raw = block.get("content", "{}")
                    try:
                        response_dict = json.loads(raw) if isinstance(raw, str) else raw
                    except (json.JSONDecodeError, TypeError):
                        response_dict = {"result": str(raw)}
                    parts.append({
                        "function_response": {
                            "name": name,
                            "response": response_dict,
                        }
                    })

        if parts:
            contents.append({"role": role, "parts": parts})
    return contents


def _tools_to_gemini(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Convert Anthropic tool schemas → Gemini function_declarations format.
    Only structural difference: Anthropic uses "input_schema", Gemini uses "parameters".
    """
    declarations = []
    for t in tools:
        decl: dict[str, Any] = {
            "name": t["name"],
            "description": t.get("description", ""),
        }
        if "input_schema" in t:
            decl["parameters"] = t["input_schema"]
        declarations.append(decl)
    return [{"function_declarations": declarations}]


def _parts_to_blocks(parts: list[Any]) -> list[Any]:
    """
    Convert Gemini response parts → Anthropic-compatible block objects.
    Gemini doesn't return tool call IDs — we generate UUIDs.
    """
    blocks: list[Any] = []
    for part in parts:
        if hasattr(part, "text") and part.text:
            blocks.append(_TextBlock(text=part.text))
        elif hasattr(part, "function_call") and part.function_call:
            fc = part.function_call
            args = dict(fc.args) if hasattr(fc.args, "items") else {}
            blocks.append(_ToolUseBlock(
                id=f"call_{uuid.uuid4().hex[:16]}",
                name=fc.name,
                input=args,
            ))
    return blocks


def _stop_reason(candidate: Any) -> str:
    """
    Map Gemini candidate → Anthropic stop_reason string.
    Gemini returns STOP even when function calls are present — detect via parts.
    """
    if any(
        hasattr(p, "function_call") and p.function_call
        for p in candidate.content.parts
    ):
        return "tool_use"
    if "MAX_TOKENS" in str(candidate.finish_reason):
        return "max_tokens"
    return "end_turn"


# ── Public call function ──────────────────────────────────────

async def call_gemini(
    task: TaskType,
    system_prefix: str,
    messages: list[dict[str, Any]],
    tools: Optional[list[dict[str, Any]]] = None,
    cost_tracker: Optional[CostTracker] = None,
    max_tokens: int = settings.llm_default_max_tokens,
) -> GeminiResponse:
    """
    Make a Gemini API call with model routing and cost logging.
    Accepts Anthropic-format messages and tools — translates internally.

    Args:
        task: Task type used by ModelRouter to pick the Gemini model
        system_prefix: Static system prompt passed as system_instruction
        messages: Conversation messages in Anthropic format
        tools: Optional tool schemas in Anthropic format
        cost_tracker: If provided, logs token usage for this call
        max_tokens: Maximum output tokens (default 4096)

    Returns:
        GeminiResponse with Anthropic-compatible content blocks
    """
    from google.genai import types as genai_types  # type: ignore[import]

    client = _get_client()
    model = model_router.get_model(task)

    id_to_name = _build_id_to_name(messages)
    gemini_contents = _messages_to_gemini(messages, id_to_name)
    gemini_tools = _tools_to_gemini(tools) if tools else None

    config_kwargs: dict[str, Any] = {
        "system_instruction": system_prefix,
        "max_output_tokens": max_tokens,
    }
    if gemini_tools:
        config_kwargs["tools"] = gemini_tools

    start_ms = time.monotonic()
    response = await client.aio.models.generate_content(
        model=model,
        contents=gemini_contents,
        config=genai_types.GenerateContentConfig(**config_kwargs),
    )
    latency_ms = int((time.monotonic() - start_ms) * 1000)

    if not response.candidates:
        raise RuntimeError(f"Gemini returned no candidates — possible safety filter: {response}")

    candidate = response.candidates[0]
    content_blocks = _parts_to_blocks(candidate.content.parts)
    stop = _stop_reason(candidate)

    input_tokens = getattr(response.usage_metadata, "prompt_token_count", 0) or 0
    output_tokens = getattr(response.usage_metadata, "candidates_token_count", 0) or 0

    if cost_tracker is not None:
        cost_tracker.log_call(
            model=model,
            task=task,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    logger.debug(
        "gemini call: model=%s task=%s in=%d out=%d stop=%s latency=%dms",
        model, task, input_tokens, output_tokens, stop, latency_ms,
    )

    return GeminiResponse(
        content=content_blocks,
        stop_reason=stop,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=0,
        cache_write_tokens=0,
        latency_ms=latency_ms,
    )
