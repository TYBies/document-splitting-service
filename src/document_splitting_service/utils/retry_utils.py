"""
Shared retry utility with exponential backoff and transient error detection.

Provides consistent retry behavior across all API clients with intelligent error
classification to avoid wasting retries on permanent failures.
"""

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


async def retry_with_exponential_backoff(
    func: Callable[[], Awaitable[T]],
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    retry_logger: logging.Logger | None = None,
) -> T:
    """
    Retry async function with exponential backoff and intelligent error classification.

    Handles transient errors (429 rate limit, 5xx server errors, timeouts, connection errors)
    by retrying with exponential backoff. Permanent errors (4xx client errors except 429)
    fail immediately without wasting retries.

    Uses exponential backoff with optional jitter to avoid thundering herd problem:
    - Attempt 1: base_delay * (exponential_base ^ 0) = 1.0s
    - Attempt 2: base_delay * (exponential_base ^ 1) = 2.0s
    - Attempt 3: base_delay * (exponential_base ^ 2) = 4.0s
    - etc., capped at max_delay

    Transient errors (will retry):
    - HTTP 429 (rate limit)
    - HTTP 5xx (server errors)
    - Timeouts (read/connect)
    - Connection errors (RemoteProtocolError, ConnectionError, etc.)
    - Backend unreachable errors
    - Capacity exceeded errors
    - Server disconnected errors

    Permanent errors (fail immediately):
    - HTTP 4xx (client errors, except 429)
    - Validation errors
    - Authentication errors
    - Other non-transient failures

    Args:
        func: Async function to retry (should be a lambda or partial with no args)
        max_retries: Maximum number of retry attempts (default: 3)
        base_delay: Initial delay in seconds before first retry (default: 1.0)
        max_delay: Maximum delay in seconds between retries (default: 60.0)
        exponential_base: Base for exponential backoff calculation (default: 2.0)
        jitter: Add random jitter (0-25%) to delays to prevent thundering herd (default: True)
        retry_logger: Custom logger for retry messages (default: module logger)

    Returns:
        Result from successful function call

    Raises:
        Exception: Re-raises the exception from the final failed attempt

    Example:
        >>> async def api_call():
        ...     return await client.get("/endpoint")
        >>> result = await retry_with_exponential_backoff(
        ...     api_call,
        ...     max_retries=3,
        ...     base_delay=1.0,
        ...     jitter=True
        ... )
    """
    log = retry_logger or logger
    last_exc: Exception | None = None

    for attempt in range(max_retries):
        try:
            return await func()
        except Exception as exc:
            last_exc = exc

            # Classify error as transient or permanent
            is_transient = _is_transient_error(exc)
            error_msg = str(exc)
            error_type = type(exc).__name__

            # Log error classification
            if is_transient:
                log.warning(
                    f"Transient error detected ({error_type}): {error_msg or 'No error message'}"
                )
            else:
                log.error(
                    f"Non-transient error detected ({error_type}), not retrying: "
                    f"{error_msg or repr(exc)}"
                )

            # Don't retry on final attempt
            if attempt == max_retries - 1:
                if is_transient:
                    log.error(f"Max retries ({max_retries}) reached for transient error")
                break

            # Don't retry permanent errors
            if not is_transient:
                break

            # Calculate exponential backoff delay
            delay = min(base_delay * (exponential_base**attempt), max_delay)

            # Add jitter to prevent thundering herd (0-25% random variance)
            if jitter:
                jitter_amount = delay * 0.25 * random.random()  # nosec B311
                delay = delay + jitter_amount

            log.warning(
                f"Retry attempt {attempt + 1}/{max_retries} after {delay:.1f}s delay "
                f"(reason: transient API error)"
            )
            await asyncio.sleep(delay)

    # Re-raise the last exception after all retries exhausted
    assert last_exc is not None, "last_exc should not be None"  # nosec B101 for type-checkers
    raise last_exc


def _is_transient_error(exc: Exception) -> bool:
    """
    Classify exception as transient (retriable) or permanent (not retriable).

    Transient errors are temporary issues that may resolve on retry:
    - Rate limits (429)
    - Server errors (5xx)
    - Timeouts (ReadTimeout, TimeoutError)
    - Connection errors (ConnectionError, ConnectError, ReadError)
    - Protocol errors (RemoteProtocolError - server disconnected)
    - Backend unreachable
    - Capacity exceeded

    Permanent errors are client-side issues that won't resolve on retry:
    - Bad request (400)
    - Unauthorized (401)
    - Forbidden (403)
    - Not found (404)
    - Validation errors
    - etc.

    Args:
        exc: Exception to classify

    Returns:
        True if error is transient (should retry), False if permanent (fail immediately)
    """
    error_msg = str(exc).lower()
    error_type = type(exc).__name__

    # Check for transient error indicators
    transient_indicators = [
        # HTTP status codes
        "status 5",  # 5xx server errors
        "429",  # Rate limit
        # Error messages
        "unreachable_backend",
        "capacity exceeded",
        "timeout",
        "timed out",
        # Connection errors
        "connecterror",
        "readerror",
        "connectionerror",
        "networkerror",
        "server disconnected",  # RemoteProtocolError
        "remote protocol",  # RemoteProtocolError variations
    ]

    # Check error type names (case-sensitive)
    transient_types = [
        "Timeout",
        "TimeoutError",
        "ConnectError",
        "ReadError",
        "ConnectionError",
        "NetworkError",
        "RemoteProtocolError",  # Server disconnected during request
    ]

    # Check if any transient indicator is present
    for indicator in transient_indicators:
        if indicator in error_msg:
            return True

    # Check if error type matches transient types
    for transient_type in transient_types:
        if transient_type in error_type:
            return True

    # Default to non-transient (don't retry unknown errors)
    return False
