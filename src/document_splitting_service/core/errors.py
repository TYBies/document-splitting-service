"""Custom exception hierarchy for document splitting service."""


class SplittingServiceException(Exception):
    """Base exception for all splitting service errors."""

    pass


class ConfigurationError(SplittingServiceException):
    """Configuration validation or initialization failed."""

    pass


class ProcessingError(SplittingServiceException):
    """Document processing operation failed."""

    pass


class FilesystemError(SplittingServiceException):
    """Filesystem operation (read, write, list) failed."""

    pass


class ProviderError(SplittingServiceException):
    """External LLM provider call failed."""

    pass


class ValidationError(SplittingServiceException):
    """Input validation failed."""

    pass


class RetryableError(ProcessingError):
    """Error that might succeed on retry."""

    pass


class StrategyError(ProcessingError):
    """Detection strategy execution failed."""

    pass
