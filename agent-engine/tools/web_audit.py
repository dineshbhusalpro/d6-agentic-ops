"""
tools/web_audit.py — get_website_audit Claude tool function.
Loads web audit data from data/tools/web_audit_data.json.
NO mock data in this file — all responses in the JSON data file.
Status: SCAFFOLD — implemented in Step 6.
"""
import json
from pathlib import Path

DATA_FILE = Path(__file__).parent.parent / "data" / "tools" / "web_audit_data.json"


def _load_data(client_name: str) -> dict:
    """Load web audit data for the given client, falling back to _default."""
    with open(DATA_FILE) as f:
        all_data = json.load(f)
    return all_data.get(client_name.lower(), all_data["_default"])


async def get_website_audit(client_name: str) -> dict:
    """
    Claude tool: Get website audit — speed, mobile, SEO, conversion rate, issues.

    Args:
        client_name: The client company name to audit

    Returns:
        Web audit dict with site_speed_score, mobile_score, seo_score,
        conversion_rate, top_landing_pages, issues_found
    """
    return _load_data(client_name)
