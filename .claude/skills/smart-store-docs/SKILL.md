---
name: smart-store-docs
description: Analyze Smart-Store.de documents from BK0005 batch. Use when working with TIFF files, document classification, extraction schemas, or German property management documents. Includes ground truth data and category mappings.
---

# Smart-Store.de Document Processing Context

## Overview

**Client**: Smart-Store.de - Leading German digitization service provider
**Use Case**: Property management document processing
**Dataset**: BK0005 batch (133 documents, 288 TIFF files)
**Language**: German (100%)
**Goal**: Replace expensive LectorAI (€18k-36k/month) with Mistral AI (96-99% cost reduction)

## Ground Truth Data Locations

### Input Files

```
data/docyardInput/          # 288 TIFF files (scanned documents)
├── BK0005_001_TOP.tif     # Page 1 front
├── BK0005_001_BOTTOM.tif  # Page 1 back (may be blank)
├── BK0005_002_TOP.tif
└── ...
```

### Ground Truth Classifications

```
data/lectureOutput/BK0005.json  # 133 classified documents (LectorAI output)
```

**Structure:**

```json
{
  "documents": [
    {
      "id": "BK0005_001",
      "category": "Rechnungen Allgemein",
      "pages": ["BK0005_001_TOP.tif", "BK0005_001_BOTTOM.tif"],
      "extracted_data": {
        "rechnungsnummer": "RE-2024-001",
        "datum": "15.03.2024",
        "betrag": "1.234,56 €"
      }
    }
  ]
}
```

## Document Categories (25 Types)

### Top 7 Types (72.9% of Volume)

1. **Rechnungen Allgemein** (General Invoices) - 28 docs (21.1%)
   - Schema: `src/config/extraction_schemas/tier1_schemas.json`
   - Fields: rechnungsnummer, datum, betrag, lieferant, leistungszeitraum

2. **Kontoauszüge** (Bank Statements) - 26 docs (19.5%)
   - Schema: `src/config/extraction_schemas/tier1_schemas.json`
   - Fields: kontonummer, datum, bank, anfangssaldo, endsaldo

3. **Zahlungsanweisungen** (Payment Orders) - 13 docs (9.8%)
   - Schema: `src/config/extraction_schemas/tier1_schemas.json`
   - Fields: zahlungsempfänger, betrag, verwendungszweck, fälligkeitsdatum

4. **Kostenabrechnung Müll** (Waste Disposal) - 8 docs (6.0%)
   - Schema: `src/config/extraction_schemas/tier1_schemas.json`

5. **Kostenabrechnung Messdienstleister** (Metering) - 8 docs (6.0%)
   - Schema: `src/config/extraction_schemas/tier1_schemas.json`

6. **Diverse Dokumente** (Miscellaneous) - 8 docs (6.0%)
   - Schema: `src/config/extraction_schemas/tier1_schemas.json`

7. **Schriftverkehr** (Correspondence) - 6 docs (4.5%)
   - Schema: `src/config/extraction_schemas/tier1_schemas.json`

### Tier 2 Types (5 types, 27.8% volume)

See: `src/config/extraction_schemas/tier2_schemas.json`

### Tier 3 Types (13 types, 11.3% volume - Long Tail)

See: `src/config/extraction_schemas/tier3_generic_schema.json`

## Configuration Files

### Category Mapping

```
src/config/category_mapping.json
```

Maps all 25 document types with descriptions and examples.

### Extraction Schemas

```
src/config/extraction_schemas/
├── tier1_schemas.json          # Top 7 types (detailed extraction)
├── tier2_schemas.json          # Next 5 types (moderate extraction)
├── tier3_generic_schema.json   # Long tail (flexible schema)
└── schema_registry.json        # Central mapping
```

## German Language Requirements

### Date Format

- **Format**: DD.MM.YYYY
- **Examples**: 15.03.2024, 01.12.2023
- **Parsing**: Use `src/utils/german_parsers.py` (to be implemented)

### Currency Format

- **Format**: 1.234,56 € (thousands separator: ., decimal: ,)
- **Examples**: 1.234,56 €, 500,00 €, 12.345,67 €
- **Parsing**: Use `src/utils/german_parsers.py` (to be implemented)

