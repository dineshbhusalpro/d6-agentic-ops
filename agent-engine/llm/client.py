"""
llm/client.py — Provider router. Bootstraps the active LLM client at startup.

Checks settings.llm_provider once at import time and binds call_llm and
LLMResponse to the correct provider implementation.

Only the selected provider's module is imported — its SDK is loaded lazily
inside that module's _get_client(), so unused provider packages are never touched.

Adding a new provider: add a new llm/<provider>.py, add an elif branch here.
"""
from config import settings

if settings.llm_provider == "google":
    from llm.gemini import call_gemini as call_llm, GeminiResponse as LLMResponse  # noqa: F401
elif settings.llm_provider == "anthropic":
    from llm.claude import call_claude as call_llm, ClaudeResponse as LLMResponse  # noqa: F401
elif settings.llm_provider == "bedrock":
    from llm.bedrock import call_bedrock as call_llm, BedrockResponse as LLMResponse  # noqa: F401
else:
    raise ValueError(
        f"Unknown LLM_PROVIDER='{settings.llm_provider}'. "
        "Supported values: 'anthropic', 'google', 'bedrock'"
    )
