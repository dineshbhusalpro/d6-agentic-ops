"""
tools/competitors.py — get_competitors Claude tool function.
Loads competitor data from data/tools/competitors_data.json.
NO mock data in this file — all responses in the JSON data file.
Status: SCAFFOLD — implemented in Step 6.
"""
import json
from pathlib import Path

DATA_FILE = Path(__file__).parent.parent / "data" / "tools" / "competitors_data.json"


def _load_data(client_name: str) -> dict:
    """Load competitor data for the given client, falling back to _default."""
    with open(DATA_FILE) as f:
        all_data = json.load(f)
    return all_data.get(client_name.lower(), all_data["_default"])


async def get_competitors(client_name: str) -> dict:
    """
    Claude tool: Get competitive landscape for a client.
    Returns top 3 competitors with strengths, weaknesses, and ad spend estimates.

    Args:
        client_name: The client company name to analyze

    Returns:
        Competitor analysis dict with list of competitor profiles
    """
    return _load_data(client_name)
