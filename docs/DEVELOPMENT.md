# Development Guide

## 🛠️ Setup

### Prerequisites

- Python 3.11+
- Poetry 1.7+
- Git

### Initial Setup

```bash
# Clone repository
git clone <repo-url>
cd document-splitting-service

# Install dependencies
poetry install

# Install pre-commit hooks
poetry run pre-commit install

# Copy environment template
cp .env.example .env
# Edit .env with your API keys
```

## 🧪 Testing

### Run Tests

```bash
# Run all tests
poetry run pytest

# Run with coverage
poetry run pytest --cov=src --cov-report=html

# Run specific test file
poetry run pytest tests/providers/test_factory.py

# Run specific test
poetry run pytest tests/providers/test_factory.py::TestProviderFactory::test_create_provider

# View coverage report
open htmlcov/index.html
```

### Test-Driven Development (TDD)

This project follows TDD:

1. **Write test first**:

```python
def test_new_feature():
    result = new_feature()
    assert result == expected
```

2. **Watch it fail**: `poetry run pytest`

3. **Implement feature**:

```python
def new_feature():
    return expected
```

4. **Watch it pass**: `poetry run pytest`

5. **Refactor** if needed

## 🎨 Code Quality

### Formatting

```bash
# Format code with black
poetry run black src/ tests/

# Sort imports with ruff
poetry run ruff check --fix src/ tests/
```

### Linting

```bash
# Run ruff linter
poetry run ruff check src/ tests/

# Auto-fix issues
poetry run ruff check --fix src/ tests/
```

### Type Checking

```bash
# Run mypy
poetry run mypy src/

# Check specific file
poetry run mypy src/document_splitting_service/providers/factory.py
```

### Security Scanning

```bash
# Run bandit (security linter)
poetry run bandit -r src/

# Check dependency vulnerabilities
poetry run safety check

# Scan for secrets
poetry run detect-secrets scan
```

### Pre-Commit Hooks

Run all checks automatically before commit:

```bash
# Runs on git commit automatically
git commit -m "feat: add new feature"

# Run manually on all files
poetry run pre-commit run --all-files

# Run specific hook
poetry run pre-commit run bandit --all-files

# Skip hooks (emergency only!)
git commit --no-verify -m "emergency fix"
```

## 📦 Building

### Build Package

```bash
# Build wheel and source distribution
poetry build

# Output: dist/document_splitting_service-0.1.0.tar.gz
#         dist/document_splitting_service-0.1.0-py3-none-any.whl
```

### Build Docker Image

```bash
# Build image
docker build -t document-splitting-service:latest .

# Run container
docker run -p 8000:8000 \
  -e MISTRAL_API_KEY=${MISTRAL_API_KEY} \
  document-splitting-service:latest
```

## 🔄 Workflow

### Feature Development

1. **Create branch**:

```bash
git checkout -b feature/my-feature
```

2. **Write tests** (TDD):

```python
# tests/test_my_feature.py
def test_my_feature():
    assert my_feature() == expected
```

3. **Implement feature**:

```python
# src/document_splitting_service/my_feature.py
def my_feature():
    return expected
```

4. **Run quality checks**:

```bash
poetry run pytest                  # Tests
poetry run ruff check --fix src/   # Linting
poetry run black src/              # Formatting
poetry run mypy src/               # Type checking
poetry run bandit -r src/          # Security
```

5. **Commit** (pre-commit runs automatically):

```bash
git add .
git commit -m "feat: add my feature"
```

6. **Push and create PR**:

```bash
git push origin feature/my-feature
# Create pull request on GitHub
```

### Commit Message Format

Follow Conventional Commits:

```bash
feat: add new provider for OpenAI
fix: resolve type error in factory
docs: update README with examples
test: add tests for registry pattern
refactor: improve provider creation logic
perf: optimize image processing
ci: update GitHub Actions workflow
```

## 🐛 Debugging

### Debug with pytest

```bash
# Run with verbose output
poetry run pytest -v

# Run with print statements visible
poetry run pytest -s

# Stop on first failure
poetry run pytest -x

# Debug with pdb
poetry run pytest --pdb
```

### Debug with VSCode

Add to `.vscode/launch.json`:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Python: Current File",
      "type": "debugpy",
      "request": "launch",
      "program": "${file}",
      "console": "integratedTerminal",
      "justMyCode": false
    },
    {
      "name": "Python: Pytest Current File",
      "type": "debugpy",
      "request": "launch",
      "module": "pytest",
      "args": ["${file}", "-v", "-s"],
      "console": "integratedTerminal",
      "justMyCode": false
    }
  ]
}
```

## 📊 Code Coverage

Target: **≥90% coverage**

```bash
# Generate coverage report
poetry run pytest --cov=src --cov-report=html --cov-report=term

# View in browser
open htmlcov/index.html

# Check coverage threshold
poetry run pytest --cov=src --cov-fail-under=90
```

## 🚀 Release Process

1. **Update version**:

```bash
poetry version patch  # 0.1.0 -> 0.1.1
poetry version minor  # 0.1.0 -> 0.2.0
poetry version major  # 0.1.0 -> 1.0.0
```

2. **Update CHANGELOG.md**

3. **Create tag**:

```bash
git tag -a v0.1.0 -m "Release v0.1.0"
git push origin v0.1.0
```

4. **Build and publish**:

```bash
poetry build
poetry publish  # Requires PyPI credentials
```

## 🔧 Troubleshooting

### Pre-commit hooks failing

```bash
# Update hooks
poetry run pre-commit autoupdate

# Clean and reinstall
poetry run pre-commit clean
poetry run pre-commit install
```

### Dependency conflicts

```bash
# Update lock file
poetry lock --no-update

# Clear cache
poetry cache clear --all .

# Reinstall
rm -rf .venv
poetry install
```

### Type errors

```bash
# Install missing stubs
poetry add --group dev types-<package>

# Check mypy configuration
poetry run mypy --show-error-codes src/
```

## 📚 Resources

- [Poetry Documentation](https://python-poetry.org/docs/)
- [Ruff Rules](https://docs.astral.sh/ruff/rules/)
- [Bandit Checks](https://bandit.readthedocs.io/)
- [Pytest Documentation](https://docs.pytest.org/)
- [Pre-commit Hooks](https://pre-commit.com/)

---

**Need help?** Open an issue or check the docs!
