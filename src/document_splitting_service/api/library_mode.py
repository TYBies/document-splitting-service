"""
Library mode integration - DISABLED FOR NOW.

This module would integrate with smart-automation's SplittingAgent.
Currently disabled due to:
1. Hard-coded paths that don't work in production
2. External dependency not available in most deployments
3. Microservice architecture provides sufficient functionality

TODO (v1.0): Re-enable if smart-automation is made a proper dependency.
For now, use the microservice endpoints instead (/api/v1/split).
"""

import logging

logger = logging.getLogger(__name__)

_LIBRARY_MODE_AVAILABLE = False
_IMPORT_ERROR: Exception | None = None


def is_library_mode_available() -> bool:
    """Check if library mode is available."""
    return _LIBRARY_MODE_AVAILABLE


def get_library_mode_error() -> str | None:
    """Get error message if library mode is not available."""
    if _IMPORT_ERROR:
        return str(_IMPORT_ERROR)
    return "Library mode integration is disabled in this build"