### Special Characters

- **Umlauts**: ä, ö, ü, ß
- **Encoding**: UTF-8 with BOM (for LectorAI compatibility)

## Document Processing Pipeline

### 1. Splitting

**Agent**: `src/agents/document/splitting_agent.py`
**Input**: Multi-page TIFF batch (e.g., BK0005_001_TOP.tif to BK0005_288_BOTTOM.tif)
**Output**: Individual documents with page ranges
**Challenge**: Detect document boundaries, handle blank BOTTOM pages

### 2. Classification

**Agent**: `src/agents/document/classification_agent.py`
**Input**: Single document (one or more pages)
**Output**: Category + confidence score
**Categories**: 25 types (see category_mapping.json)

### 3. Extraction

**Agent**: `src/agents/document/extraction_agent.py`
**Input**: Classified document + category
**Output**: Structured data based on schema (tier 1/2/3)
**Challenge**: German date/currency parsing, field validation

### 4. Confidence Routing

**Handler**: `src/agents/document/routing_handler.py`
**Tiers**:

- ≥95%: Auto-approve (70-80% volume)
- 80-94%: Mistral Judge validation (15-25% volume)
- <80%: HITL queue (5-10% volume)

## Integration Requirements

### Input Source

- **System**: Nextcloud
- **Format**: TIFF files (duplex scans)
- **Naming**: BK####_###_TOP.tif / BK####_###_BOTTOM.tif

### Output Target

- **System**: DocYard DMS
- **Format**: LectorAI-compatible JSON
- **Encoding**: UTF-8 with BOM
- **Structure**: See `data/lectureOutput/BK0005.json` for format

## GDPR Compliance

### Requirements

- ✅ **EU Data Sovereignty**: Mistral AI (French, EU-hosted)
- ✅ **No US CLOUD Act**: Data never leaves EU
- ✅ **Encryption**: AES-256 at rest, TLS 1.3 in transit
- ✅ **Access Control**: RBAC with audit logs
- ✅ **Right to Delete**: GDPR Article 17 compliance

### Data Handling

- All document processing in EU
- No data sent to US-based services
- Mistral AI models hosted in EU
- PostgreSQL (planned) hosted in EU

## Testing with Ground Truth

### Load Ground Truth Data

```python
import json
from pathlib import Path

def load_ground_truth():
    """Load BK0005 ground truth data."""
    with open("data/lectureOutput/BK0005.json", "r", encoding="utf-8") as f:
        return json.load(f)

ground_truth = load_ground_truth()
```

### Validate Against Ground Truth

```python
def validate_classification(result, ground_truth_doc):
    """Compare classification result to ground truth."""
    return result.category == ground_truth_doc["category"]
```

### Accuracy Metrics

- **Target**: 95%+ classification accuracy
- **Target**: 90%+ extraction accuracy
- **Dataset**: 133 documents (BK0005 batch)

## Volume and Performance

### Current Volume

- **Test**: 133 documents (BK0005)
- **Expected Production**: 2,000 docs/day, 60,000/month

### Performance Targets (POC)

- **Classification**: <2s per document
- **Extraction**: <3s per document
- **End-to-end**: <10s per document

## Quick Reference Commands

### Analyze Ground Truth

```bash
# View ground truth structure
python -c "import json; print(json.dumps(json.load(open('data/lectureOutput/BK0005.json')), indent=2)[:1000])"
```

### Count Document Types

```bash
# Count by category (requires jq)
jq '.documents | group_by(.category) | map({category: .[0].category, count: length})' data/lectureOutput/BK0005.json
```

### View TIFF Files

```bash
# List TIFF files
ls -lh data/docyardInput/ | head -20
```

## Resources

- Data Analysis: `docs/DATA_ANALYSIS.md`
- Architecture: `docs/ARCHITECTURE.md`
- POC Plan: `docs/POC_PLAN.md`
- Category Mapping: `src/config/category_mapping.json`
- Extraction Schemas: `src/config/extraction_schemas/`
