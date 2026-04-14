# agent-engine/memory/ — Semantic Memory Tracker

## Purpose
pgvector-backed semantic memory with time-decay retrieval. Stores research results
and reports as vector embeddings. Retrieval re-ranks by cosine similarity × time decay
so recent memories score higher than equally-relevant older ones.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| embeddings.py | Generate text embeddings via Voyage AI | ✅ | Step 12 |
| store.py | Store content + embedding vector in pgvector | ✅ | Step 12 |
| retrieve.py | Semantic search with time-decay re-ranking | ✅ | Step 13 |

## Time-Decay Formula
```
final_score = cosine_similarity × exp(-λ × age_days / half_life_days)

where:
  λ = ln(2) = 0.693  (natural decay constant for half-life)
  age_days = (now - memory.created_at).days
  half_life_days = settings.memory_time_decay_half_life_days  (default: 30)
```

At 30 days (half-life): score multiplier = 0.5
At 60 days: score multiplier = 0.25
At 0 days (just stored): score multiplier = 1.0

## Retrieval Algorithm
```
1. Vector similarity search: find top pre_filter_k by cosine similarity
   (uses pgvector ivfflat index for speed)
2. For each result: compute age_days from created_at
3. Apply time decay: final_score = similarity × decay_factor
4. Sort by final_score descending
5. Return top top_k results
```

## pgvector Schema
```sql
CREATE TABLE memories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    client_name TEXT NOT NULL,
    content TEXT NOT NULL,
    content_type TEXT NOT NULL  -- 'research', 'report', 'feedback', 'call_note'
    embedding VECTOR(1024),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

## Embedding Model
- Model: `voyage-3` (set via settings.embedding_model)
- Dimensions: 1024 (set via settings.embedding_dimensions)
- Provider: Voyage AI (separate from Anthropic)
- Batch: embed in single call where possible

## Store Pattern
```python
async def store_memory(
    client_name: str,
    content: str,
    content_type: str,  # 'research' | 'report' | 'feedback' | 'call_note'
    metadata: dict = {}
) -> str:  # returns memory ID
```

## Retrieve Pattern
```python
async def retrieve_memories(
    client_name: str,
    query: str,
    top_k: int = settings.memory_retrieval_top_k
) -> list[dict]:  # [{content, content_type, similarity, decay_score, age_days}]
```

## Maintainability Rules
- Embedding model name/dimensions always from config.py
- Decay formula constants always from config.py (half_life_days)
- retrieve.py contains the ONLY implementation of time-decay logic
- pgvector operations use parameterized queries (no SQL injection)

## Dependencies
- Depends on: db/client.py, config.py
- Called by: graph/nodes/research.py (store), graph/nodes/report.py (retrieve)
