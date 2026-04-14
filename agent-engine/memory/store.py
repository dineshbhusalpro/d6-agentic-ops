"""
memory/store.py — Store content and vector embeddings in pgvector.
"""
import json
from typing import Any

from db.client import get_pool
from memory.embeddings import embed_text


async def store_memory(
    client_name: str,
    content: str,
    content_type: str,
    metadata: dict[str, Any] | None = None,
) -> str:
    """
    Embed content and store in the memories table.

    Args:
        client_name: Client this memory belongs to
        content: Text content to embed and store
        content_type: One of 'research', 'report', 'feedback', 'call_note'
        metadata: Optional additional metadata (stored as JSONB)

    Returns:
        UUID string of the created memory record
    """
    embedding = await embed_text(content)
    # pgvector expects the vector as a string like '[0.1, 0.2, ...]'
    embedding_str = "[" + ",".join(str(v) for v in embedding) + "]"
    metadata_json = json.dumps(metadata or {})

    pool = await get_pool()
    row = await pool.fetchrow(
        """
        INSERT INTO memories (client_name, content, content_type, embedding, metadata)
        VALUES ($1, $2, $3, $4::vector, $5::jsonb)
        RETURNING id
        """,
        client_name,
        content,
        content_type,
        embedding_str,
        metadata_json,
    )
    return str(row["id"])
