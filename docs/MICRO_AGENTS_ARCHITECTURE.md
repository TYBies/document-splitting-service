# Micro-Agents Architecture for Document Splitting Service

> **Updated**: 2026-02-05
> **Approach**: Small dedicated agents + Swappable LLM providers + .env configuration

---

## Architecture Overview

### Core Principle: One Agent = One Task

Instead of one monolithic SplittingAgent, we have multiple small agents:

```
Document Processing Pipeline:
┌─────────────────────────────────────────┐
│ BoundaryDetectionAgent                 │  ← Detects "is this a new document?"
│ - Uses: Mistral Document Annotations   │
│ - Swappable: OpenAI, Ollama, etc.      │
│ - Config: .env                          │
└─────────────────────────────────────────┘
           ↓
┌─────────────────────────────────────────┐
│ RegisterDetectionAgent                 │  ← Detects separator pages
│ - Strategy 1: Vision (LLM)             │
│ - Strategy 2: Barcode (no LLM)         │
│ - Strategy 3: Blank page (no LLM)      │
│ - Strategy 4: Keywords (optional LLM)  │
│ - Config: Enable/disable via .env      │
└─────────────────────────────────────────┘
           ↓
┌─────────────────────────────────────────┐
│ DocumentAssemblyAgent                  │  ← Groups pages into documents
│ - Simple logic-based assembly          │
│ - Optional LLM validation              │
└─────────────────────────────────────────┘
```

---

## LLM Provider System

### Provider Interface

```python
class LLMProvider(Protocol):
    """Swappable LLM provider interface."""

    async def analyze_document_boundary(
        self,
        image_base64: str,
        context: Optional[Dict] = None
    ) -> BoundaryResult:
        """Analyze if image is a document boundary."""
        pass

    async def detect_register(
        self,
        image_base64: str
    ) -> bool:
        """Detect if image is a register/separator page."""
        pass
```

### Provider Implementations

**1. MistralAnnotationsProvider** (Default - 99.3% accuracy)

- Uses Mistral Document Annotations API
- Same as smart-automation current setup
- Cost: $3 per 1,000 pages
- Pydantic schema-based output

**2. MistralVisionProvider** (Backup)

- Uses Mistral Pixtral Large
- Cost: $55.62 per 1,000 pages (more expensive)
- Only use if Annotations unavailable

**3. OpenAIProvider** (Alternative cloud)

- Uses GPT-4o with vision
- For clients who prefer OpenAI
- Swappable via .env

**4. OllamaProvider** (Local - free)

- Local Ollama server
- Models: llava, llama3-vision, etc.
- Free, fast, no API costs

**5. LMStudioProvider** (Local - free)

- Local LM Studio server
- Same models as Ollama
- Alternative local option

---

## Configuration via .env

### Example .env Configuration

