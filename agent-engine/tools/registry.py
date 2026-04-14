"""
tools/registry.py — Tool registry for LLM tool-use.
Exports: ALL_TOOLS (list of tool schemas in Anthropic format), dispatch_tool() function.
Schema format is Anthropic-compatible; llm/gemini.py translates to Gemini format at call time.
"""
from typing import Any

from tools.client_info import get_client_info
from tools.competitors import get_competitors
from tools.market_data import get_market_data
from tools.web_audit import get_website_audit

ALL_TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_client_info",
        "description": "Retrieve basic client profile, channels, spend, and audience data",
        "input_schema": {
            "type": "object",
            "properties": {
                "client_name": {
                    "type": "string",
                    "description": "The client company name to look up",
                }
            },
            "required": ["client_name"],
        },
    },
    {
        "name": "get_competitors",
        "description": "Get competitive landscape — top 3 competitors with strengths and weaknesses",
        "input_schema": {
            "type": "object",
            "properties": {
                "client_name": {
                    "type": "string",
                    "description": "The client company name to analyze",
                }
            },
            "required": ["client_name"],
        },
    },
    {
        "name": "get_market_data",
        "description": "Industry trends, growth rates, emerging channels, and seasonal patterns",
        "input_schema": {
            "type": "object",
            "properties": {
                "client_name": {
                    "type": "string",
                    "description": "The client company name (used to determine industry context)",
                }
            },
            "required": ["client_name"],
        },
    },
    {
        "name": "get_website_audit",
        "description": "Site speed, mobile score, SEO score, conversion rate, and top issues",
        "input_schema": {
            "type": "object",
            "properties": {
                "client_name": {
                    "type": "string",
                    "description": "The client company name to audit",
                }
            },
            "required": ["client_name"],
        },
    },
]

_DISPATCH_MAP = {
    "get_client_info": get_client_info,
    "get_competitors": get_competitors,
    "get_market_data": get_market_data,
    "get_website_audit": get_website_audit,
}


async def dispatch_tool(tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    """
    Dispatch a tool call to its Python function.
    Called by the research node when the LLM requests a tool.

    Args:
        tool_name: Name of the tool (must match Claude tool schema name)
        tool_input: Arguments Claude passed to the tool

    Returns:
        Tool result dict (will be serialized to JSON for Claude's tool_result block)

    Raises:
        ValueError: If tool_name is not registered
    """
    fn = _DISPATCH_MAP.get(tool_name)
    if fn is None:
        raise ValueError(f"Unknown tool: '{tool_name}'. Registered: {list(_DISPATCH_MAP)}")
    return await fn(**tool_input)
