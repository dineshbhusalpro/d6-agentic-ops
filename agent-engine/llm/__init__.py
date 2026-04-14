"""
llm/ — Multi-provider LLM package.

Exposes a single unified interface regardless of provider:

    from llm import call_llm, LLMResponse

The active provider is selected at startup from settings.llm_provider.
Supported providers: 'anthropic', 'google', 'bedrock'

Each provider SDK is imported lazily — only the active provider's package
is loaded at runtime. Unused providers have zero import overhead.
"""
from llm.client import call_llm, LLMResponse  # noqa: F401

__all__ = ["call_llm", "LLMResponse"]