```bash
# ============================================================
# DOCUMENT SPLITTING SERVICE CONFIGURATION
# ============================================================

# -----------------------------
# LLM Provider Selection
# -----------------------------
# Options: mistral-annotations, mistral-vision, openai, ollama, lmstudio
LLM_PROVIDER=mistral-annotations

# Mistral Configuration (Cloud)
MISTRAL_API_KEY=your_mistral_api_key_here
MISTRAL_API_BASE=https://api.mistral.ai
MISTRAL_MODEL=pixtral-large-latest

# OpenAI Configuration (Alternative Cloud)
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o

# Ollama Configuration (Local)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llava

# LM Studio Configuration (Local)
LMSTUDIO_BASE_URL=http://localhost:1234
LMSTUDIO_MODEL=mistral-7b-instruct

# -----------------------------
# Agent Configuration (Enable/Disable)
# -----------------------------
# Boundary Detection Agent
AGENT_BOUNDARY_DETECTION_ENABLED=true
AGENT_BOUNDARY_DETECTION_PROVIDER=mistral-annotations
AGENT_BOUNDARY_DETECTION_CONFIDENCE_THRESHOLD=0.90

# Register Detection Agent
AGENT_REGISTER_DETECTION_ENABLED=true

# Register Detection Strategies (enable/disable individually)
STRATEGY_VISION_ENABLED=true
STRATEGY_VISION_PROVIDER=mistral-annotations
STRATEGY_BARCODE_ENABLED=true
STRATEGY_BLANK_PAGE_ENABLED=true
STRATEGY_BLANK_PAGE_THRESHOLD=0.05
STRATEGY_KEYWORD_ENABLED=false
STRATEGY_DIMENSION_ENABLED=true
STRATEGY_DIMENSION_THRESHOLD=1.5

# Document Assembly Agent
AGENT_ASSEMBLY_ENABLED=true
AGENT_ASSEMBLY_USE_LLM=false  # Use simple logic (no LLM costs)

# Validation Agent (optional - costs extra)
AGENT_VALIDATION_ENABLED=false
AGENT_VALIDATION_PROVIDER=mistral-annotations

# -----------------------------
# Processing Configuration
# -----------------------------
# Batch processing
MAX_CONCURRENT_REQUESTS=10
RETRY_MAX_ATTEMPTS=3
RETRY_DELAY_SECONDS=1.0

# Confidence thresholds
CONFIDENCE_AUTO_APPROVE=0.95
CONFIDENCE_JUDGE_THRESHOLD=0.80

# -----------------------------
# Cost Optimization
# -----------------------------
# Use cheaper local LLM for non-critical tasks
USE_LOCAL_FOR_VALIDATION=true
LOCAL_VALIDATION_PROVIDER=ollama

# Skip optional agents to save costs
SKIP_VALIDATION_AGENT=true
```

---

## Agent Specifications

### 1. BoundaryDetectionAgent

**Purpose**: Detect if a page starts a new document

**Input**: Image (base64), optional context (previous page summary)

**Output**:

```python
@dataclass
class BoundaryResult:
    is_boundary: bool
    confidence: float
    reasoning: str
    page_summary: str
```

**LLM Provider**: Configurable via `AGENT_BOUNDARY_DETECTION_PROVIDER`

**Default**: Mistral Document Annotations

**Configuration**:

```bash
AGENT_BOUNDARY_DETECTION_ENABLED=true
AGENT_BOUNDARY_DETECTION_PROVIDER=mistral-annotations
AGENT_BOUNDARY_DETECTION_CONFIDENCE_THRESHOLD=0.90
```

---

### 2. RegisterDetectionAgent

**Purpose**: Detect separator pages (registers, Trennblatt)

**Strategies** (each can be enabled/disabled):

#### Strategy 1: Vision-Based (Uses LLM)

```bash
STRATEGY_VISION_ENABLED=true
STRATEGY_VISION_PROVIDER=mistral-annotations
```

- Detects colored paper, hole punches, "Trennblatt" text
- Uses LLM for visual analysis
- High accuracy, costs API calls

#### Strategy 2: Barcode/QR Code (No LLM)

```bash
STRATEGY_BARCODE_ENABLED=true
```

- Scans for QR codes with separator string
- Uses zxing library (local, free)
- Fast, 100% accurate for barcoded separators

#### Strategy 3: Blank Page (No LLM)

```bash
STRATEGY_BLANK_PAGE_ENABLED=true
STRATEGY_BLANK_PAGE_THRESHOLD=0.05  # 5% foreground pixels
```

- OpenCV pixel density analysis
- Otsu's automatic thresholding
- Fast, free, works for truly blank pages

#### Strategy 4: Keyword-Based (Optional LLM)

```bash
STRATEGY_KEYWORD_ENABLED=false
```

- Looks for "SEPARATOR", "DIVIDER", etc.
- Can use OCR (LLM) or existing text
- Configurable keyword list

#### Strategy 5: Dimension-Based (No LLM)

```bash
STRATEGY_DIMENSION_ENABLED=true
STRATEGY_DIMENSION_THRESHOLD=1.5  # Aspect ratio
```

- Checks if landscape (width > height × 1.5)
- Fast heuristic for physical separators
- Free, simple

**Output**:

```python
@dataclass
class RegisterResult:
    is_register: bool
    strategy_used: str  # "vision", "barcode", "blank_page", etc.
    confidence: float
    reasoning: str
```

---

### 3. DocumentAssemblyAgent

**Purpose**: Group pages into documents based on boundaries

