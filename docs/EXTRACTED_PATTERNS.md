# Extracted Patterns from smart-automation

> **Source**: smart-automation production codebase (99.3% accuracy)
> **Date**: 2026-02-06
> **Purpose**: Reference for building document-splitting-service micro-agents

---

## 1. Proven Boundary Detection Prompt

**Source**: `docs/LLM_SPLITTING_PROMPT.md`

### System Prompt

```
You are a document splitting expert analyzing scanned property management documents
from German digitization workflows. Your task is to identify document boundaries in
sequential TIFF pages.
```

### Splitting Signals (Priority-Ranked)

#### 🔴 STRONG (Always Split)

1. **Logo/letterhead changes** - different company/authority branding
2. **Separator pages (Trennblatt)** - physical dividers

#### 🟡 MEDIUM (Need 2+ to Split)

3. **Sender/recipient changes** - different addresses
4. **Layout shifts** - letter → invoice → form
5. **Page number restart** - "Seite 1 von X" after completion

#### 🟢 WEAK (Only with Other Signals)

6. **Date changes** - different document dates
7. **Style variations** - font/margin differences

### Special Rules

✅ **ALWAYS SPLIT**:

- Consecutive duplicates (even if identical)
- Attachments (marked "Anlage", "Anhang")
- Separator pages

✅ **ALWAYS KEEP TOGETHER**:

- Continuous page numbers ("Seite 1 von 3" → "Seite 2 von 3")
- Same letterhead + same sender/recipient
- Tables/content spanning multiple pages

⚠️ **SPECIAL CASES**:

- **SEPA forms**: Merge with PREVIOUS document (payment instruction)
- **Cover pages (Deckblatt)**: Merge with NEXT document
- **Uncertain**: Default to keeping together (easier to split than merge)

### Confidence Levels

- **95-100%**: Strong indicator (logo, separator) → Auto-approve
- **80-94%**: Multiple medium indicators → Judge review
- **60-79%**: Mixed weak indicators → Flag for review
- **<60%**: Uncertain → Human review (HITL)

---

## 2. Register Detection Strategies

**Source**: `src/utils/image_utils.py`

### Strategy 1: Dimension-Based Detection

```python
def validate_register_by_dimensions(image_path: Path, threshold: float = 1.5) -> bool:
    """
    Detect register pages by aspect ratio (landscape orientation).

    Logic:
    - Regular documents: Portrait (aspect ratio < 1.0)
    - Register pages: Landscape (aspect ratio > 1.5)

    Threshold: Default 1.5 (width must be 1.5x+ height)
    """
```

**Detection Logic**:

- Load image dimensions
- Calculate aspect_ratio = width / height
- If aspect_ratio > threshold → Register page
- If aspect_ratio <= threshold → Regular document

### Strategy 2: Blank Page Detection

**Source**: Referenced in code (uses OpenCV + Otsu thresholding)

```python
# Pseudo-code from smart-automation
def is_blank_page(image: np.ndarray, threshold: float = 0.05) -> bool:
    """
    Detect blank pages using pixel density analysis.

    Logic:
    1. Convert to grayscale
    2. Apply Otsu's automatic thresholding
    3. Count foreground pixels
    4. If foreground_ratio < threshold → Blank page
    """
```

### Strategy 3: Barcode Detection

**Source**: Referenced in imports (`zxing-cpp`)

```python
# Uses zxing-cpp library for QR code scanning
# Looks for separator string in barcode data
```

### Strategy 4: Deckblatt (Cover Page) Detection

```python
def is_deckblatt_file(filename: str) -> bool:
    """
    Detect Deckblatt (cover page) files by naming convention.

    Pattern: *_DECKBLATT_*.tif
    """
    return "_DECKBLATT_" in filename.upper()
```

---

## 3. Document Assembly Logic

**Source**: `src/agents/document/splitting_agent.py` - `_assemble_documents()`

### Assembly Algorithm

```python
def _assemble_documents(
    batch_id: str,
    page_pairs: List[Tuple[Path, Path]],
    boundary_results: List[BoundaryResult]
) -> List[Document]:
    """
    Assemble pages into documents based on boundary detection.

    Logic:
    1. Start with first page as Document 1
    2. For each subsequent page:
       - If boundary detected → Start new document
       - If register detected → Standalone document
       - Otherwise → Add to current document
    3. Assign metadata (batch_id, confidence)
    4. Sort by page number
    """
```

---

## 4. Batch Processing Pattern

**Source**: `src/agents/document/splitting_agent.py` - `_batch_detect_boundaries()`

### Parallel Batch Processing

```python
async def _batch_detect_boundaries(page_pairs):
    """
    Process pages in parallel batches for performance.

    Configuration:
    - Batch size: 10 concurrent requests (configurable)
    - Timeout: 600 seconds per batch
    - Rate limit handling: Exponential backoff

    Pattern:
    1. Split pages into batches of 10
    2. Process each batch in parallel with asyncio.gather()
    3. Combine results
    4. Handle retries for transient failures
    """
```

---

## 5. Security Validation

**Source**: `src/agents/document/splitting_agent.py` - `_pre_execute()`

### Path Security Checks

```python
async def _pre_execute(input_data: Path):
    """
    Validate paths with security checks.

    Checks:
    1. Resolve symlinks (prevent escape attacks)
    2. Block system directories (/etc, /var, /sys, /proc, /dev, /root, /usr)
    3. Validate within ALLOWED_BASE_DIRECTORIES
    4. Ensure it's a directory (not a file)
    5. Log all validation failures for audit

    Environment:
    - ALLOWED_UPLOAD_DIRS (comma-separated paths)
    - Falls back to hardcoded defaults if not set
    """
```

