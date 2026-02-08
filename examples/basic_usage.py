"""
Basic usage example for document-splitting-service.

Demonstrates the complete micro-agent pipeline:
1. BoundaryDetectionAgent - Detects document boundaries
2. RegisterDetectionAgent - Detects separator pages
3. DocumentAssemblyAgent - Assembles pages into documents
"""

import asyncio
from pathlib import Path

from document_splitting_service.agents import (
    BoundaryDetectionAgent,
    DocumentAssemblyAgent,
    RegisterDetectionAgent,
)
from document_splitting_service.config import SplittingConfig
from document_splitting_service.providers import ProviderFactory
from document_splitting_service.strategies import (
    BarcodeRegisterStrategy,
    BlankPageRegisterStrategy,
    DimensionRegisterStrategy,
    VisionBoundaryStrategy,
    VisionRegisterStrategy,
)


async def main() -> None:
    """Demonstrate complete document splitting pipeline."""

    # 1. Setup configuration
    print("📋 Step 1: Loading configuration...")
    config = SplittingConfig()
    print(f"   Provider: {config.llm_provider}")
    print(f"   Model: {config.mistral_model}")

    # 2. Create LLM provider (Day 1 infrastructure)
    print("\n🔌 Step 2: Creating LLM provider...")
    provider = ProviderFactory.create_provider(config)
    print(f"   Provider created: {type(provider).__name__}")

    # 3. Create detection strategies
    print("\n🎯 Step 3: Creating detection strategies...")

    # Boundary detection strategy (vision-based)
    boundary_strategy = VisionBoundaryStrategy(provider)
    print(f"   - {boundary_strategy.name} (weight: {boundary_strategy.weight})")

    # Register detection strategies (mix of LLM + FREE)
    register_strategies = [
        VisionRegisterStrategy(provider),  # LLM-based (expensive)
        DimensionRegisterStrategy(1.5),  # FREE (aspect ratio)
        BlankPageRegisterStrategy(0.05),  # FREE (pixel density)
    ]

    try:
        register_strategies.append(BarcodeRegisterStrategy())  # FREE (QR codes)
    except RuntimeError:
        print("   - Barcode strategy unavailable (missing zxing-cpp)")

    for strategy in register_strategies:
        cost = "💰 LLM" if strategy.requires_llm else "✅ FREE"
        print(f"   - {strategy.name} (weight: {strategy.weight}) {cost}")

    # 4. Create agents
    print("\n🤖 Step 4: Creating micro-agents...")

    _boundary_agent = BoundaryDetectionAgent(
        strategies=[boundary_strategy], config=config, combination_method="weighted"
    )
    print("   - BoundaryDetectionAgent initialized")

    _register_agent = RegisterDetectionAgent(
        strategies=register_strategies, combination_method="weighted", config=config
    )
    print("   - RegisterDetectionAgent initialized")

    _assembly_agent = DocumentAssemblyAgent(config)
    print("   - DocumentAssemblyAgent initialized")

    # 5. Example: Process a batch of pages
    print("\n📄 Step 5: Processing example batch...")

    # Simulate page paths (replace with real paths)
    pages = [
        Path("data/docyardInput/BK0005_0001_TOP.tif"),
        Path("data/docyardInput/BK0005_0002_TOP.tif"),
        Path("data/docyardInput/BK0005_0003_TOP.tif"),
    ]

    print(f"   Pages to process: {len(pages)}")

    # NOTE: This is a demonstration of the API.
    # In real usage, you would:
    # 1. Load actual TIFF images from disk
    # 2. Convert to bytes using image_utils
    # 3. Pass to agents for processing

    print("\n✅ Setup complete! Agents are ready to process documents.")
    print("\n" + "=" * 60)
    print("USAGE EXAMPLE:")
    print("=" * 60)
    print(
        """
# Load page images
from document_splitting_service.utils.image_utils import convert_tiff_bytes_to_png_bytes

page_images = [convert_tiff_bytes_to_png_bytes(page.read_bytes()) for page in pages]

# Step 1: Detect boundaries between consecutive pages
boundary_results = []
for i in range(len(page_images) - 1):
    result = await boundary_agent.detect_boundary(
        current_image=page_images[i],
        next_image=page_images[i + 1]
    )
    boundary_results.append(result)
    print(f"Boundary {i}: {result.is_boundary} (confidence: {result.confidence:.2%})")

# Step 2: Detect register/separator pages
register_results = []
for i, image in enumerate(page_images):
    result = await register_agent.detect_register(image)
    register_results.append(result)
    print(f"Register {i}: {result.is_register} (confidence: {result.confidence:.2%})")

# Step 3: Assemble documents
split_result = await assembly_agent.assemble_documents(
    pages=pages,
    boundary_results=boundary_results,
    register_results=register_results,
    batch_id="BK0005"
)

# Results
print(f"\\nCreated {split_result.document_count} documents")
print(f"Average confidence: {split_result.average_confidence:.2%}")
print(f"Pages processed: {split_result.pages_processed}")

for doc in split_result.documents:
    print(f"\\nDocument {doc.id}:")
    print(f"  Pages: {doc.page_count}")
    print(f"  Confidence: {doc.confidence:.2%}")
    print(f"  Has register: {doc.has_register}")
    """
    )
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
