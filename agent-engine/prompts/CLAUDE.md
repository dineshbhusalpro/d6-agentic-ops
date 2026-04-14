# agent-engine/prompts/ — Prompt System Tracker

## Purpose
ALL LLM prompt text lives here as .txt files. The PromptManager class loads, templates,
and caches these. NEVER write prompt text inside .py files. Prompts are versioned —
never edit existing versions, always create v2.txt, v3.txt, etc.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| manager.py | PromptManager class | ✅ | Step 5 |
| system/agent_identity.txt | Agent persona + principles | ✅ | Step 5 |
| system/tool_instructions.txt | How to use tools | ✅ | Step 5 |
| system/safety_guidelines.txt | Guardrails + constraints | ✅ | Step 5 |
| nodes/research/v1.txt | Research prompt with JSON output schema | ✅ | Step 5 |
| nodes/research/v1_meta.json | Version metadata | ✅ | Step 5 |
| nodes/research/CHANGELOG.md | Version history | ✅ | Step 5 |
| nodes/report/v1.txt | Report generation prompt | ✅ | Step 5 |
| nodes/report/v1_meta.json | Version metadata | ✅ | Step 5 |
| nodes/report/CHANGELOG.md | Version history | ✅ | Step 5 |
| nodes/eval/v1.txt | LLM-as-judge scoring prompt | ✅ | Step 5 |
| nodes/eval/v1_meta.json | Version metadata | ✅ | Step 5 |
| nodes/eval/CHANGELOG.md | Version history | ✅ | Step 5 |
| templates/memory_context.txt | Template for injecting retrieved memories | ✅ | Step 5 |
| templates/client_brief.txt | Template for client context block | ✅ | Step 5 |
| templates/cost_summary.txt | Template for cost tracking | ✅ | Step 5 |

## PromptManager API
```python
class PromptManager:
    def get_system(self, name: str) -> str
    def get_node_prompt(self, node_name: str, version: str = None) -> str
    def get_node_meta(self, node_name: str, version: str = None) -> dict  # resolves "settings.*" refs
    def render_template(self, name: str, variables: dict) -> str
    def get_cacheable_prefix(self) -> str  # agent_identity + tool_instructions + safety
    def reload(self) -> None  # clear cache (dev use)
```

## Dynamic Settings Resolution in Meta
Any `v{N}_meta.json` field whose value starts with `"settings."` is resolved at runtime
via `getattr(settings, ...)`. This means the `model` field reflects the **active provider's
current model** — no stale hardcoded model IDs in metadata files.

```json
// nodes/research/v1_meta.json
{ "model": "settings.model_tool_selection" }

// get_node_meta("research") when LLM_PROVIDER=google returns:
{ "model": "gemini-2.0-flash" }

// get_node_meta("research") when LLM_PROVIDER=anthropic returns:
{ "model": "claude-haiku-4-5-20251001" }
```

## Prompt Engineering Process
1. **Write** — create v1.txt with $variable placeholders
2. **Test** — run against test clients, check JSON output validity
3. **Eval** — run LLM-as-judge, check avg_eval_score in meta.json
4. **Iterate** — if score < 3.5, create v2.txt, update CHANGELOG.md
5. **Track** — update v{N}_meta.json with date, reason, avg_eval_score

## Versioning Rules
- NEVER edit v1.txt after it goes to production
- To iterate: copy v1.txt → v2.txt, modify, update meta + CHANGELOG
- meta.json tracks: version, created_at, author, description, model, avg_eval_score
- CHANGELOG.md is human-readable history of why each version was created

## Template Variables Use $syntax
```
# templates/memory_context.txt
Relevant context from past interactions:
$memories

Total: $memory_count memories retrieved
```

## Prompt File Rules (see maintainability rules)
- .txt files are LLM-facing — no Python syntax inside them
- Use $variable for templating (string.Template compatible)
- Include output format specification in every node prompt
- Every sentence must earn its place — no filler

## Dependencies
- Consumed by: graph/nodes/*.py, optimizations/eval_judge.py
- Loads from: prompts/system/*.txt, prompts/nodes/*/*.txt, prompts/templates/*.txt
