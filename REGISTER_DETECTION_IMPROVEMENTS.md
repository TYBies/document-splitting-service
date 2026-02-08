# Register Detection & PDF Generation - Implementation Status

## Problem Identified

The `/api/v1/split-by-registers` endpoint was returning **0 registers** from 198 pages because:

1. **Dimension Strategy** only detected landscape-oriented pages (aspect ratio > 1.5)
2. **Vision Strategy** prompt emphasized "landscape orientation" as a key indicator
3. **Weighted combination** required >0.5 confidence, but portrait registers scored low

**User Feedback**: "sometimes register is not landscape" - this was the key insight!

---

## ✅ Completed Improvements

### 1. Vision Strategy Prompt Enhancement

**File**: `src/document_splitting_service/strategies/vision_register.py:30-60`

**Changes**:

- Added German property management context (WEG documents)
- Removed landscape orientation requirement
- **Explicitly stated**: "Can be portrait OR landscape orientation"
- Added specific indicators:
  - Unit numbers (TOP 1, TOP 2)
  - Account names
  - Property names
  - Single-line headers
- Improved negative examples (what's NOT a register)

**Before**:

```
Typical separator indicators:
- Mostly blank or very low text density
- Landscape orientation or tabbed/divider sheet  # ❌ Too restrictive!
```

**After**:

```
Typical Register/Trennblatt indicators in German property management:
- Very minimal or no content (mostly blank)
- Single large label/title in center
- Keywords: "REGISTER", "TRENNBLATT", unit numbers (e.g., "TOP 1", "TOP 2")
- Can be portrait OR landscape orientation  # ✅ Fixed!
```

### 2. Disabled Dimension Strategy

**File**: `.env:53`

```bash
# Before
STRATEGY_DIMENSION_ENABLED=true  # ❌ Rejected portrait registers

# After
STRATEGY_DIMENSION_ENABLED=false  # ✅ No longer blocking portrait registers
```

**Active Strategies** (confirmed in logs):

- ✅ Vision (LLM): True
- ✅ Blank Page: True
- ✅ Barcode: True
- ❌ Dimension: False (disabled)

### 3. PDF Generation Utilities

**File**: `src/document_splitting_service/utils/image_utils.py:331-442`

Added two new functions:

```python
def convert_tiff_to_pdf(tiff_path: Path, pdf_output_path: Path) -> None:
    """
    Convert a single TIFF file to PDF.

    Use case: Deckblatt and individual registers
    Example: 0005_0050_TOP.tif → 0005_0050_TOP.pdf
    """
```

```python
def convert_tiff_list_to_pdf(
    tiff_paths: List[Path],
    pdf_output_path: Path
) -> None:
    """
    Convert multiple TIFF files into a single multi-page PDF.

    Use case: Document pages grouped between registers
    Example: [page1.tif, page2.tif, page3.tif] → BK0005-001.pdf
    """
```

**Exported** via `src/document_splitting_service/utils/__init__.py`:

- `convert_tiff_to_pdf`
- `convert_tiff_list_to_pdf`
- `is_deckblatt_file`
- `extract_deckblatt_metadata`

### 4. Docker Image Rebuilt

- ✅ Latest code with improved vision prompt
- ✅ PDF utilities included
- ✅ Dimension strategy disabled
- ✅ Service healthy and running

---

## 📋 Remaining Work

### 1. Integrate PDF Generation into API Endpoints

**Locations**:

- `src/document_splitting_service/api/app.py` - `/api/v1/split` endpoint
- `src/document_splitting_service/api/app.py` - `/api/v1/split-by-registers` endpoint

**Required Logic**:

```python
# Pseudo-code for PDF generation integration

# 1. Detect Deckblatt (file with _0000_ in name)
if is_deckblatt_file(file_path):
    deckblatt_pdf = Path(pdf_output_dir) / f"{batch_id}_0000.pdf"
    convert_tiff_to_pdf(file_path, deckblatt_pdf)

# 2. For each detected register
for register in detected_registers:
    # Save register as PDF with original filename
    register_pdf = Path(pdf_output_dir) / f"{register.filename.replace('.tif', '.pdf')}"
    convert_tiff_to_pdf(register.source_path, register_pdf)

# 3. For documents grouped between registers
for doc_id, doc_pages in documents_by_register.items():
    # Combine multiple pages into single PDF
    doc_pdf = Path(pdf_output_dir) / f"{batch_id}-{doc_id:03d}.pdf"
    convert_tiff_list_to_pdf(doc_pages, doc_pdf)
```

### 2. Test Improved Register Detection

**Test Script** (small sample):

```bash
curl -X POST http://localhost:8001/api/v1/split-by-registers \
  -H "Content-Type: application/json" \
  -d '{
    "batch_id": "TEST_REGISTERS",
    "input_path": ".",
    "pattern": "0005_00[0-2][0-9]_TOP.tif"
  }' | jq '{
    batch_id,
    pages_processed,
    register_count: (.registers | length),
    registers: [.registers[] | {filename, confidence, detected_by: .metadata.detected_by}]
  }'
```

**Expected Output** (if working):

```json
{
  "batch_id": "TEST_REGISTERS",
  "pages_processed": 20,
  "register_count": 3,  // Should now detect some registers!
  "registers": [
    {
      "filename": "0005_0004_TOP.tif",
      "confidence": 0.95,
      "detected_by": "vision"
    },
    ...
  ]
}
```

### 3. Deckblatt Handling

The Deckblatt file already exists:

```
0005_0000=WEG Clayallee 334-a-b 14169 Berlin Wohngeldkonto 2024.tif
```

**Required**:

- Include Deckblatt in processing patterns (currently excluded by `0005_*_TOP.tif`)
- Generate PDF: `0005_0000.pdf`
- Use `is_deckblatt_file()` and `extract_deckblatt_metadata()` utilities

### 4. Full Batch Processing with PDFs

**Current Batch Results** (from previous run):

- 198 pages processed
- 133 documents detected
- 92% average confidence
- **0 registers detected** ❌ (should improve with new vision strategy)

**Expected Structure** (after implementation):

```
/Users/toyin/Projects/docyardOutputPdf/
├── BK0005_0000.pdf              # Deckblatt
├── 0005_0004_TOP.pdf            # Register 1
├── 0005_0050_TOP.pdf            # Register 2
├── 0005_0100_TOP.pdf            # Register 3
├── BK0005-001.pdf               # Document 1 (pages 0002-0003)
├── BK0005-002.pdf               # Document 2 (pages 0005,0007,0009)
└── ...
```

---

## 🔧 Quick Test Commands

### Check Service Health

```bash
curl http://localhost:8001/health | jq
```

### Test Register Detection (Small Sample)

```bash
curl -X POST http://localhost:8001/api/v1/split-by-registers \
  -H "Content-Type: application/json" \
  -d '{"batch_id":"QUICK_TEST","input_path":".","pattern":"0005_00[0-1][0-5]_TOP.tif"}' \
  | jq '{batch_id, pages_processed, register_count: (.registers | length)}'
```

### View Logs for Register Detection

```bash
docker-compose logs document-splitting-service 2>&1 \
  | grep -E "(separator.*detected|Register detection complete)" \
  | tail -20
```

### Check Configuration

```bash
docker-compose logs document-splitting-service 2>&1 \
  | grep -A 10 "Enabled register detection strategies"
```

---

## 📊 Configuration Summary

| Setting | Before | After | Status |
|---------|--------|-------|--------|
| **STRATEGY_VISION_ENABLED** | `true` | `true` | ✅ Enhanced prompt |
| **STRATEGY_DIMENSION_ENABLED** | `true` | `false` | ✅ Disabled |
| **STRATEGY_BLANK_PAGE_ENABLED** | `true` | `true` | ✅ Active |
| **STRATEGY_BARCODE_ENABLED** | `true` | `true` | ✅ Active |
| **Vision Prompt** | Landscape bias | Portrait + Landscape | ✅ Fixed |
| **PDF Utilities** | None | 2 functions | ✅ Added |

---

## 🎯 Next Steps

1. **Immediate**: Run a quick test to verify register detection is now working
2. **API Integration**: Add PDF generation to split endpoints (requires code changes in `app.py`)
3. **Testing**: Process a small batch and verify PDF output structure
4. **Full Batch**: Run complete BK0005 batch with PDF generation

**Key Files to Modify**:

- `src/document_splitting_service/api/app.py` - Add PDF generation logic
- Test with small batches first before running full 198-page batch

---

## 📝 User Requirements Checklist

Based on user feedback: *"sometimes register is not landscape, you should create pdf for deckblatt and register as well, and save each register with there filename e.g '0005_0050_TOP.tif'"*

- [x] Remove landscape orientation requirement
- [x] Add PDF generation utilities
- [ ] Create PDF for Deckblatt (`0005_0000.pdf`)
- [ ] Create PDFs for each register with original filename (`0005_0050_TOP.pdf`)
- [ ] Create PDFs for documents grouped between registers
- [ ] Test and verify improved register detection

**Status**: 50% Complete - Core fixes implemented, PDF integration pending
