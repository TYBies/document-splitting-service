# Day 2 Implementation Plan

> **Goal**: Build micro-agents using Day 1's provider infrastructure + extracted smart-automation patterns
> **Target Accuracy**: Maintain 99.3%+ from smart-automation
> **Timeline**: Today (Day 2)

---

## Phase 1: Strategy Interfaces (30 min)

### Files to Create

1. `src/document_splitting_service/strategies/__init__.py`
2. `src/document_splitting_service/strategies/base.py`

### Interfaces to Define

```python
# strategies/base.py
from abc import ABC, abstractmethod
from pydantic import BaseModel

class BoundaryDetectionStrategy(ABC):
    """Strategy for detecting document boundaries."""

    @abstractmethod
    async def detect(
        self,
        current_image: bytes,
        next_image: Optional[bytes],
        context: Optional[Dict] = None
    ) -> BoundaryResult:
        """Detect if there's a boundary between images."""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Strategy name for logging."""
        pass

class RegisterDetectionStrategy(ABC):
    """Strategy for detecting separator pages."""

    @abstractmethod
    async def detect(self, image: bytes) -> RegisterResult:
        """Detect if image is a separator page."""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Strategy name for logging."""
        pass
```

---

## Phase 2: BoundaryDetectionAgent (1 hour)

### Files to Create

1. `src/document_splitting_service/agents/boundary_detection.py`
2. `src/document_splitting_service/strategies/vision_boundary.py`
3. `tests/agents/test_boundary_detection_agent.py`

### Implementation

```python
# agents/boundary_detection.py
class BoundaryDetectionAgent:
    """Micro-agent for document boundary detection."""

    def __init__(
        self,
        strategies: List[BoundaryDetectionStrategy],
        config: SplittingConfig
    ):
        self.strategies = strategies
        self.config = config

    async def detect_boundary(
        self,
        current_image: bytes,
        next_image: Optional[bytes],
        context: Optional[Dict] = None
    ) -> BoundaryResult:
        """Run strategies and combine results."""

        # Run all strategies in parallel
        results = await asyncio.gather(*[
            strategy.detect(current_image, next_image, context)
            for strategy in self.strategies
        ])

        # Combine results (weighted voting or cascade)
        return self._combine_results(results)


# strategies/vision_boundary.py
class VisionBoundaryStrategy(BoundaryDetectionStrategy):
    """Vision-based boundary detection using LLM provider."""

    def __init__(self, provider: LLMProvider, prompt_template: str):
        self.provider = provider  # From Day 1's ProviderFactory!
        self.prompt = prompt_template

    async def detect(
        self,
        current_image: bytes,
        next_image: Optional[bytes],
        context: Optional[Dict] = None
    ) -> BoundaryResult:
        """Use LLM to detect boundaries."""

        # Use extracted prompt from smart-automation
        prompt = self.prompt.format(context=context)

        # Call provider (Mistral/Ollama/etc via Day 1's factory)
        result = await self.provider.analyze_document_boundary(
            current_image,
            next_image,
            prompt
        )

        return BoundaryResult(
            is_boundary=result["is_boundary"],
            confidence=result["confidence"],
            reasoning=result["reasoning"],
            detection_method="vision"
        )
```

---

## Phase 3: RegisterDetectionAgent (2 hours)

### Files to Create

1. `src/document_splitting_service/agents/register_detection.py`
2. `src/document_splitting_service/strategies/vision_register.py`
3. `src/document_splitting_service/strategies/dimension_register.py`
4. `src/document_splitting_service/strategies/blank_page_register.py`
5. `src/document_splitting_service/strategies/barcode_register.py`
6. `tests/agents/test_register_detection_agent.py`

### Strategy Implementations

#### 1. Vision Strategy (Uses LLM)

```python
class VisionRegisterStrategy(RegisterDetectionStrategy):
    """Vision-based register detection using LLM."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider  # From Day 1!

    async def detect(self, image: bytes) -> RegisterResult:
        # Use provider to analyze if it's a separator page
        prompt = "Is this a separator page (Trennblatt, colored paper, blank divider)?"
        result = await self.provider.analyze_image(image, prompt)
        return RegisterResult(...)
```