**Input**: List of pages + boundary results

**Output**: List of Document objects

**LLM Usage**: Optional (configurable)

```bash
AGENT_ASSEMBLY_ENABLED=true
AGENT_ASSEMBLY_USE_LLM=false  # Save costs with simple logic
```

**Logic**:

- If boundary detected → start new document
- If register detected → standalone document
- Otherwise → add to current document

---

### 4. ValidationAgent (Optional)

**Purpose**: Validate results with LLM

**When to use**: Low-confidence results need review

**Configuration**:

```bash
AGENT_VALIDATION_ENABLED=false  # Disable to save costs
AGENT_VALIDATION_PROVIDER=mistral-annotations
AGENT_VALIDATION_THRESHOLD=0.80  # Only validate if confidence < 0.80
```

---

## Provider Implementation Example

### Mistral Annotations Provider (Default)

```python
class MistralAnnotationsProvider:
    """Mistral Document AI Annotations provider (99.3% accuracy)."""

    def __init__(self, config: Settings):
        self.api_key = config.mistral_api_key
        self.base_url = config.mistral_api_base
        self.client = MistralClient(api_key=self.api_key)

    async def analyze_document_boundary(
        self,
        image_base64: str,
        context: Optional[Dict] = None
    ) -> BoundaryResult:
        """Use Document Annotations to detect boundaries."""

        # Define Pydantic schema for boundary detection
        class BoundarySchema(BaseModel):
            is_boundary: bool
            confidence: float
            reasoning: str
            page_summary: str

        # Call Mistral Annotations API
        response = await self.client.chat.complete_async(
            model="pixtral-large-latest",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": f"data:image/jpeg;base64,{image_base64}"},
                        {"type": "text", "text": self._get_boundary_prompt(context)}
                    ]
                }
            ],
            response_format={"type": "json_schema", "json_schema": BoundarySchema}
        )

        # Parse response
        result = BoundarySchema.model_validate_json(response.choices[0].message.content)

        return BoundaryResult(
            is_boundary=result.is_boundary,
            confidence=result.confidence,
            reasoning=result.reasoning,
            page_summary=result.page_summary
        )
```

### Ollama Provider (Local - Free)

```python
class OllamaProvider:
    """Local Ollama provider (free, fast)."""

    def __init__(self, config: Settings):
        self.base_url = config.ollama_base_url
        self.model = config.ollama_model

    async def analyze_document_boundary(
        self,
        image_base64: str,
        context: Optional[Dict] = None
    ) -> BoundaryResult:
        """Use local Ollama model for boundary detection."""

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": self._get_boundary_prompt(context),
                    "images": [image_base64],
                    "format": "json"
                }
            )

        # Parse Ollama response
        result = response.json()

        return BoundaryResult(
            is_boundary=result["is_boundary"],
            confidence=result["confidence"],
            reasoning=result["reasoning"],
            page_summary=result.get("summary", "")
        )
```

---

## Configuration Loading with pydantic-settings

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """Load configuration from .env file."""

    # LLM Provider
    llm_provider: str = "mistral-annotations"

    # Mistral
    mistral_api_key: str
    mistral_api_base: str = "https://api.mistral.ai"
    mistral_model: str = "pixtral-large-latest"

    # OpenAI
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o"

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llava"

    # LM Studio
    lmstudio_base_url: str = "http://localhost:1234"
    lmstudio_model: str = "mistral-7b-instruct"

    # Agents
    agent_boundary_detection_enabled: bool = True
    agent_boundary_detection_provider: str = "mistral-annotations"
    agent_boundary_detection_confidence_threshold: float = 0.90

    agent_register_detection_enabled: bool = True

    # Strategies
    strategy_vision_enabled: bool = True
    strategy_vision_provider: str = "mistral-annotations"
    strategy_barcode_enabled: bool = True
    strategy_blank_page_enabled: bool = True
    strategy_blank_page_threshold: float = 0.05
    strategy_keyword_enabled: bool = False
    strategy_dimension_enabled: bool = True
    strategy_dimension_threshold: float = 1.5

    # Assembly
    agent_assembly_enabled: bool = True
    agent_assembly_use_llm: bool = False

    # Validation
    agent_validation_enabled: bool = False
    agent_validation_provider: str = "mistral-annotations"

    # Processing
    max_concurrent_requests: int = 10
    retry_max_attempts: int = 3
    retry_delay_seconds: float = 1.0

    # Confidence
    confidence_auto_approve: float = 0.95
    confidence_judge_threshold: float = 0.80

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
```

---

## Usage Examples

### Example 1: Production (Mistral Annotations)

```bash
# .env
LLM_PROVIDER=mistral-annotations
MISTRAL_API_KEY=your_production_key

