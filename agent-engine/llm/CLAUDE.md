# agent-engine/llm/ — Multi-Provider LLM Package

## Purpose
Provider-agnostic LLM interface. All LLM calls in the project go through
`from llm import call_llm` — the active provider is selected once at startup
based on `LLM_PROVIDER` in `.env`. Adding a new provider means adding one file
and one `elif` branch in `client.py`.

Each provider's SDK is imported **lazily** inside `_get_client()` — unused
provider packages are never touched at runtime.

## File Status

| File | Purpose | Status |
|------|---------|--------|
| \_\_init\_\_.py | Package entry — re-exports call_llm, LLMResponse | ✅ |
| client.py | Provider router — bootstraps active provider at import time | ✅ |
| claude.py | Anthropic Claude wrapper (prompt caching, model routing, lazy import) | ✅ |
| gemini.py | Google Gemini wrapper (message translation, model routing, lazy import) | ✅ |
| bedrock.py | AWS Bedrock Converse wrapper (message translation, asyncio.to_thread) | ✅ |
| openai.py | OpenAI / Azure OpenAI wrapper | ⬜ planned |

## Supported Providers

| LLM_PROVIDER | File | Fast model (env) | Quality model (env) |
|---|---|---|---|
| `anthropic` | claude.py | `MODEL_TOOL_SELECTION` | `MODEL_REPORT_GENERATION` |
| `google` | gemini.py | `MODEL_TOOL_SELECTION_GEMINI` | `MODEL_REPORT_GENERATION_GEMINI` |
| `bedrock` | bedrock.py | `MODEL_TOOL_SELECTION_BEDROCK` | `MODEL_REPORT_GENERATION_BEDROCK` |

## Public Interface
```python
from llm import call_llm, LLMResponse

response: LLMResponse = await call_llm(
    task="tool_selection",        # routes to cheap model for active provider
    system_prefix="You are ...",  # cached for Anthropic; system/system_instruction for others
    messages=[...],               # always Anthropic format — provider path translates internally
    tools=[...],                  # Anthropic tool schema format — provider path translates
    cost_tracker=tracker,
    max_tokens=settings.llm_default_max_tokens,
)

response.first_text()       # → str
response.tool_use_blocks()  # → list of tool_use block objects
response.cache_hit          # → bool (False for Gemini and Bedrock)
response.input_tokens       # → int
response.model              # → actual model ID used
```

## Provider Routing
`client.py` runs at import time — `call_llm` is bound once, no runtime branching.
Only the active provider module is imported; its SDK is loaded lazily inside `_get_client()`:
```python
if settings.llm_provider == "google":
    from llm.gemini import call_gemini as call_llm, GeminiResponse as LLMResponse
elif settings.llm_provider == "anthropic":
    from llm.claude import call_claude as call_llm, ClaudeResponse as LLMResponse
elif settings.llm_provider == "bedrock":
    from llm.bedrock import call_bedrock as call_llm, BedrockResponse as LLMResponse
```

## Message Format Contract
Callers always work in **Anthropic message format**. Each provider file translates internally:

| Anthropic | Gemini | Bedrock |
|-----------|--------|---------|
| `role: "assistant"` | `role: "model"` | `role: "assistant"` |
| `{"type": "tool_use", "id": ..., "name": ..., "input": {...}}` | `{"function_call": {"name": ..., "args": {...}}}` | `{"toolUse": {"toolUseId": ..., "name": ..., "input": {...}}}` |
| `{"type": "tool_result", "tool_use_id": ..., "content": "..."}` | `{"function_response": {"name": ..., "response": {...}}}` | `{"toolResult": {"toolUseId": ..., "content": [{"text": "..."}]}}` |
| `"input_schema": {...}` in tool def | `"parameters": {...}` | `"inputSchema": {"json": {...}}` in toolSpec |

## Bedrock-Specific Notes
- **SDK**: `boto3` — synchronous only. Calls run in `asyncio.to_thread()` so the event loop is never blocked.
- **Auth**: Reads `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` from config if set; otherwise falls back to boto3's default credential chain (IAM role, `~/.aws/credentials`, env vars).
- **Models**: Claude 3.5 Haiku (`...haiku-20241022-v1:0`) for fast tasks; Claude 3.5 Sonnet v2 (`...sonnet-20241022-v2:0`) for quality. Cross-region inference profiles (`us.*`) also supported via env override.
- **Caching**: Bedrock prompt caching not wired — `cache_read_tokens` / `cache_write_tokens` always 0.

## Response Block Interface
All response types expose the same interface so nodes need no provider-awareness:
- `.type` — `"text"` or `"tool_use"`
- `.text` — present on text blocks
- `.name`, `.id`, `.input` — present on tool_use blocks
- `.model_dump()` — serialises to dict (for appending to message history)

Bedrock and Gemini blocks are `_TextBlock` / `_ToolUseBlock` dataclasses that mimic the
Anthropic SDK object interface.

## Adding a New Provider
1. Create `llm/<provider>.py` with:
   - A `<Provider>Response` dataclass matching the response block interface above
   - A `call_<provider>()` async function with the same signature as `call_claude`
   - Lazy SDK import inside `_get_client()` — never import at module level
   - Internal message translation (Anthropic format → provider format)
2. Add model config keys to `config.py` using `_<provider>` suffix convention:
   - `model_tool_selection_<provider>`, `model_report_generation_<provider>`, etc.
3. Add `"<provider>": "_<provider>"` to `_PROVIDER_SUFFIX` in `optimizations/model_router.py`
4. Add pricing to `optimizations/cost_tracker.py` PRICING dict
5. Add `elif settings.llm_provider == "<provider>"` to `llm/client.py`
6. Add provider SDK as optional extra in `pyproject.toml`
7. Add env vars to `.env` and `.env.example`

## Maintainability Rules
- Callers never import from `llm.claude`, `llm.gemini`, or `llm.bedrock` directly — always `from llm import call_llm`
- Message translation lives entirely inside the provider file — nodes are unaware of format differences
- All clients initialize lazily (`_get_client()`) — startup never fails if a key or SDK is absent
- No model names hardcoded — always from `model_router.get_model(task)`
- Prompt caching is Anthropic-specific — other providers set `cache_read_tokens=0`
- Provider SDKs are optional extras in `pyproject.toml` — install only what you use

## Dependencies
- Depends on: config.py, optimizations/model_router.py, optimizations/prompt_cache.py, optimizations/cost_tracker.py
- Consumed by: graph/nodes/research.py, graph/nodes/report.py, optimizations/eval_judge.py
