"""
db/client.py — Database client initialization for d6-agent-ops.
Provides an async PostgreSQL connection pool via asyncpg.
All connection settings come from config.py — no hardcoded credentials.
Status: SCAFFOLD — implemented in Step 3.
"""
from typing import Optional
import asyncpg
from config import settings

# Module-level connection pool (initialized on first use)
_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    """
    Return the shared asyncpg connection pool.
    Creates the pool on first call (lazy initialization).
    """
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            dsn=settings.database_url,
            min_size=settings.db_pool_min_size,
            max_size=settings.db_pool_max_size,
            command_timeout=settings.db_command_timeout_seconds,
        )
    return _pool


async def close_pool() -> None:
    """
    Close the connection pool gracefully.
    Call this on application shutdown.
    """
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
