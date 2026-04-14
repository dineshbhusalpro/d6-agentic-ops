"""
tools/client_info.py — get_client_info Claude tool function.
Loads client overview data from data/tools/client_info_data.json.
NO mock data in this file — all responses in the JSON data file.
Status: SCAFFOLD — implemented in Step 6.
"""
import json
from pathlib import Path

DATA_FILE = Path(__file__).parent.parent / "data" / "tools" / "client_info_data.json"


def _load_data(client_name: str) -> dict:
    """Load client info data for the given client, falling back to _default."""
    with open(DATA_FILE) as f:
        all_data = json.load(f)
    return all_data.get(client_name.lower(), all_data["_default"])


async def get_client_info(client_name: str) -> dict:
    """
    Claude tool: Get client overview, channels, spend, and audience data.

    Args:
        client_name: The client company name to look up

    Returns:
        Client info dict with industry, channels, spend, audience fields
    """
    # Implemented in Step 6
    return _load_data(client_name)
