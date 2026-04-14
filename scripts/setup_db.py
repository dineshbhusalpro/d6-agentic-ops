"""
scripts/setup_db.py — Run database migrations against the configured database.
Reads connection settings from .env / environment variables.
Usage: python scripts/setup_db.py
"""
import asyncio
import sys
from pathlib import Path

# Add agent-engine to path so we can import config
sys.path.insert(0, str(Path(__file__).parent.parent / "agent-engine"))

import asyncpg  # noqa: E402
from config import settings  # noqa: E402

MIGRATIONS_DIR = Path(__file__).parent.parent / "agent-engine" / "db" / "migrations"


async def run_migrations() -> None:
    """Execute all SQL migration files in order."""
    print(f"[setup_db] Connecting to: {settings.database_url}")

    conn = await asyncpg.connect(dsn=settings.database_url)

    try:
        migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))

        if not migration_files:
            print("[setup_db] No migration files found.")
            return

        for migration_file in migration_files:
            print(f"[setup_db] Running: {migration_file.name}")
            sql = migration_file.read_text()
            await conn.execute(sql)
            print(f"[setup_db] ✅ {migration_file.name}")

        print("[setup_db] All migrations complete.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(run_migrations())
