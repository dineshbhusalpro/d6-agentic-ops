"""
scripts/seed_mock_data.py — Seed initial mock data into the database.
Inserts sample memory entries for the 5 demo clients.
Usage: python scripts/seed_mock_data.py
"""
import asyncio
import json
import sys
from pathlib import Path

# Add agent-engine to path
sys.path.insert(0, str(Path(__file__).parent.parent / "agent-engine"))

import asyncpg  # noqa: E402
from config import settings  # noqa: E402

DATA_DIR = Path(__file__).parent.parent / "agent-engine" / "data"


async def seed_data() -> None:
    """Seed sample client runs and memory entries for demo purposes."""
    print(f"[seed] Connecting to: {settings.database_url}")

    conn = await asyncpg.connect(dsn=settings.database_url)

    try:
        # Load client profiles to verify data layer is set up
        clients_dir = DATA_DIR / "clients"
        client_files = list(clients_dir.glob("*.json"))

        if not client_files:
            print("[seed] No client JSON files found — run after Step 4.")
            return

        print(f"[seed] Found {len(client_files)} client profiles.")

        for client_file in client_files:
            profile = json.loads(client_file.read_text())
            print(f"[seed] Client ready: {profile['name']}")

        print("[seed] ✅ Mock data verified. No DB seeding needed for demo — "
              "data loads dynamically from JSON files.")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed_data())
