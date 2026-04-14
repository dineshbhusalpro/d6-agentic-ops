"""
optimizations/prompt_cache.py — Builds Anthropic prompt-cached message structures.
The static system prompt (agent_identity + tool_instructions + safety_guidelines)
is marked with cache_control so Anthropic caches it across calls.
Only client-specific content changes per request.
"""
from typing import Any
from config import settings


def build_cached_messages(cacheable_prefix: str, user_content: str) -> list[dict[str, Any]]:
    """
    Build the messages list for an Anthropic API call with prompt caching enabled.

    The cacheable_prefix (system prompt) is marked with cache_control: ephemeral.
    This tells Anthropic to cache it — subsequent calls with the same prefix
    skip re-processing it, saving 60-80% on input token costs.

    Args:
        cacheable_prefix: Static content to cache (system prompt + tool schemas)
        user_content: Dynamic content unique to this call (client context, query)

    Returns:
        messages list ready for anthropic.messages.create()
    """
    if not settings.enable_prompt_caching:
        return [{"role": "user", "content": user_content}]

    return [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": cacheable_prefix,
                    "cache_control": {"type": "ephemeral"},
                },
                {
                    "type": "text",
                    "text": user_content,
                },
            ],
        }
    ]


def build_system_with_cache(cacheable_prefix: str) -> list[dict[str, Any]]:
    """
    Build the system parameter (as content blocks) with cache_control applied.

    Args:
        cacheable_prefix: Static system prompt content to cache

    Returns:
        system content blocks list for anthropic.messages.create(system=...)
    """
    if not settings.enable_prompt_caching:
        return [{"type": "text", "text": cacheable_prefix}]

    return [
        {
            "type": "text",
            "text": cacheable_prefix,
            "cache_control": {"type": "ephemeral"},
        }
    ]
