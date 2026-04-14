"""
optimizations/dead_letter.py — Dead Letter Queue for failed workflow runs.
Captures permanent failures with error classification for later retry/review.
Error classification is deterministic — no LLM used here.
"""
import json
import logging
from typing import Any, Literal

from config import settings

logger = logging.getLogger(__name__)

ErrorType = Literal["auth_expired", "rate_limited", "llm_error", "timeout", "unknown"]


def classify_error(error: Exception) -> ErrorType:
    """
    Classify an exception into a DLQ error type.
    Uses exception type and message patterns — deterministic, no LLM.

    Args:
        error: The exception to classify

    Returns:
        One of: 'auth_expired', 'rate_limited', 'llm_error', 'timeout', 'unknown'
    """
    type_name = type(error).__name__
    message = str(error).lower()

    # Check for Anthropic SDK exception types by class name (avoids a hard import)
    if "authenticationerror" in type_name.lower():
        return "auth_expired"
    if "ratelimiterror" in type_name.lower():
        return "rate_limited"

    # asyncio / concurrent timeout types
    if type_name in ("TimeoutError", "AsyncTimeoutError") or isinstance(
        error, (TimeoutError,)
    ):
        return "timeout"

    # Try checking for anthropic module exceptions via MRO names
    mro_names = {cls.__name__ for cls in type(error).__mro__}
    if "AuthenticationError" in mro_names:
        return "auth_expired"
    if "RateLimitError" in mro_names:
        return "rate_limited"
    if any(
        name in mro_names
        for name in ("BadRequestError", "UnprocessableEntityError", "APIStatusError", "APIError")
    ):
        return "llm_error"

    # Fall back to message pattern matching
    if any(kw in message for kw in ("auth", "invalid_api_key", "invalid api key", "unauthorized")):
        return "auth_expired"
    if any(kw in message for kw in ("rate limit", "rate_limit", "429", "too many requests")):
        return "rate_limited"
    if any(kw in message for kw in ("timeout", "timed out", "deadline")):
        return "timeout"
    if any(kw in message for kw in ("invalid request", "content policy", "bad request")):
        return "llm_error"

    return "unknown"


async def send_to_dlq(
    run_id: str,
    client_name: str,
    error: Exception,
    context: dict[str, Any],
    retry_count: int = 0,
) -> str:
    """
    Insert a failed run into the failed_runs table (dead letter queue).

    Args:
        run_id: UUID of the failed workflow run
        client_name: Client name for the failed run
        error: The exception that caused the failure
        context: State snapshot at the time of failure
        retry_count: How many times this run has been retried

    Returns:
        UUID of the created failed_runs record
    """
    from db.client import get_pool  # local import to avoid circular dependency

    error_type = classify_error(error)
    error_message = str(error)

    if settings.dlq_alert_enabled:
        logger.error(
            "DLQ: run_id=%s client=%s error_type=%s retry=%d error=%s",
            run_id,
            client_name,
            error_type,
            retry_count,
            error_message,
        )

    pool = await get_pool()
    record_id: str = await pool.fetchval(
        """
        INSERT INTO failed_runs
            (run_id, client_name, error_message, error_type, context, retry_count)
        VALUES ($1::uuid, $2, $3, $4, $5::jsonb, $6)
        RETURNING id::text
        """,
        run_id,
        client_name,
        error_message,
        error_type,
        json.dumps(context),
        retry_count,
    )
    return record_id
