---
name: solid-review
description: Review Python code for SOLID principles, type hints, async patterns, GDPR compliance, and security. Use before committing code, during refactoring, or when reviewing pull requests.
---

# SOLID Code Review for Smart Automation

## When to Use This Skill

- Before committing code
- During code refactoring
- Reviewing pull requests
- Ensuring production readiness
- GDPR compliance validation

## SOLID Principles Checklist

### 1. Single Responsibility Principle (SRP)

**Rule**: Each class should have ONE reason to change.

✅ **Good Example:**

```python
class SplittingAgent:
    """Only responsible for splitting documents."""
    async def execute(self, input_data: bytes) -> SplitResult:
        return await self._split_document(input_data)

class ClassificationAgent:
    """Only responsible for classifying documents."""
    async def execute(self, input_data: Document) -> ClassificationResult:
        return await self._classify_document(input_data)
```

❌ **Bad Example:**

```python
class DocumentAgent:
    """Does everything - splitting, classification, extraction."""
    async def process(self, data):
        split = self.split(data)
        classified = self.classify(split)
        extracted = self.extract(classified)
        return extracted
```

**Review Questions:**

- [ ] Does this class have more than one reason to change?
- [ ] Can I describe the class in one sentence without using "and"?
- [ ] Would changes to different features require modifying this class?

### 2. Open/Closed Principle (OCP)

**Rule**: Open for extension, closed for modification.

✅ **Good Example:**

```python
class ExtractionStrategy(ABC):
    """Base strategy - extend without modifying."""
    @abstractmethod
    async def extract(self, document: Document) -> Dict[str, Any]:
        pass

class InvoiceExtractionStrategy(ExtractionStrategy):
    """Extend for new document types."""
    async def extract(self, document: Document) -> Dict[str, Any]:
        # Invoice-specific extraction
        pass
```

❌ **Bad Example:**

```python
class ExtractionAgent:
    async def extract(self, document: Document):
        if document.type == "invoice":
            # Extract invoice fields
        elif document.type == "bank_statement":
            # Extract bank fields
        # Adding new types requires modifying this class
```

**Review Questions:**

- [ ] Can I add new functionality without modifying existing code?
- [ ] Am I using inheritance/composition instead of conditionals?
- [ ] Are extension points clearly defined (abstract methods)?

### 3. Liskov Substitution Principle (LSP)

**Rule**: Subtypes must be substitutable for their base types.

✅ **Good Example:**

```python
class Agent(ABC, Generic[TInput, TOutput]):
    async def run(self, input_data: TInput) -> AgentResult[TOutput]:
        # All subclasses can be used interchangeably
        result = await self.execute(input_data)
        return AgentResult(data=result)

class SplittingAgent(Agent[bytes, List[Document]]):
    async def execute(self, input_data: bytes) -> List[Document]:
        # Compatible with base class contract
        return await self._split(input_data)
```

❌ **Bad Example:**

```python
class Agent:
    async def run(self, input_data) -> AgentResult:
        pass

class BrokenAgent(Agent):
    async def run(self, input_data, extra_param):  # Changed signature!
        pass  # Cannot substitute for Agent
```

**Review Questions:**

- [ ] Do subclasses maintain the same method signatures?
- [ ] Do subclasses preserve expected behavior?
- [ ] Can I swap subclasses without breaking the code?

### 4. Interface Segregation Principle (ISP)

**Rule**: No client should depend on methods it doesn't use.

✅ **Good Example:**

```python
class Executable(Protocol):
    async def execute(self, input_data: Any) -> Any: ...

class Validatable(Protocol):
    async def validate(self, data: Any) -> bool: ...

class SplittingAgent(Executable, Validatable):
    # Only implements what it needs
    pass
```

❌ **Bad Example:**

```python
class Agent(ABC):
    @abstractmethod
    async def execute(self): pass

    @abstractmethod
    async def validate(self): pass

    @abstractmethod
    async def transform(self): pass

    # Forces all agents to implement all methods even if not needed
```

**Review Questions:**

- [ ] Are interfaces focused and minimal?
- [ ] Do clients only depend on methods they use?
- [ ] Can I split large interfaces into smaller ones?

### 5. Dependency Inversion Principle (DIP)

