"""
tools/market_data.py — get_market_data Claude tool function.
Loads market/industry data from data/tools/market_data.json.
NO mock data in this file — all responses in the JSON data file.
Status: SCAFFOLD — implemented in Step 6.
"""
import json
from pathlib import Path

DATA_FILE = Path(__file__).parent.parent / "data" / "tools" / "market_data.json"


def _load_data(client_name: str) -> dict:
    """Load market data for the given client's industry, falling back to _default."""
    with open(DATA_FILE) as f:
        all_data = json.load(f)
    return all_data.get(client_name.lower(), all_data["_default"])


async def get_market_data(client_name: str) -> dict:
    """
    Claude tool: Get industry trends, growth rates, and market intelligence.

    Args:
        client_name: The client company name (used to determine industry context)

    Returns:
        Market data dict with trends, growth_rate, emerging_channels, seasonality
    """
    return _load_data(client_name)
