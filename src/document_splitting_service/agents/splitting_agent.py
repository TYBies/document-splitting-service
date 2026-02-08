"""
Legacy SplittingAgent has been archived.

Use micro-agents instead:
- BoundaryDetectionAgent
- RegisterDetectionAgent
- DocumentAssemblyAgent
"""


class SplittingAgent:  # pragma: no cover - legacy stub
    """Stub for archived legacy agent."""

    def __init__(self, *args, **kwargs) -> None:
        raise RuntimeError(
            "Legacy SplittingAgent is archived. "
            "Use micro-agents (BoundaryDetectionAgent/RegisterDetectionAgent/DocumentAssemblyAgent)."
        )
