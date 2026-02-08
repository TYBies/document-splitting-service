# Document Splitting Service

High-accuracy document boundary detection using a micro-agent pipeline.

## Features

- **Micro-agents by default**: BoundaryDetectionAgent → RegisterDetectionAgent → DocumentAssemblyAgent
- **Pluggable LLM providers**: Mistral (cloud), Ollama (local), with registry-based factory
- **Hybrid strategies**: Vision (LLM) + FREE strategies (dimension, blank page, barcode)
- **Pluggable filesystems**: Local or WebDAV/Nextcloud
- **FastAPI service** with a clean `/api/v1/split` endpoint

## Installation

### As a Library

```bash
pip install document-splitting-service
```

Or with Poetry:

```bash
poetry add document-splitting-service
```

### As a Microservice

```bash
git clone https://github.com/your-org/document-splitting-service.git
cd document-splitting-service

cp .env.example .env
# edit .env with your API keys

docker-compose up -d
```

## Usage

### Library Usage (Micro-Agents)

```python
import asyncio
from pathlib import Path

from document_splitting_service.agents import (
    BoundaryDetectionAgent,
    RegisterDetectionAgent,
    DocumentAssemblyAgent,
)
from document_splitting_service.config import SplittingConfig
from document_splitting_service.providers import ProviderFactory
from document_splitting_service.strategies import (
    VisionBoundaryStrategy,
    VisionRegisterStrategy,
    DimensionRegisterStrategy,
    BlankPageRegisterStrategy,
    BarcodeRegisterStrategy,
)
from document_splitting_service.utils.image_utils import convert_tiff_bytes_to_png_bytes


async def split_pages(pages: list[Path], batch_id: str = "BK0005"):
    config = SplittingConfig()
    provider = ProviderFactory.create_provider(config)

    boundary_agent = BoundaryDetectionAgent(
        strategies=[VisionBoundaryStrategy(provider)],
        config=config,
        combination_method="weighted",
    )

    register_agent = RegisterDetectionAgent(
        strategies=[
            DimensionRegisterStrategy(config.strategy_dimension_threshold),
            BlankPageRegisterStrategy(config.strategy_blank_page_threshold),
            BarcodeRegisterStrategy(),
            VisionRegisterStrategy(provider),
        ],
        combination_method="weighted",
        config=config,
    )

    assembly_agent = DocumentAssemblyAgent(config)

    page_images = [convert_tiff_bytes_to_png_bytes(p.read_bytes()) for p in pages]

    boundary_results = []
    for i in range(len(page_images) - 1):
        boundary_results.append(
            await boundary_agent.detect_boundary(
                current_image=page_images[i],
                next_image=page_images[i + 1],
            )
        )

    register_results = []
    for image in page_images:
        register_results.append(await register_agent.detect_register(image))

    return await assembly_agent.assemble_documents(
        pages=pages,
        boundary_results=boundary_results,
        register_results=register_results,
        batch_id=batch_id,
    )


if __name__ == "__main__":
    pages = [
        Path("data/docyardInput/BK0005_0001_TOP.tif"),
        Path("data/docyardInput/BK0005_0002_TOP.tif"),
        Path("data/docyardInput/BK0005_0003_TOP.tif"),
    ]
    result = asyncio.run(split_pages(pages))
    print(f"Documents: {result.document_count}")
```

### API Usage

```bash
# Health check
curl http://localhost:8000/health

# Split a batch
curl -X POST http://localhost:8000/api/v1/split \
  -H "Content-Type: application/json" \
  -d '{
    "batch_id": "BK0005",
    "input_path": "docyardInput",
    "pattern": "*.tif"
  }'
```

## API Endpoints

- `GET /health` - Health check
- `POST /api/v1/split` - Split documents
- `POST /api/v1/split-by-registers` - Split documents by register pages
- `POST /api/v1/split-library` - Legacy library mode (disabled)

## Configuration

See `.env.example` for all options. Key settings:

- `LLM_PROVIDER` (mistral-annotations, mistral-vision, openai, ollama, lmstudio)
- `MISTRAL_API_KEY` / `OPENAI_API_KEY`
- `FILESYSTEM_TYPE` (local, webdav)
- `STRATEGY_*` toggles and thresholds

## Architecture

```
BoundaryDetectionAgent  ->  RegisterDetectionAgent  ->  DocumentAssemblyAgent
        (LLM)            (LLM + FREE strategies)             (logic)
```

## Legacy (Archived)

The old monolithic `SplittingAgent` and related factory/builder flow are archived.
Use the micro-agent pipeline instead. Archived code lives under:

- `src/document_splitting_service/agents/archived/`

## Development

```bash
poetry install
poetry run pytest
poetry run ruff check src/ tests/ --fix
poetry run black src/ tests/
```