**Rule**: Depend on abstractions, not concretions.

✅ **Good Example:**

```python
from abc import ABC, abstractmethod

class AIClient(ABC):
    """Abstract interface."""
    @abstractmethod
    async def generate(self, prompt: str) -> str:
        pass

class ClassificationAgent:
    def __init__(self, client: AIClient):  # Depends on abstraction
        self.client = client

class MistralClient(AIClient):
    """Concrete implementation."""
    async def generate(self, prompt: str) -> str:
        # Mistral-specific implementation
        pass
```

❌ **Bad Example:**

```python
from mistralai import Mistral

class ClassificationAgent:
    def __init__(self):
        self.client = Mistral(api_key="...")  # Depends on concrete class
```

**Review Questions:**

- [ ] Am I injecting dependencies instead of creating them?
- [ ] Do I depend on interfaces/protocols instead of concrete classes?
- [ ] Can I easily swap implementations (e.g., for testing)?

## Python Code Quality Checklist

### Type Hints

```python
# ✅ Good: Comprehensive type hints
from typing import List, Dict, Any, Optional
async def process_documents(
    documents: List[Document],
    config: Optional[Dict[str, Any]] = None
) -> ProcessingResult:
    pass

# ❌ Bad: No type hints
async def process_documents(documents, config=None):
    pass
```

**Review Questions:**

- [ ] All function parameters have type hints?
- [ ] All function return types specified?
- [ ] Complex types use typing module (List, Dict, Optional, etc.)?
- [ ] Generic types properly parameterized (List[str], not just List)?

### Async/Await Patterns

```python
# ✅ Good: Async for I/O operations
async def classify_document(self, document: Document) -> str:
    response = await self.mistral_client.classify(document.content)
    return response.category

# ❌ Bad: Blocking I/O in async function
async def classify_document(self, document: Document) -> str:
    response = requests.post(url, data=document.content)  # Blocking!
    return response.json()["category"]
```

**Review Questions:**

- [ ] All I/O operations use async/await?
- [ ] No blocking calls in async functions?
- [ ] Using async HTTP client (httpx, aiohttp)?
- [ ] Database operations are async (if applicable)?

### Pydantic Models (v2)

```python
# ✅ Good: Pydantic v2 with validators
from pydantic import BaseModel, Field, field_validator

class Document(BaseModel):
    id: str = Field(..., description="Unique document ID")
    category: str = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)

    @field_validator('category')
    @classmethod
    def validate_category(cls, v: str) -> str:
        allowed = ["invoice", "bank_statement", ...]
        if v not in allowed:
            raise ValueError(f"Invalid category: {v}")
        return v
```

**Review Questions:**

- [ ] Using Pydantic v2 (not v1)?
- [ ] Field constraints defined (min_length, ge, le)?
- [ ] Custom validators for complex rules?
- [ ] Descriptions provided for fields?

### Docstrings (Google Style)

```python
def process_tiff(file_path: str, config: Config) -> List[Document]:
    """
    Process a TIFF file and split into individual documents.

    Args:
        file_path: Absolute path to TIFF file
        config: Processing configuration

    Returns:
        List of extracted documents

    Raises:
        FileNotFoundError: If TIFF file doesn't exist
        InvalidFormatError: If file is not a valid TIFF

    Example:
        >>> docs = process_tiff("/path/to/scan.tif", config)
        >>> assert len(docs) > 0
    """
    pass
```

**Review Questions:**

- [ ] All public methods have docstrings?
- [ ] Args, Returns, Raises sections included?
- [ ] Examples provided for complex functions?
- [ ] Google-style format followed?

## Security Checklist

### Secrets Management

```python
# ✅ Good: Environment variables
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    mistral_api_key: str

    class Config:
        env_file = ".env"

# ❌ Bad: Hardcoded secrets
API_KEY = "sk-abc123..."
```

**Review Questions:**

- [ ] No secrets in code?
- [ ] Using environment variables (.env)?
- [ ] .env in .gitignore?
- [ ] Secrets loaded via pydantic-settings?

### Input Validation