AGENT_BOUNDARY_DETECTION_ENABLED=true
AGENT_REGISTER_DETECTION_ENABLED=true
STRATEGY_VISION_ENABLED=true
STRATEGY_BARCODE_ENABLED=true
STRATEGY_BLANK_PAGE_ENABLED=true

# Cost: ~$3 per 1,000 pages
# Accuracy: 99.3%
```

### Example 2: Development (Local Ollama)

```bash
# .env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llava

AGENT_BOUNDARY_DETECTION_ENABLED=true
AGENT_REGISTER_DETECTION_ENABLED=true
STRATEGY_VISION_ENABLED=true
STRATEGY_VISION_PROVIDER=ollama

# Cost: $0 (free local)
# Accuracy: ~85% (lower than Mistral)
```

### Example 3: Cost-Optimized (Mix of cloud + local)

```bash
# .env
# Use Mistral for critical boundary detection
AGENT_BOUNDARY_DETECTION_PROVIDER=mistral-annotations

# Use free strategies for register detection
STRATEGY_VISION_ENABLED=false  # Disable expensive vision
STRATEGY_BARCODE_ENABLED=true  # Free
STRATEGY_BLANK_PAGE_ENABLED=true  # Free
STRATEGY_DIMENSION_ENABLED=true  # Free

# Use local LLM for validation (optional)
AGENT_VALIDATION_ENABLED=true
AGENT_VALIDATION_PROVIDER=ollama

# Cost: ~$3 per 1,000 pages (only boundary detection uses API)
```

---

## Implementation Plan (THIS WEEK)

### Day 1: LLM Provider System

1. Create `LLMProvider` protocol interface
2. Implement `MistralAnnotationsProvider` (copy from smart-automation)
3. Implement `OllamaProvider` (local support)
4. Create provider factory (selects based on .env)
5. Write tests for each provider

### Day 2: Micro-Agents

1. Create `BoundaryDetectionAgent` (uses LLM provider)
2. Create `RegisterDetectionAgent` (multi-strategy)
3. Create `DocumentAssemblyAgent` (simple logic)
4. Wire up with provider factory
5. Write tests for each agent

### Day 3: Integration & Deployment

1. Create main splitting pipeline (orchestrates agents)
2. Test with Smart-Store data (validate 99%+ accuracy)
3. Deploy as library in smart-automation
4. Document configuration options
5. Create deployment guide

---

## Benefits of This Architecture

### 1. Flexibility

- Swap LLM providers via .env (Mistral → OpenAI → Ollama)
- Enable/disable agents individually
- Enable/disable detection strategies

### 2. Cost Optimization

- Use expensive cloud LLMs only where needed
- Use free local LLMs for non-critical tasks
- Disable optional agents to save money

### 3. Modularity

- Each agent is independent
- Easy to test, debug, replace
- Add new agents without touching existing

### 4. Configuration

- All settings in .env (no YAML files)
- Easy to change without code changes
- Docker-friendly (environment variables)

### 5. Maintainability

- Small agents = easier to understand
- Clear responsibilities
- SOLID principles enforced

---

## Success Criteria

- ✅ LLM provider swappable via .env
- ✅ Agents enable/disable via .env
- ✅ Maintains 99%+ accuracy (Mistral Annotations)
- ✅ Works with local LLMs (Ollama, LM Studio)
- ✅ All configuration via .env (no hardcoded values)
- ✅ Deployed THIS WEEK

---

**Document Version**: 1.0
**Last Updated**: 2026-02-05
**Status**: Ready for Implementation
**Next Action**: Start Day 1 (LLM Provider System)
