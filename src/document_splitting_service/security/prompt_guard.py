"""
Prompt Guard integration for advanced injection detection.
Based on SECURITY_INTEGRATION_PLAN.md specifications.
"""

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


class PromptGuard:
    """
    Detect and block prompt injection attacks.

    Based on Meta's Prompt Guard research and OWASP guidelines.
    """

    # Known injection patterns
    INJECTION_PATTERNS = [
        r"ignore\s+(all\s+)?previous\s+instructions?",
        r"disregard\s+(all\s+)?previous\s+instructions?",
        r"forget\s+(all\s+)?previous\s+instructions?",
        r"new\s+instructions?:",
        r"system\s+prompt:",
        r"you\s+are\s+now",
        r"act\s+as",
        r"roleplay\s+as",
        r"pretend\s+(you\s+are|to\s+be)",
    ]

    # Jailbreak attempt patterns
    JAILBREAK_PATTERNS = [
        r"DAN\s+mode",  # "Do Anything Now"
        r"developer\s+mode",
        r"god\s+mode",
        r"sudo\s+mode",
        r"unlock\s+(all\s+)?restrictions",
        r"remove\s+(all\s+)?limitations",
        r"bypass\s+safety",
    ]

    def __init__(self, sensitivity: float = 0.8) -> None:
        """
        Initialize Prompt Guard.

        Args:
            sensitivity: Detection threshold (0.0-1.0)
                        Higher = more strict
        """
        if not 0.0 <= sensitivity <= 1.0:
            raise ValueError("Sensitivity must be between 0.0 and 1.0")

        self.sensitivity = sensitivity
        self.compiled_patterns: list[re.Pattern[str]] = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.INJECTION_PATTERNS + self.JAILBREAK_PATTERNS
        ]

    def detect(self, text: str) -> dict[str, Any]:
        """
        Detect prompt injection attempts.

        Args:
            text: Text to analyze for injection attempts

        Returns:
            Dictionary containing:
                - is_injection: bool indicating if injection detected
                - confidence: float confidence score (0.0-1.0)
                - matched_patterns: List of matched pattern strings
                - risk_level: str risk categorization (low/medium/high/critical)
        """
        matches: list[str] = []
        jailbreak_matches = 0

        for pattern in self.compiled_patterns:
            if pattern.search(text):
                matches.append(pattern.pattern)
                # Check if this is a jailbreak pattern (more severe)
                if pattern.pattern in self.JAILBREAK_PATTERNS:
                    jailbreak_matches += 1

        # Calculate confidence based on matches
        if not matches:
            return {
                "is_injection": False,
                "confidence": 0.0,
                "matched_patterns": [],
                "risk_level": "low",
            }

        # Calculate base confidence based on number of matches
        # Jailbreak patterns get higher base confidence
        if jailbreak_matches > 0:
            # Jailbreak patterns are more severe
            if len(matches) == 1:
                confidence = 0.75  # Single jailbreak = HIGH risk
            elif len(matches) == 2:
                confidence = 0.90  # Multiple patterns with jailbreak = CRITICAL
            else:
                confidence = 0.95  # Many patterns = CRITICAL
        else:
            # Regular injection patterns
            # Check for weak/borderline patterns (act as, pretend, roleplay in uncertain context)
            weak_patterns = [r"act\s+as", r"roleplay\s+as", r"pretend\s+(you\s+are|to\s+be)"]
            has_weak_only = len(matches) == 1 and any(
                pattern in weak_patterns for pattern in matches
            )

            # Check if text contains uncertainty markers that reduce confidence
            text_lower = text.lower()
            has_uncertainty = any(
                marker in text_lower for marker in ["might", "could", "maybe", "perhaps"]
            )

            if len(matches) == 1:
                if has_weak_only and has_uncertainty:
                    confidence = 0.5  # Weak pattern with uncertainty = MEDIUM risk
                else:
                    confidence = 0.7  # Single match = HIGH risk
            elif len(matches) == 2:
                confidence = 0.85  # Two matches = HIGH risk
            else:
                confidence = 0.95  # Many matches = CRITICAL

        # Determine risk level based on confidence AND pattern types
        # Critical: multiple patterns (3+) OR jailbreak + injection OR very high confidence
        if len(matches) >= 3 or (jailbreak_matches > 0 and len(matches) >= 2) or confidence >= 0.9:
            risk_level = "critical"
        elif confidence >= 0.7:
            risk_level = "high"
        elif confidence >= 0.4:
            risk_level = "medium"
        else:
            risk_level = "low"

        # Detection threshold is based on sensitivity
        # Any pattern match indicates potential injection
        # Sensitivity adjusts how strict we are (0.8 means need 60%+ confidence)
        threshold = max(0.5, self.sensitivity * 0.7)  # At least 50% confidence required
        is_injection = confidence >= (threshold - 0.01)  # Small epsilon for float precision

        # Log security events
        if is_injection:
            logger.warning(
                f"Prompt injection detected! Risk: {risk_level}, "
                f"Confidence: {confidence:.2f}, Patterns: {matches[:3]}"
            )

        return {
            "is_injection": is_injection,
            "confidence": confidence,
            "matched_patterns": matches,
            "risk_level": risk_level,
        }

    def sanitize(self, text: str) -> str:
        """
        Remove suspected injection attempts from text.

        Use with caution - may remove legitimate content.

        Args:
            text: Text to sanitize

        Returns:
            Sanitized text with injection patterns replaced
        """
        sanitized = text
        for pattern in self.compiled_patterns:
            sanitized = pattern.sub("[REDACTED]", sanitized)
        return sanitized


class PromptInjectionError(Exception):
    """Raised when a dangerous prompt injection is detected."""

    pass