```python
# ✅ Good: Validate all inputs
from pydantic import BaseModel, field_validator

class DocumentInput(BaseModel):
    file_path: str

    @field_validator('file_path')
    @classmethod
    def validate_path(cls, v: str) -> str:
        if not v.endswith(('.tif', '.tiff')):
            raise ValueError("Only TIFF files allowed")
        if '..' in v:  # Prevent path traversal
            raise ValueError("Invalid path")
        return v

# ❌ Bad: No validation
def process(file_path: str):
    with open(file_path) as f:  # Vulnerable to path traversal!
        pass
```

**Review Questions:**

- [ ] All user inputs validated?
- [ ] Path traversal attacks prevented?
- [ ] File type validation implemented?
- [ ] Size limits enforced?

### SQL Injection Prevention

```python
# ✅ Good: Parameterized queries (when using DB)
from sqlalchemy import text

async def get_document(doc_id: str):
    query = text("SELECT * FROM documents WHERE id = :doc_id")
    result = await db.execute(query, {"doc_id": doc_id})

# ❌ Bad: String concatenation
async def get_document(doc_id: str):
    query = f"SELECT * FROM documents WHERE id = '{doc_id}'"  # SQL injection!
    result = await db.execute(query)
```

**Review Questions:**

- [ ] Using parameterized queries?
- [ ] No string concatenation for SQL?
- [ ] ORM used correctly (SQLAlchemy)?

## GDPR Compliance Checklist

### Data Sovereignty

```python
# ✅ Good: EU-hosted Mistral AI
from mistralai import Mistral

client = Mistral(api_key=settings.mistral_api_key)
# Data stays in EU

# ❌ Bad: US-based OpenAI (violates Smart-Store requirements)
from openai import OpenAI
client = OpenAI(api_key=settings.openai_key)
# Data subject to US CLOUD Act
```

**Review Questions:**

- [ ] Using Mistral AI (not OpenAI, Anthropic, etc.)?
- [ ] All data processing in EU?
- [ ] No data sent to US-based services?

### Data Retention

```python
# ✅ Good: Configurable retention
class DataRetentionPolicy(BaseModel):
    retention_days: int = 90

    async def cleanup_old_documents(self):
        cutoff = datetime.now() - timedelta(days=self.retention_days)
        await db.delete_where(created_at < cutoff)
```

**Review Questions:**

- [ ] Retention policy defined?
- [ ] Automated cleanup implemented?
- [ ] Right to delete supported (GDPR Article 17)?

## Testing Checklist

### Test Coverage

```python
# ✅ Good: Comprehensive tests
@pytest.mark.asyncio
async def test_classification_agent():
    """Test classification with mocked client."""
    mock_client = Mock()
    agent = ClassificationAgent(client=mock_client)

    result = await agent.execute(test_document)

    assert result.category == "invoice"
    assert result.confidence >= 0.95
    mock_client.classify.assert_called_once()
```

**Review Questions:**

- [ ] Tests written BEFORE implementation (TDD)?
- [ ] 90%+ code coverage?
- [ ] Edge cases tested?
- [ ] Error handling tested?
- [ ] Integration tests with ground truth data?

## Code Formatting

### Black + Ruff

```bash
# Run before committing
poetry run black src/ --line-length 100
poetry run ruff check src/ --fix
poetry run mypy src/
```

**Review Questions:**

- [ ] Code formatted with Black (line length 100)?
- [ ] Ruff linting passed?
- [ ] MyPy type checking passed?
- [ ] No linting warnings ignored without justification?

## Pre-Commit Checklist

- [ ] **SOLID**: All principles followed
- [ ] **Type Hints**: All functions annotated
- [ ] **Async**: I/O operations use async/await
- [ ] **Pydantic**: Models use Pydantic v2
- [ ] **Docstrings**: Google-style docstrings
- [ ] **Security**: No secrets, input validation, parameterized queries
- [ ] **GDPR**: EU data sovereignty maintained
- [ ] **Tests**: TDD followed, 90%+ coverage
- [ ] **Formatting**: Black + Ruff + MyPy passed
- [ ] **No Hardcoding**: Config files used

## Resources

- SOLID Principles: `docs/ARCHITECTURE.md`
- Code Examples: `src/` directory
- Test Examples: `tests/` directory
- Python Style Guide: PEP 8, Google Python Style Guide
