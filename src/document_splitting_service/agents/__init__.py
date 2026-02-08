"""
Document processing agents.

Micro-agents following Single Responsibility Principle:
- BoundaryDetectionAgent: Detects document boundaries
- RegisterDetectionAgent: Detects separator pages
- DocumentAssemblyAgent: Assembles pages into documents
"""

from document_splitting_service.agents.boundary_detection import BoundaryDetectionAgent
from document_splitting_service.agents.document_assembly import DocumentAssemblyAgent
from document_splitting_service.agents.register_detection import RegisterDetectionAgent

__all__ = [
    "BoundaryDetectionAgent",
    "DocumentAssemblyAgent",
    "RegisterDetectionAgent",
]
