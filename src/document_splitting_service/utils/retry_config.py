"""
Centralized retry configuration for consistent resilience across all API clients.

Provides standardized retry parameters to ensure uniform error handling
and backoff behavior regardless of which client is being used.
"""

# Standard retry configuration for all API clients
DEFAULT_MAX_RETRIES: int = 3
DEFAULT_RETRY_DELAY: float = 2.0  # Base delay in seconds for exponential backoff
DEFAULT_MAX_DELAY: float = 60.0  # Maximum delay cap in seconds
DEFAULT_EXPONENTIAL_BASE: float = 2.0  # Exponential backoff multiplier
DEFAULT_JITTER: bool = True  # Add jitter to prevent thundering herd


# Retry parameters with documentation
RETRY_CONFIG = {
    "max_retries": DEFAULT_MAX_RETRIES,  # Total retry attempts before failure
    "base_delay": DEFAULT_RETRY_DELAY,  # Initial delay: 2s, then 4s, then 8s
    "max_delay": DEFAULT_MAX_DELAY,  # Cap delays at 60 seconds
    "exponential_base": DEFAULT_EXPONENTIAL_BASE,  # 2^n growth
    "jitter": DEFAULT_JITTER,  # Random 0-25% variance to prevent synchronization
}
