# agent-engine/tools/ — Mock Tools Tracker

## Purpose
4 mock tool functions that the LLM can call during the research node.
Each tool loads its response from data/tools/*.json — ZERO hardcoded responses.
Tool registry exports tool schemas in Anthropic format; llm/gemini.py translates
them to Gemini function_declarations format at call time.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| registry.py | Tool registry — exports all Claude tool schemas | ✅ | Step 6 |
| client_info.py | get_client_info tool function | ✅ | Step 6 |
| competitors.py | get_competitors tool function | ✅ | Step 6 |
| market_data.py | get_market_data tool function | ✅ | Step 6 |
| web_audit.py | get_website_audit tool function | ✅ | Step 6 |

## Claude Tool Schema Format
Each tool exported from registry.py follows this structure:
```python
{
    "name": "get_client_info",
    "description": "Retrieve basic client profile, channels, spend, and audience data",
    "input_schema": {
        "type": "object",
        "properties": {
            "client_name": {
                "type": "string",
                "description": "The client company name to look up"
            }
        },
        "required": ["client_name"]
    }
}
```

## Tool Functions
All tool functions are async and follow this pattern:
```python
async def get_client_info(client_name: str) -> dict:
    """Claude tool: Get client overview, channels, spend, audience."""
    return _load_data(client_name)
```

## Tool Loading Pattern
```python
DATA_FILE = Path(__file__).parent.parent / "data" / "tools" / "{tool}_data.json"

def _load_data(client_name: str) -> dict:
    with open(DATA_FILE) as f:
        all_data = json.load(f)
    return all_data.get(client_name.lower(), all_data["_default"])
```

## Dispatcher
registry.py also exports a `dispatch_tool(tool_name: str, tool_input: dict) → dict`
function that maps tool names to their Python functions. Used by the research node
when the LLM requests a tool (provider-agnostic — works with both Claude and Gemini).

## Maintainability Rules
- Tool functions contain ONLY: load data, return data
- NO mock logic in .py files — all responses in data/tools/*.json
- Every tool function is async
- Every tool must handle unknown client via _default key

## Dependencies
- Depends on: data/tools/*.json
- Called by: graph/nodes/research.py
