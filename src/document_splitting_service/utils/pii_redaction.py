"""
OWASP LLM02 Mitigation: PII Redaction for Logging
Complies with GDPR Article 32 (Security of Processing).
"""

import logging
import re
from typing import Any


class PIIRedactor:
    """
    Redact personally identifiable information from logs.

    Complies with GDPR Article 32 (Security of Processing).
    """

    PII_PATTERNS: dict[str, str] = {
        # IBAN: German (DE), Austrian (AT), Swiss (CH) with optional spaces
        "IBAN": r"\b[A-Z]{2}\d{2}[\s]?\d{4}[\s]?\d{4}[\s]?\d{4}[\s]?\d{4}[\s]?\d{0,4}\b",
        "Email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "German Tax ID": r"\b\d{11}\b",
        # Phone: +49 30 12345678, +491701234567, 030-12345678, 089 98765432
        "Phone": r"\+?\d{1,3}[\s/-]?\d{2,4}[\s/-]?\d{4,10}",
        "Name Pattern": r"\b[A-ZÄÖÜ][a-zäöüß]+ [A-ZÄÖÜ][a-zäöüßé]+\b",  # German names with umlauts
        # Address: German postal code (5 digits) + city name with umlauts
        "Address": r"\b\d{5}\s+[A-ZÄÖÜ][a-zäöüß]+\b",
        "Date of Birth": r"\b\d{2}\.\d{2}\.\d{4}\b",
    }

    @classmethod
    def redact(cls, text: str, replacement: str = "[REDACTED]") -> str:
        """
        Redact PII from text before logging.

        Args:
            text: Text containing potential PII
            replacement: String to replace PII with

        Returns:
            Text with PII redacted

        Example:
            >>> text = "IBAN: DE89370400440532013000"
            >>> PIIRedactor.redact(text)
            "IBAN: [REDACTED]"
        """
        redacted = text
        for _name, pattern in cls.PII_PATTERNS.items():
            redacted = re.sub(pattern, replacement, redacted)
        return redacted

    @classmethod
    def safe_log(cls, logger: logging.Logger, level: str, message: str, **kwargs: Any) -> None:
        """
        Log with automatic PII redaction.

        Args:
            logger: Logger instance to use
            level: Log level (debug, info, warning, error, critical)
            message: Message to log
            **kwargs: Additional keyword arguments to log

        Example:
            >>> PIIRedactor.safe_log(logger, "info", f"Processing doc: {text}")
        """
        # Redact message
        safe_message = cls.redact(message)

        # Redact kwargs
        safe_kwargs = {
            key: cls.redact(str(value)) if isinstance(value, str) else value
            for key, value in kwargs.items()
        }

        # Log safely
        log_method = getattr(logger, level.lower())
        if safe_kwargs:
            log_method(safe_message, extra=safe_kwargs)
        else:
            log_method(safe_message)