#### 2. Dimension Strategy (FREE - No LLM)

```python
class DimensionRegisterStrategy(RegisterDetectionStrategy):
    """Detect register pages by aspect ratio."""

    def __init__(self, threshold: float = 1.5):
        self.threshold = threshold

    async def detect(self, image: bytes) -> RegisterResult:
        # Extract from smart-automation's validate_register_by_dimensions()
        img = Image.open(BytesIO(image))
        aspect_ratio = img.width / img.height

        is_register = aspect_ratio > self.threshold
        confidence = min(aspect_ratio / self.threshold, 1.0) if is_register else 0.0

        return RegisterResult(
            is_register=is_register,
            confidence=confidence,
            detection_method="dimension",
            reasoning=f"Aspect ratio: {aspect_ratio:.2f} (threshold: {self.threshold})"
        )
```

#### 3. Blank Page Strategy (FREE - No LLM)

```python
class BlankPageRegisterStrategy(RegisterDetectionStrategy):
    """Detect blank separator pages using pixel density."""

    def __init__(self, threshold: float = 0.05):
        self.threshold = threshold

    async def detect(self, image: bytes) -> RegisterResult:
        # OpenCV + Otsu thresholding
        img = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_GRAYSCALE)
        _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        foreground_ratio = np.count_nonzero(binary) / binary.size
        is_blank = foreground_ratio < self.threshold

        return RegisterResult(
            is_register=is_blank,
            confidence=1.0 - foreground_ratio if is_blank else 0.0,
            detection_method="blank_page",
            reasoning=f"Foreground ratio: {foreground_ratio:.2%}"
        )
```

#### 4. Barcode Strategy (FREE - No LLM)

```python
class BarcodeRegisterStrategy(RegisterDetectionStrategy):
    """Detect register pages by barcode/QR code."""

    async def detect(self, image: bytes) -> RegisterResult:
        # Use zxing-cpp to scan for QR codes
        import zxingcpp

        img = Image.open(BytesIO(image))
        results = zxingcpp.read_barcodes(np.array(img))

        # Check if any barcode contains separator string
        is_register = any("SEPARATOR" in r.text.upper() for r in results)

        return RegisterResult(
            is_register=is_register,
            confidence=1.0 if is_register else 0.0,
            detection_method="barcode",
            reasoning=f"Found {len(results)} barcodes"
        )
```

### Agent Implementation

```python
class RegisterDetectionAgent:
    """Micro-agent for register/separator detection with multiple strategies."""

    def __init__(
        self,
        strategies: List[RegisterDetectionStrategy],
        combination_method: str = "voting"
    ):
        self.strategies = strategies
        self.combination_method = combination_method

    async def detect_register(self, image: bytes) -> RegisterResult:
        """Run all enabled strategies and combine results."""

        # Run strategies in parallel
        results = await asyncio.gather(*[
            strategy.detect(image) for strategy in self.strategies
        ])

        # Combine based on configuration
        if self.combination_method == "voting":
            return self._majority_vote(results)
        elif self.combination_method == "weighted":
            return self._weighted_average(results)
        else:  # cascade
            return self._cascade(results)
```

---

## Phase 4: DocumentAssemblyAgent (1 hour)

### Files to Create

1. `src/document_splitting_service/agents/document_assembly.py`
2. `tests/agents/test_document_assembly_agent.py`

### Implementation

```python
class DocumentAssemblyAgent:
    """Micro-agent for assembling pages into documents."""

    def __init__(self, config: SplittingConfig):
        self.config = config

    async def assemble_documents(
        self,
        pages: List[Path],
        boundary_results: List[BoundaryResult],
        register_results: List[RegisterResult]
    ) -> SplitResult:
        """Assemble pages into documents based on boundaries."""

        # Extract assembly logic from smart-automation
        documents = []
        current_doc_pages = [pages[0]]

        for i in range(1, len(pages)):
            # Check if boundary detected
            if boundary_results[i-1].is_boundary:
                # Finish current document
                documents.append(self._create_document(current_doc_pages))
                current_doc_pages = [pages[i]]

            # Check if register page (standalone)
            elif register_results[i].is_register:
                # Finish current doc, add register as standalone
                documents.append(self._create_document(current_doc_pages))
                documents.append(self._create_document([pages[i]]))  # Standalone
                current_doc_pages = []

            else:
                # Continue current document
                current_doc_pages.append(pages[i])

        # Add final document
        if current_doc_pages:
            documents.append(self._create_document(current_doc_pages))

        return SplitResult(
            documents=documents,
            average_confidence=self._calculate_avg_confidence(documents),
            pages_processed=len(pages)
        )
```

