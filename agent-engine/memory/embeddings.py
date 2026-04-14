"""
memory/embeddings.py — Text embedding generation via Voyage AI.
All model/dimension settings come from config.py.
"""
import voyageai  # type: ignore[import-untyped]
from config import settings

# Shared async client — one per process
_client = voyageai.AsyncClient(api_key=settings.voyage_api_key)


async def embed_text(text: str) -> list[float]:
    """
    Generate a text embedding vector using the configured Voyage AI model.

    Args:
        text: The text to embed

    Returns:
        Embedding vector as list of floats (length = settings.embedding_dimensions)
    """
    result = await _client.embed(
        [text],
        model=settings.embedding_model,
        input_type="document",
    )
    return result.embeddings[0]


async def embed_batch(texts: list[str]) -> list[list[float]]:
    """
    Generate embeddings for multiple texts in a single API call.

    Args:
        texts: List of texts to embed

    Returns:
        List of embedding vectors, same order as input
    """
    result = await _client.embed(
        texts,
        model=settings.embedding_model,
        input_type="document",
    )
    return result.embeddings
