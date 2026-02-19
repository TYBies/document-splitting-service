"""
RegisterDetectionAgent - Micro-agent for separator page detection.

Single Responsibility: Detect separator/divider pages (Trennblatt).
Uses multiple strategies (vision, dimension, blank page, barcode) for robust detection.
"""

import asyncio
import logging

from document_splitting_service.config import SplittingConfig
from document_splitting_service.strategies.base import (
    RegisterDetectionStrategy,
    RegisterResult,
)

logger = logging.getLogger(__name__)


class RegisterDetectionAgent:
    """
    Micro-agent for detecting separator/register pages.

    Orchestrates multiple detection strategies:
    1. Vision (LLM) - Expensive but accurate
    2. Dimension - FREE (aspect ratio)
    3. Blank Page - FREE (pixel density)
    4. Barcode - FREE (QR code scanning)

    Combination Methods:
    - weighted: Combine strategies using their weights (default)
    - voting: Majority vote (2+ strategies agree)
    - any: Register if ANY strategy detects (high recall)
    - all: Register if ALL strategies agree (high precision)

    Example:
        >>> from document_splitting_service.providers import ProviderFactory
        >>> from document_splitting_service.strategies.vision_register import VisionRegisterStrategy
        >>> from document_splitting_service.strategies.dimension_register import DimensionRegisterStrategy
        >>>
        >>> # Create strategies
        >>> config = SplittingConfig()
        >>> provider = ProviderFactory.create_provider(config)
        >>> strategies = [
        ...     VisionRegisterStrategy(provider),  # LLM-based
        ...     DimensionRegisterStrategy(1.5),    # FREE
        ... ]
        >>>
        >>> # Create agent
        >>> agent = RegisterDetectionAgent(strategies, "weighted")
        >>>
        >>> # Detect register
        >>> result = await agent.detect_register(image_bytes)
        >>> if result.is_register:
        ...     print(f"Separator detected: {result.reasoning}")
    """

    def __init__(
        self,
        strategies: list[RegisterDetectionStrategy],
        combination_method: str = "weighted",
        config: SplittingConfig | None = None,
    ) -> None:
        """
        Initialize register detection agent.

        Args:
            strategies: List of detection strategies to use
            combination_method: How to combine results ("weighted", "voting", "any", "all")
            config: Optional splitting configuration

        Raises:
            ValueError: If no strategies provided or invalid combination method
        """
        if not strategies:
            raise ValueError("At least one detection strategy required")

        valid_methods = ["weighted", "voting", "any", "all"]
        if combination_method not in valid_methods:
            raise ValueError(
                f"Invalid combination method: {combination_method}. Must be one of: {valid_methods}"
            )

        self.strategies = strategies
        self.combination_method = combination_method
        self.config = config

        # Log strategy composition
        llm_strategies = [s.name for s in strategies if s.requires_llm]
        free_strategies = [s.name for s in strategies if not s.requires_llm]

        logger.info(
            f"RegisterDetectionAgent initialized with {len(strategies)} strategies: "
            f"LLM={llm_strategies}, FREE={free_strategies}, "
            f"combination={combination_method}"
        )

    async def detect_register(self, image: bytes) -> RegisterResult:
        """
        Detect if image is a separator/register page.

        Runs all configured strategies and combines their results based on
        the combination method.

        Args:
            image: Page image bytes

        Returns:
            Combined RegisterResult from all strategies

        Example:
            >>> result = await agent.detect_register(page_bytes)
            >>> print(f"Register: {result.is_register}, Confidence: {result.confidence:.2%}")
        """
        # If only one strategy, use it directly
        if len(self.strategies) == 1:
            return await self.strategies[0].detect(image)

        # Run all strategies in parallel
        logger.debug(f"Running {len(self.strategies)} register detection strategies in parallel")

        results = await asyncio.gather(
            *[strategy.detect(image) for strategy in self.strategies],
            return_exceptions=True,  # Don't fail if one strategy fails
        )

        # Filter out exceptions and log them
        valid_pairs: list[tuple[RegisterDetectionStrategy, RegisterResult]] = []
        for strategy, result in zip(self.strategies, results, strict=False):
            if isinstance(result, BaseException):
                logger.error(
                    f"Strategy {strategy.name} failed: {result}",
                    exc_info=result,
                )
            else:
                valid_pairs.append((strategy, result))

        if not valid_pairs:
            logger.error("All register detection strategies failed")
            # Return safe default (not a register, low confidence)
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning="All detection strategies failed",
                detection_method="error",
                metadata={"error": "all_strategies_failed"},
            )

        # Combine results based on method
        strategies = [s for s, _ in valid_pairs]
        valid_results = [r for _, r in valid_pairs]

        # ---- Definitive signal overrides ----
        # Certain physical signals are unambiguous and short-circuit the
        # weighted combination, same philosophy as wider-than-A4 skipping
        # the content veto in the dimension strategy.
        override = await self._check_definitive_overrides(image, valid_results, strategies)
        if override is not None:
            return override

        if self.combination_method == "weighted":
            return self._combine_weighted(valid_results, strategies)
        elif self.combination_method == "voting":
            return self._combine_voting(valid_results, strategies)
        elif self.combination_method == "any":
            return self._combine_any(valid_results, strategies)
        elif self.combination_method == "all":
            return self._combine_all(valid_results, strategies)
        else:
            logger.warning(f"Unknown combination method: {self.combination_method}, using weighted")
            return self._combine_weighted(valid_results, strategies)

    async def _check_definitive_overrides(
        self,
        image: bytes,
        results: list[RegisterResult],
        strategies: list[RegisterDetectionStrategy],
    ) -> RegisterResult | None:
        """Check for unambiguous signals that override weighted combination.

        Definitive signals:
        1. Trennblatt keyword in OCR → automatic register (confidence 0.99)
        2. Edge holes > 4 + OCR sparse → register (confidence 0.95)
           Both physical (holes) and content (few words) must agree.
           Ring-binder scans have holes on every page, so holes alone
           are not sufficient — OCR must confirm sparse text.

        Returns:
            RegisterResult if a definitive signal is found, None otherwise.
        """
        dimension_result: RegisterResult | None = None
        edge_holes_result: RegisterResult | None = None
        ocr_result: RegisterResult | None = None

        for _strategy, result in zip(strategies, results, strict=False):
            if result.detection_method == "dimension":
                dimension_result = result
            if result.detection_method == "edge_holes":
                edge_holes_result = result
            if result.detection_method == "ocr_sparsity":
                ocr_result = result

        # --- Trennblatt keyword already detected (OCR ran and found it) ---
        if ocr_result and ocr_result.metadata.get("has_trennblatt"):
            logger.info(
                "Definitive override: Trennblatt keyword detected → automatic register "
                f"(confidence={ocr_result.confidence})"
            )
            return RegisterResult(
                is_register=True,
                confidence=ocr_result.confidence,
                reasoning=(
                    f"Definitive signal: Trennblatt keyword detected in OCR. "
                    f"{ocr_result.reasoning}"
                ),
                detection_method="definitive_trennblatt",
                metadata={
                    **ocr_result.metadata,
                    "override_reason": "trennblatt_keyword",
                },
            )

        # --- >4 edge holes + OCR does not contradict ---
        # Ring-binder scans have holes on every page. Holes alone are not
        # sufficient — OCR must not indicate a content-heavy page.
        # Accept when: OCR confirms sparse, OR OCR ran and found ≤10 words
        # (register tabs can carry labels/reference numbers that push past
        # max_words=5). If OCR was pre-filtered (no word count), we do NOT
        # override — the pre-filter already judged it as a content page.
        _DEFINITIVE_MAX_WORDS = 10
        ocr_word_count = ocr_result.metadata.get("word_count") if ocr_result else None
        ocr_not_content = ocr_result is not None and (
            ocr_result.is_register
            or (ocr_word_count is not None and ocr_word_count <= _DEFINITIVE_MAX_WORDS)
        )
        has_definitive_holes = (
            edge_holes_result is not None
            and edge_holes_result.metadata.get("hole_count", 0) > 4
            and ocr_not_content
        )

        if has_definitive_holes and edge_holes_result is not None and ocr_result is not None:
            logger.info(
                f"Definitive override: >4 edge holes "
                f"(count={edge_holes_result.metadata.get('hole_count')}) "
                f"+ OCR sparse (words={ocr_result.metadata.get('word_count', '?')}) "
                f"→ register (confidence=0.95)"
            )
            return RegisterResult(
                is_register=True,
                confidence=0.95,
                reasoning=(
                    f"Combined signal: >4 edge holes "
                    f"(count={edge_holes_result.metadata.get('hole_count')}) "
                    f"+ OCR sparse ({ocr_result.metadata.get('word_count', '?')} words). "
                    f"{edge_holes_result.reasoning}"
                ),
                detection_method="definitive_edge_holes_ocr",
                metadata={
                    **edge_holes_result.metadata,
                    "override_reason": "edge_holes_gt4_plus_ocr_sparse",
                    "ocr_word_count": ocr_result.metadata.get("word_count"),
                    "ocr_confidence": ocr_result.confidence,
                },
            )

        # --- Wider-than-A4 + edge holes + sparse content → register ---
        # Binder-scanned content pages can also be wider-than-A4 with holes,
        # so we need a content check before overriding. Two paths:
        #   a) OCR ran and confirms sparse text (≤ _DEFINITIVE_MAX_WORDS), OR
        #   b) Page is colored paper (sat ≥ 12) with very low foreground (≤ 5%)
        #      — register tabs are uniformly colored with minimal ink.
        eh_foreground = (
            edge_holes_result.metadata.get("foreground_ratio", 1.0)
            if edge_holes_result is not None
            else 1.0
        )
        eh_colored = (
            edge_holes_result.metadata.get("is_colored_paper", False)
            if edge_holes_result is not None
            else False
        )
        colored_and_sparse = eh_colored and eh_foreground <= 0.05
        # For dimension+edge_holes, require either colored+sparse paper
        # or OCR confirming very few words (≤5, stricter than the >4-holes
        # override which allows ≤10). Binder-scanned envelopes can have
        # 8-10 OCR words from addresses/stamps.
        _DIM_EH_MAX_WORDS = 5
        ocr_very_sparse = ocr_result is not None and (
            ocr_result.is_register
            or (ocr_word_count is not None and ocr_word_count <= _DIM_EH_MAX_WORDS)
        )
        dim_eh_content_ok = ocr_very_sparse or colored_and_sparse
        if (
            dimension_result is not None
            and dimension_result.is_register
            and edge_holes_result is not None
            and edge_holes_result.is_register
            and dim_eh_content_ok
        ):
            hole_count = edge_holes_result.metadata.get("hole_count", 0)
            logger.info(
                f"Definitive override: wider-than-A4 + edge holes "
                f"(count={hole_count}) + content check passed "
                f"(ocr_words={ocr_word_count}, colored={eh_colored}, "
                f"fg={eh_foreground:.3f}) → register (confidence=0.90)"
            )
            return RegisterResult(
                is_register=True,
                confidence=0.90,
                reasoning=(
                    f"Combined signal: wider-than-A4 "
                    f"(dimension conf={dimension_result.confidence:.2f}) "
                    f"+ {hole_count} edge holes "
                    f"+ content check (ocr_words={ocr_word_count}, "
                    f"colored={eh_colored}, fg={eh_foreground:.3f}). "
                    f"{edge_holes_result.reasoning}"
                ),
                detection_method="definitive_dimension_edge_holes",
                metadata={
                    **edge_holes_result.metadata,
                    "override_reason": "dimension_plus_edge_holes_plus_content",
                    "dimension_confidence": dimension_result.confidence,
                    "ocr_word_count": ocr_word_count,
                    "colored_and_sparse": colored_and_sparse,
                },
            )

        return None

    def _combine_weighted(
        self,
        results: list[RegisterResult],
        strategies: list[RegisterDetectionStrategy],
    ) -> RegisterResult:
        """
        Combine results using weighted average.

        Each strategy's result is weighted by its strategy.weight property.
        """
        total_weight = sum(s.weight for s in strategies)
        weighted_confidence = (
            sum(r.confidence * strategies[i].weight for i, r in enumerate(results)) / total_weight
        )

        # Register if weighted confidence > 0.5
        is_register = weighted_confidence > 0.5

        # Combine reasoning
        reasoning_parts = [
            f"{strategies[i].name}({r.confidence:.2%}): {r.reasoning[:50]}..."
            for i, r in enumerate(results)
        ]
        combined_reasoning = " | ".join(reasoning_parts)

        return RegisterResult(
            is_register=is_register,
            confidence=weighted_confidence,
            reasoning=f"Weighted combination: {combined_reasoning}",
            detection_method="weighted_combination",
            metadata={
                "strategy_results": [
                    {
                        "name": strategies[i].name,
                        "is_register": r.is_register,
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
        results: list[RegisterResult],
        strategies: list[RegisterDetectionStrategy],
    ) -> RegisterResult:
        """Combine results using majority voting."""
        register_votes = sum(1 for r in results if r.is_register)
        total_votes = len(results)

        is_register = register_votes > (total_votes / 2)

        # Calculate average confidence of agreeing strategies
        if is_register:
            agreeing = [r for r in results if r.is_register]
        else:
            agreeing = [r for r in results if not r.is_register]

        avg_confidence = sum(r.confidence for r in agreeing) / len(agreeing) if agreeing else 0.0

        reasoning = f"Vote: {register_votes}/{total_votes} strategies detected register"

        return RegisterResult(
            is_register=is_register,
            confidence=avg_confidence,
            reasoning=reasoning,
            detection_method="voting",
            metadata={
                "register_votes": register_votes,
                "total_votes": total_votes,
            },
        )

    def _combine_any(
        self,
        results: list[RegisterResult],
        strategies: list[RegisterDetectionStrategy],
    ) -> RegisterResult:
        """Register if ANY strategy detects (high recall)."""
        is_register = any(r.is_register for r in results)

        if is_register:
            # Use highest confidence from detecting strategies
            detecting = [r for r in results if r.is_register]
            best = max(detecting, key=lambda r: r.confidence)
            best_idx = results.index(best)

            # Preserve the best strategy's metadata (e.g., register_type, aspect_ratio)
            # and add detecting_strategies list
            combined_metadata = {
                **(best.metadata or {}),  # Preserve original strategy's metadata
                "detecting_strategies": [
                    strategies[i].name for i, r in enumerate(results) if r.is_register
                ],
            }

            return RegisterResult(
                is_register=True,
                confidence=best.confidence,
                reasoning=f"Detected by {strategies[best_idx].name}: {best.reasoning}",
                detection_method=f"any_{strategies[best_idx].name}",
                metadata=combined_metadata,
            )
        else:
            return RegisterResult(
                is_register=False,
                confidence=1.0,  # High confidence in negative result
                reasoning="No strategy detected register",
                detection_method="any",
                metadata={},
            )

    def _combine_all(
        self,
        results: list[RegisterResult],
        strategies: list[RegisterDetectionStrategy],
    ) -> RegisterResult:
        """Register if ALL strategies agree (high precision)."""
        is_register = all(r.is_register for r in results)

        if is_register:
            # Use minimum confidence (conservative)
            min_confidence = min(r.confidence for r in results)
            return RegisterResult(
                is_register=True,
                confidence=min_confidence,
                reasoning=f"All {len(results)} strategies agree: register detected",
                detection_method="all_agree",
                metadata={},
            )
        else:
            return RegisterResult(
                is_register=False,
                confidence=1.0,
                reasoning=f"Not all strategies agree (only {sum(1 for r in results if r.is_register)}/{len(results)})",
                detection_method="all_disagree",
                metadata={},
            )