---

## 6. File Validation

**Source**: `src/utils/file_validation.py` (referenced)

### TIFF Validation

```python
def validate_tiff_file(tiff_path: Path) -> ValidationResult:
    """
    Validate TIFF files before processing.

    Checks:
    1. File exists
    2. Valid TIFF format
    3. File size < 100 MB (prevent memory spikes)
    4. Can be opened by PIL

    Returns:
    - ValidationResult(is_valid, error_message)
    """
```

---

## 7. Image Processing

**Source**: `src/utils/image_utils.py`

### TIFF to Base64 Conversion

```python
def load_tiff_as_base64(tiff_path: Path) -> str:
    """
    Convert TIFF to base64 for Vision API.

    Processing:
    1. Load TIFF with PIL
    2. Convert to RGB (if CMYK or grayscale)
    3. Save as PNG to BytesIO buffer
    4. Encode to base64
    5. Return string (no data URI prefix)

    Benefits:
    - PNG format for better API compatibility
    - RGB conversion for consistent processing
    - Memory-efficient (BytesIO buffer)
    """
```

### TOP/BOTTOM Page Handling

```python
def get_tiff_page_pairs(directory: Path) -> List[Tuple[Path, Optional[Path]]]:
    """
    Pair TOP and BOTTOM pages from duplex scanning.

    Logic:
    1. Find all *_TOP.tif files
    2. For each TOP, look for matching *_BOTTOM.tif
    3. Return pairs: [(top1, bottom1), (top2, None), ...]

    Design:
    - BOTTOM is Optional (may not exist)
    - Sorted by filename for sequential processing
    """
```

---

## 8. Response Models

**Source**: `src/models/ai_responses.py`, `src/models/document.py`

### BoundaryResult (Pydantic)

```python
class BoundaryResult(BaseModel):
    is_boundary: bool
    confidence: float
    reasoning: str
    detection_method: str  # "vision", "barcode", "dimensions", etc.
```

### Document Model

```python
class Document(BaseModel):
    id: str
    pages: List[DocumentPage]
    confidence: float
    batch_id: str
```

### SplitResult

```python
class SplitResult(BaseModel):
    documents: List[Document]
    average_confidence: float
    pages_processed: int
```

---

## 9. German Document Markers

**Source**: Extracted from prompt template

### Visual Clues

- **Rechnung** = Invoice
- **Kontoauszug** = Bank statement
- **Seite X von Y** = Page X of Y
- **Anlage / Anhang** = Attachment (split point)
- **Fortsetzung** = Continuation (keep together)
- **Mit freundlichen Grüßen** = Closing (often end)
- **SEPA-Überweisung** = SEPA transfer form
- **Deckblatt** = Cover page
- **Trennblatt** = Separator page

### Structural Patterns

- Property ID (Objektnummer) changes → new document
- Billing period (Zeitraum) at top → new document
- Billing number (Abrechnungsnummer) unique per document
- Barcode/reference consistent → same document

---

## 10. Configuration Settings

**Source**: `src/config/settings.py` (implied)

### Key Settings

```python
# LLM Provider
llm_provider: str = "mistral-annotations"
mistral_api_key: str

# Batch Processing
max_concurrent_requests: int = 10
retry_max_attempts: int = 3
retry_delay_seconds: float = 1.0

# Timeouts
http_timeout: int = 60  # seconds per API request
batch_timeout: int = 600  # seconds for 10 concurrent requests

# Confidence Thresholds
confidence_auto_approve: float = 0.95
confidence_judge_threshold: float = 0.80

# Post-Processing
enable_post_processing: bool = False
enable_context_refinement: bool = True
```

---

## Summary: What to Reuse in document-splitting-service

### ✅ Extract These (Proven Logic)

1. **Boundary detection prompt** - Exact text from LLM_SPLITTING_PROMPT.md
2. **Register detection algorithms** - Dimension, blank page, barcode strategies
3. **Assembly logic** - Document grouping based on boundaries
4. **Security validation** - Path traversal protection
5. **Image processing** - TIFF to base64 conversion
6. **Response models** - BoundaryResult, Document, SplitResult
7. **German markers** - Document type indicators

### ❌ Don't Copy These (Architecture Differences)

1. **Monolithic agent structure** - We use micro-agents instead
2. **Hard dependencies** - We use Day 1's ProviderFactory
3. **Protocol imports** - We have our own interfaces

---

## Next Steps: Building Micro-Agents

Using extracted patterns, implement:

1. **BoundaryDetectionAgent**
   - Uses proven prompt from LLM_SPLITTING_PROMPT.md
   - Integrates with Day 1's ProviderFactory
   - Single strategy initially (vision-based)

2. **RegisterDetectionAgent**
   - Strategy 1: Vision (uses LLM provider)
   - Strategy 2: Dimension-based (FREE - extracted)
   - Strategy 3: Blank page (FREE - to implement)
   - Strategy 4: Barcode (FREE - zxing-cpp)
   - Combines strategies with weighted voting

3. **DocumentAssemblyAgent**
   - Uses extracted assembly logic
   - Groups pages based on boundary results
   - Handles special cases (SEPA, Deckblatt)

---

**Document Version**: 1.0
**Extracted From**: smart-automation@production
**Target**: document-splitting-service micro-agents
**Accuracy Target**: Maintain 99.3%+ from source
