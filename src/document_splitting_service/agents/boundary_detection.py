"""
BoundaryDetectionAgent - Micro-agent for document boundary detection.

Single Responsibility: Detect where one document ends and another begins.
Uses Strategy Pattern for swappable detection methods.
"""

import asyncio
import logging
from typing import Any

from document_splitting_service.config import SplittingConfig
from document_splitting_service.strategies.base import (
    BoundaryDetectionStrategy,
    BoundaryResult,
)

logger = logging.getLogger(__name__)


class BoundaryDetectionAgent:
    """
    Micro-agent for detecting document boundaries.

    Orchestrates multiple detection strategies and combines their results.
    Follows Single Responsibility Principle - ONLY detects boundaries.

    Strategy Combination Methods:
    - weighted: Combine strategies using their weights
    - voting: Majority vote (2+ strategies agree)
    - cascade: Try strategies in order until high confidence

    Example:
        >>> from document_splitting_service.providers import ProviderFactory
        >>> from document_splitting_service.strategies.vision_boundary import VisionBoundaryStrategy
        >>>
        >>> # Create strategy with Day 1's provider
        >>> config = SplittingConfig()
        >>> provider = ProviderFactory.create_provider(config)
        >>> strategy = VisionBoundaryStrategy(provider)
        >>>
        >>> # Create agent
        >>> agent = BoundaryDetectionAgent([strategy], config)
        >>>
        >>> # Detect boundary
        >>> result = await agent.detect_boundary(img1_bytes, img2_bytes)
        >>> if result.is_boundary:
        ...     print(f"Boundary detected: {result.reasoning}")
    """

    def __init__(
        self,
        strategies: list[BoundaryDetectionStrategy],
        config: SplittingConfig,
        combination_method: str = "weighted",
    ) -> None:
        """
        Initialize boundary detection agent.

        Args:
            strategies: List of detection strategies to use
            config: Splitting configuration
            combination_method: How to combine results ("weighted", "voting", "cascade")

        Raises:
            ValueError: If no strategies provided
        """
        if not strategies:
            raise ValueError("At least one detection strategy required")

        self.strategies = strategies
        self.config = config
        self.combination_method = combination_method

        logger.info(
            f"BoundaryDetectionAgent initialized with {len(strategies)} strategies: "
            f"{[s.name for s in strategies]}"
        )

    async def detect_boundary(
        self,
        current_image: bytes,
        next_image: bytes | None,
        context: dict[str, Any] | None = None,
    ) -> BoundaryResult:
        """
        Detect if there's a boundary between two images.

        Runs all configured strategies and combines their results based on
        the combination method.

        Args:
            current_image: Current page image bytes
            next_image: Next page image bytes (None if last page)
            context: Optional context (previous page summary, batch info, etc.)

        Returns:
            Combined BoundaryResult from all strategies

        Example:
            >>> result = await agent.detect_boundary(page1, page2)
            >>> print(f"Boundary: {result.is_boundary}, Confidence: {result.confidence:.2%}")
        """
        # If only one strategy, use it directly
        if len(self.strategies) == 1:
            return await self.strategies[0].detect(current_image, next_image, context)

        # Run all strategies in parallel
        logger.debug(f"Running {len(self.strategies)} boundary detection strategies in parallel")

        results = await asyncio.gather(
            *[strategy.detect(current_image, next_image, context) for strategy in self.strategies],
            return_exceptions=True,  # Don't fail if one strategy fails
        )

        # Filter out exceptions and log them
        valid_pairs: list[tuple[BoundaryDetectionStrategy, BoundaryResult]] = []
        for strategy, result in zip(self.strategies, results, strict=False):
            if isinstance(result, BaseException):
                logger.error(
                    f"Strategy {strategy.name} failed: {result}",
                    exc_info=result,
                )
            else:
                valid_pairs.append((strategy, result))

        if not valid_pairs:
            logger.error("All boundary detection strategies failed")
            # Return safe default (no boundary, low confidence)
            return BoundaryResult(
                is_boundary=False,
                confidence=0.0,
                reasoning="All detection strategies failed",
                detection_method="error",
                metadata={"error": "all_strategies_failed"},
            )

        # Combine results based on method
        strategies = [s for s, _ in valid_pairs]
        valid_results = [r for _, r in valid_pairs]

        if self.combination_method == "weighted":
            return self._combine_weighted(valid_results, strategies)
        elif self.combination_method == "voting":
            return self._combine_voting(valid_results, strategies)
        elif self.combination_method == "cascade":
            return self._combine_cascade(valid_results, strategies)
        else:
            logger.warning(f"Unknown combination method: {self.combination_method}, using weighted")
            return self._combine_weighted(valid_results, strategies)

    def _combine_weighted(
        self,
        results: list[BoundaryResult],
        strategies: list[BoundaryDetectionStrategy],
    ) -> BoundaryResult:
        """
        Combine results using weighted average.

        Each strategy's result is weighted by its strategy.weight property.
        Final confidence is weighted average of all confidences.
        Boundary is detected if weighted average > 0.5.
        """
        total_weight = sum(s.weight for s in strategies)
        weighted_confidence = (
            sum(r.confidence * strategies[i].weight for i, r in enumerate(results)) / total_weight
        )

        # Boundary if weighted confidence > 0.5
        is_boundary = weighted_confidence > 0.5

        # Combine reasoning
        reasoning_parts = [
            f"{strategies[i].name}({r.confidence:.2%}): {r.reasoning}"
            for i, r in enumerate(results)
        ]
        combined_reasoning = " | ".join(reasoning_parts)

        return BoundaryResult(
            is_boundary=is_boundary,
            confidence=weighted_confidence,
            reasoning=f"Weighted combination: {combined_reasoning}",
            detection_method="weighted_combination",
            metadata={
                "strategy_results": [
                    {
                        "name": strategies[i].name,
                        "is_boundary": r.is_boundary,
                        "confidence": r.confidence,
                        "weight": strategies[i].weight,
                    }
                    for i, r in enumerate(results)
                ],
                "total_weight": total_weight,
            },
        )

    def _combine_voting(
        self,
        results: list[BoundaryResult],
        strategies: list[BoundaryDetectionStrategy],
    ) -> BoundaryResult:
        """
        Combine results using majority voting.

        Boundary is detected if majority of strategies agree.
        Confidence is average of agreeing strategies.
        """
        boundary_votes = sum(1 for r in results if r.is_boundary)
        total_votes = len(results)

        is_boundary = boundary_votes > (total_votes / 2)

        # Calculate average confidence of agreeing strategies
        if is_boundary:
            agreeing = [r for r in results if r.is_boundary]
        else:
            agreeing = [r for r in results if not r.is_boundary]

        avg_confidence = sum(r.confidence for r in agreeing) / len(agreeing) if agreeing else 0.0

        # Combine reasoning
        reasoning_parts = [
            f"{strategies[i].name}: {'YES' if r.is_boundary else 'NO'}({r.confidence:.2%})"
            for i, r in enumerate(results)
        ]
        combined_reasoning = f"Vote: {boundary_votes}/{total_votes} - " + " | ".join(
            reasoning_parts
        )

        return BoundaryResult(
            is_boundary=is_boundary,
            confidence=avg_confidence,
            reasoning=combined_reasoning,
            detection_method="voting",
            metadata={
                "boundary_votes": boundary_votes,
                "total_votes": total_votes,
                "strategy_results": [
                    {"name": strategies[i].name, "voted_boundary": r.is_boundary}
                    for i, r in enumerate(results)
                ],
            },
        )

    def _combine_cascade(
        self,
        results: list[BoundaryResult],
        strategies: list[BoundaryDetectionStrategy],
    ) -> BoundaryResult:
        """
        Combine results using cascade (first high-confidence result wins).

        Strategies are checked in order. First result with confidence >= threshold
        is returned. If none exceed threshold, return highest confidence result.
        """
        threshold = getattr(self.config, "cascade_confidence_threshold", 0.85)

        # Find first result with high confidence
        for i, result in enumerate(results):
            if result.confidence >= threshold:
                logger.debug(
                    f"Cascade: {strategies[i].name} exceeded threshold "
                    f"({result.confidence:.2%} >= {threshold:.2%})"
                )
                return BoundaryResult(
                    is_boundary=result.is_boundary,
                    confidence=result.confidence,
                    reasoning=f"Cascade winner ({strategies[i].name}): {result.reasoning}",
                    detection_method=f"cascade_{strategies[i].name}",
                    metadata={
                        "cascade_threshold": threshold,
                        "winning_strategy": strategies[i].name,
                    },
                )

        # No high-confidence result, return highest confidence
        best_result = max(results, key=lambda r: r.confidence)
        best_idx = results.index(best_result)

        logger.debug(
            f"Cascade: No result exceeded threshold, using highest confidence "
            f"({strategies[best_idx].name}: {best_result.confidence:.2%})"
        )

        return BoundaryResult(
            is_boundary=best_result.is_boundary,
            confidence=best_result.confidence,
            reasoning=f"Cascade fallback ({strategies[best_idx].name}): {best_result.reasoning}",
            detection_method=f"cascade_fallback_{strategies[best_idx].name}",
            metadata={
                "cascade_threshold": threshold,
                "fallback_strategy": strategies[best_idx].name,
                "max_confidence": best_result.confidence,
            },
        )
