---
name: tdd-workflow
description: Guide test-driven development for smart-automation project. Use when implementing new features, agents, or services. Enforces write-tests-first approach with pytest and asyncio.
---

# TDD Workflow for Smart Automation

## When to Use This Skill

- Implementing new document processing agents (splitting, classification, extraction)
- Adding new services or utilities
- Creating API endpoints
- Refactoring existing code

## TDD Process

### 1. Research Phase

**READ these files first:**

- `docs/TDD_IMPLEMENTATION_GUIDE.md` - Complete TDD guide
- `docs/IMPLEMENTATION_STATUS.md` - What exists vs. what needs building
- Relevant architecture docs for the feature
- Ground truth data: `data/lectureOutput/BK0005.json`

### 2. Write Tests First

**ALWAYS write failing tests before implementation:**

```python
# Example test structure
import pytest
from src.agents.document.splitting_agent import SplittingAgent
from src.models.document import Document

@pytest.mark.asyncio
async def test_splitting_agent_with_ground_truth():
    """Test splitting agent against BK0005 ground truth data."""
    # Arrange
    agent = SplittingAgent()
    test_file = "data/docyardInput/BK0005_001.tif"

    # Act
    result = await agent.execute(test_file)

    # Assert
    assert result.is_success()
    assert result.confidence >= 0.95
    assert len(result.documents) > 0
```

### 3. Implementation Guidelines

- **Type Hints**: ALWAYS use type hints for all functions
- **Async/Await**: Use async for I/O operations (Mistral API calls, file I/O)
- **Pydantic**: Use Pydantic v2 for data validation
- **SOLID**: Follow SOLID principles (see solid-review skill)
- **Error Handling**: Proper try/except with specific exceptions

### 4. Test Requirements

- **Framework**: pytest with pytest-asyncio
- **Coverage**: Target 90%+ coverage
- **Mocking**: Mock Mistral API calls (use real data for validation)
- **Ground Truth**: Test against BK0005.json data
- **Edge Cases**: Test blank pages, multi-page docs, malformed input

### 5. Run Tests

```bash
# Run specific test file
poetry run pytest tests/test_splitting_agent.py -v

# Run with coverage
poetry run pytest --cov=src --cov-report=html

# Run only async tests
poetry run pytest -m asyncio
```

## Code Quality Checklist

- [ ] Tests written BEFORE implementation
- [ ] All tests passing
- [ ] Type hints on all functions
- [ ] Google-style docstrings
- [ ] No hardcoded values (use config)
- [ ] Error handling implemented
- [ ] Code formatted (black, ruff)
- [ ] 90%+ test coverage

## Example: Implementing a New Agent

### Step 1: Write Test

```python
# tests/agents/test_classification_agent.py
@pytest.mark.asyncio
async def test_classification_agent_invoices(mock_mistral_client):
    """Test classification of invoice documents."""
    agent = ClassificationAgent(client=mock_mistral_client)

    # Use ground truth data
    test_image = load_test_image("BK0005_001.tif")

    result = await agent.execute(test_image)

    assert result.category == "Rechnungen Allgemein"
    assert result.confidence >= 0.95
```

### Step 2: Run Test (Should Fail)

```bash
poetry run pytest tests/agents/test_classification_agent.py -v
# Expected: FAILED - ClassificationAgent not implemented
```

### Step 3: Implement Minimal Code

```python
# src/agents/document/classification_agent.py
from typing import Any
from src.core.agent import Agent
from src.models.document import ClassificationResult

class ClassificationAgent(Agent[bytes, ClassificationResult]):
    """Classifies documents into categories."""

    async def execute(self, input_data: bytes) -> ClassificationResult:
        # Minimal implementation to pass test
        response = await self.mistral_client.classify(input_data)
        return ClassificationResult(
            category=response.category,
            confidence=response.confidence
        )
```

### Step 4: Run Test (Should Pass)

```bash
poetry run pytest tests/agents/test_classification_agent.py -v
# Expected: PASSED
```

### Step 5: Refactor and Add More Tests

- Add edge case tests
- Improve error handling
- Add logging
- Optimize performance

## Anti-Patterns to Avoid

- ❌ Writing implementation before tests
- ❌ Skipping tests for "simple" code
- ❌ Mocking everything (use real data for validation)
- ❌ Not testing edge cases
- ❌ Hardcoding test data in test files
- ❌ Ignoring type hints
- ❌ Not running tests before committing

## Resources

- TDD Guide: `docs/TDD_IMPLEMENTATION_GUIDE.md`
- Architecture: `docs/ARCHITECTURE.md`
- Ground Truth: `data/lectureOutput/BK0005.json`
- Test Examples: `tests/` directory