---

## Phase 5: Integration & Testing (1 hour)

### Create Factory for Agent Creation

```python
# factories/agent_factory.py
class AgentFactory:
    """Factory for creating configured agents."""

    @staticmethod
    def create_boundary_detection_agent(
        config: SplittingConfig
    ) -> BoundaryDetectionAgent:
        """Create boundary detection agent with configured strategies."""

        strategies = []

        # Vision strategy (uses Day 1's ProviderFactory)
        if config.strategy_boundary_vision_enabled:
            provider = ProviderFactory.create_provider(
                config,
                provider_override=config.strategy_boundary_vision_provider
            )
            prompt = load_prompt_template("boundary_detection.txt")
            strategies.append(VisionBoundaryStrategy(provider, prompt))

        return BoundaryDetectionAgent(strategies, config)

    @staticmethod
    def create_register_detection_agent(
        config: SplittingConfig
    ) -> RegisterDetectionAgent:
        """Create register detection agent with configured strategies."""

        strategies = []

        # Vision strategy (uses LLM)
        if config.strategy_vision_enabled:
            provider = ProviderFactory.create_provider(
                config,
                provider_override=config.strategy_vision_provider
            )
            strategies.append(VisionRegisterStrategy(provider))

        # Dimension strategy (FREE)
        if config.strategy_dimension_enabled:
            strategies.append(
                DimensionRegisterStrategy(config.strategy_dimension_threshold)
            )

        # Blank page strategy (FREE)
        if config.strategy_blank_page_enabled:
            strategies.append(
                BlankPageRegisterStrategy(config.strategy_blank_page_threshold)
            )

        # Barcode strategy (FREE)
        if config.strategy_barcode_enabled:
            strategies.append(BarcodeRegisterStrategy())

        return RegisterDetectionAgent(
            strategies,
            combination_method=config.register_combination_method
        )
```

### Write Tests

```python
# tests/agents/test_boundary_detection_agent.py
@pytest.mark.asyncio
async def test_boundary_detection_with_vision_strategy():
    """Test boundary detection using vision strategy."""
    # Create mock provider
    mock_provider = Mock(spec=LLMProvider)
    mock_provider.analyze_document_boundary = AsyncMock(
        return_value={
            "is_boundary": True,
            "confidence": 0.95,
            "reasoning": "Logo change detected"
        }
    )

    # Create strategy with mock provider
    strategy = VisionBoundaryStrategy(mock_provider, BOUNDARY_PROMPT)

    # Create agent
    agent = BoundaryDetectionAgent([strategy], config)

    # Test detection
    result = await agent.detect_boundary(current_img, next_img)

    assert result.is_boundary == True
    assert result.confidence == 0.95
    assert result.detection_method == "vision"
```

---

## Success Criteria

- [ ] All agents implement single responsibility
- [ ] Strategies are swappable via configuration
- [ ] Uses Day 1's ProviderFactory for LLM access
- [ ] Maintains 99.3%+ accuracy from smart-automation
- [ ] All tests passing
- [ ] Type hints complete
- [ ] Security scanning passes (bandit)
- [ ] Code review ready

---

## Timeline

| Phase | Task | Time | Status |
|-------|------|------|--------|
| 1 | Strategy interfaces | 30min | Pending |
| 2 | BoundaryDetectionAgent | 1hr | Pending |
| 3 | RegisterDetectionAgent | 2hrs | Pending |
| 4 | DocumentAssemblyAgent | 1hr | Pending |
| 5 | Integration & tests | 1hr | Pending |
| **Total** | | **5.5hrs** | |

---

**Ready to start implementing!**
