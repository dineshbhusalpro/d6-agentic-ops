"""
memory/retrieve.py — Semantic memory retrieval with time-decay re-ranking.
This is the ONLY place the time-decay formula is implemented.

Formula: final_score = cosine_similarity × exp(-0.693 × age_days / half_life_days)
"""
import json
import math
from datetime import datetime, timezone

from config import settings
from db.client import get_pool
from memory.embeddings import embed_text


def compute_decay_factor(age_days: float) -> float:
    """
    Compute the time-decay multiplier for a memory of the given age.

    Uses exponential decay with configurable half-life:
        decay = exp(-ln(2) × age_days / half_life_days)

    At age=0: decay=1.0 (full score)
    At age=half_life: decay=0.5 (half score)
    At age=2×half_life: decay=0.25 (quarter score)

    Args:
        age_days: Age of the memory in days

    Returns:
        Decay multiplier in range (0, 1]
    """
    half_life = settings.memory_time_decay_half_life_days
    return math.exp(-0.693 * age_days / half_life)


async def retrieve_memories(
    client_name: str,
    query: str,
    top_k: int | None = None,
) -> list[dict]:
    """
    Retrieve the most relevant memories for a query using time-decay scoring.

    Algorithm:
    1. Embed the query
    2. Fetch top pre_filter_k by raw cosine similarity (uses pgvector index)
    3. For each result, compute age_days from created_at
    4. Apply time decay: final_score = similarity × decay_factor
    5. Sort by final_score descending
    6. Return top top_k results

    Args:
        client_name: Filter memories to this client
        query: Query text to embed and search against
        top_k: Number of results to return (defaults to settings.memory_retrieval_top_k)

    Returns:
        List of memory dicts: [{
            id, content, content_type, similarity, decay_factor,
            final_score, age_days, metadata, created_at
        }]
    """
    k = top_k if top_k is not None else settings.memory_retrieval_top_k
    pre_filter_k = settings.memory_retrieval_pre_filter_k
    min_similarity = settings.memory_min_similarity_threshold

    query_embedding = await embed_text(query)
    embedding_str = "[" + ",".join(str(v) for v in query_embedding) + "]"

    pool = await get_pool()
    # cosine distance = embedding <=> query; similarity = 1 - distance
    rows = await pool.fetch(
        """
        SELECT
            id,
            content,
            content_type,
            metadata,
            created_at,
            1 - (embedding <=> $1::vector) AS similarity
        FROM memories
        WHERE client_name = $2
          AND 1 - (embedding <=> $1::vector) >= $3
        ORDER BY embedding <=> $1::vector
        LIMIT $4
        """,
        embedding_str,
        client_name,
        min_similarity,
        pre_filter_k,
    )

    now = datetime.now(timezone.utc)
    candidates = []
    for row in rows:
        similarity = float(row["similarity"])
        created_at = row["created_at"]
        # Ensure timezone-aware for arithmetic
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        age_days = (now - created_at).total_seconds() / 86400
        decay = compute_decay_factor(age_days)
        candidates.append(
            {
                "id": str(row["id"]),
                "content": row["content"],
                "content_type": row["content_type"],
                "metadata": (json.loads(row["metadata"]) if isinstance(row["metadata"], str) else dict(row["metadata"])) if row["metadata"] else {},
                "created_at": created_at.isoformat(),
                "similarity": round(similarity, 4),
                "decay_factor": round(decay, 4),
                "final_score": round(similarity * decay, 4),
                "age_days": round(age_days, 1),
            }
        )

    candidates.sort(key=lambda m: m["final_score"], reverse=True)
    return candidates[:k]
