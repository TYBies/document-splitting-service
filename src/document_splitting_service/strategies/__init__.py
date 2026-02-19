"""
Detection strategies for document processing.

This package contains strategy implementations for:
- Boundary detection (document splitting)
- Register detection (separator pages)
- Document assembly
"""

from document_splitting_service.strategies.barcode_register import BarcodeRegisterStrategy
from document_splitting_service.strategies.base import (
    BoundaryDetectionStrategy,
    BoundaryResult,
    RegisterDetectionStrategy,
    RegisterResult,
)
from document_splitting_service.strategies.blank_page_register import BlankPageRegisterStrategy
from document_splitting_service.strategies.dimension_register import DimensionRegisterStrategy
from document_splitting_service.strategies.edge_holes_register import EdgeHolesRegisterStrategy
from document_splitting_service.strategies.example_register import ExampleRegisterStrategy
from document_splitting_service.strategies.ocr_sparsity_register import OcrSparsityRegisterStrategy
from document_splitting_service.strategies.vision_boundary import VisionBoundaryStrategy
from document_splitting_service.strategies.vision_register import VisionRegisterStrategy

__all__ = [
    # Base classes
    "BoundaryDetectionStrategy",
    "RegisterDetectionStrategy",
    "BoundaryResult",
    "RegisterResult",
    # Boundary strategies
    "VisionBoundaryStrategy",
    # Register strategies
    "VisionRegisterStrategy",
    "DimensionRegisterStrategy",
    "BlankPageRegisterStrategy",
    "EdgeHolesRegisterStrategy",
    "BarcodeRegisterStrategy",
    "ExampleRegisterStrategy",
    "OcrSparsityRegisterStrategy",
]
