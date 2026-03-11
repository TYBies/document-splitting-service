# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install
poetry install

# Run service
uvicorn document_splitting_service.api.app:app --reload --host 0.0.0.0 --port 8000

# Run batch processor
docker-compose --profile batch up batch-processor

# Tests
poetry run pytest tests/ -v                          # all tests
poetry run pytest tests/test_file.py::test_func -v   # single test
poetry run pytest tests/ -v -m integration           # integration only
poetry run pytest tests/ -v --cov=src --cov-report=term  # with coverage

# Linting & formatting
poetry run ruff check src/ tests/ --fix
poetry run black src/ tests/
poetry run mypy src/

# Pre-commit (runs all hooks: black, ruff, mypy, detect-secrets, hadolint, yamllint, markdownlint)
pre-commit run --all-files

# Security scans
poetry run bandit -r src/ -f txt

# Docker
docker build -t document-splitting-service:latest .
docker-compose up -d
```

## Architecture

Three-stage micro-agent pipeline — each agent has a single responsibility:

```
BoundaryDetectionAgent → RegisterDetectionAgent → DocumentAssemblyAgent
       (LLM)            (LLM + FREE strategies)         (logic only)
```

**Agents** (`agents/`) receive page images and delegate to **Strategies** (`strategies/`). Strategies use **Providers** (`providers/`) for LLM calls. The `ProviderFactory` registry creates providers by name. Storage is abstracted behind `FilesystemStrategy` protocol (`filesystem/`).

Canonical data types live in `core/types.py` — always import from there, not from `models/` (legacy).

### Register detection uses weighted combination

Strategies return independent confidence scores. The `RegisterDetectionAgent` combines them:

```
weighted_confidence = sum(confidence_i * weight_i) / sum(weight_i)
```

Default weights: dimension=2.0, edge_holes=0.5, ocr_sparsity=2.0. A page is a register when `weighted_confidence > 0.5`. Use `combination_method="weighted"` (never `"any"`).

### Special detection rules (definitive overrides)

- **Trennblatt keyword** in OCR text → automatic register (confidence 0.99)
- **Edge holes > 4 + OCR sparse** (≤5 words) → confidence 0.95 (definitive binder signal)
- **Wider-than-A4 + edge holes + content check** → confidence 0.90. Content check requires OCR sparse (≤5 words) OR colored paper with low foreground (≤5%)
- **Page 0000** = Deckblatt (cover page), excluded from register JSON output

### OCR sparsity strategy

- Two-tier foreground pre-filter with orientation-adaptive saturation guard (portrait=50, landscape=20)
- **Non-text content veto**: when OCR finds few words but foreground > 10%, page likely has handwriting/photos — confidence zeroed to prevent false positives

### Batch processor

Monitors input directories for `.lock` files → processes batch → writes JSON results → creates `.fertig` (success) or `.error` (failure) marker file.

### Performance

- **OMP_THREAD_LIMIT=1** set in Dockerfile and docker-compose.yml — limits Tesseract to 1 thread per call, allowing the thread pool (16 workers) to run concurrent OCR instances for ~6-7x speedup

## Configuration

`SplittingConfig` in `config.py` uses pydantic-settings — loads from `.env` + environment variables. See `.env.example` for all options. Key groups:

- `LLM_PROVIDER` — mistral-annotations (default), ollama (free/local)
- `STRATEGY_*_ENABLED` / `STRATEGY_*_THRESHOLD` — toggle and tune each strategy
- `FILESYSTEM_TYPE` — local or webdav
- `AGENT_*_ENABLED` — toggle pipeline stages

## Code conventions

- **Python 3.11+**, async-first (all detection methods are `async def`)
- **Black** (line-length=100) + **Ruff** for formatting/linting
- **asyncio_mode = "auto"** in pytest — no need for `@pytest.mark.asyncio` decorators
- Strategy classes: `{Name}BoundaryStrategy` / `{Name}RegisterStrategy`, implement the base ABC
- Error hierarchy rooted at `SplittingServiceException` in `core/errors.py` — use `ProviderError` for LLM failures, `StrategyError` for detection failures, `RetryableError` for transient issues
- Retry logic in `utils/retry_utils.py` — exponential backoff with jitter, classifies transient vs permanent errors
- Dependencies wired in `api/dependencies.py` with `@lru_cache` singletons

## Git workflow

- **Never PR to main** — always target `develop` as base branch
- Branch prefixes: `fix/`, `feature/`
- CI runs on PRs to develop/main: unit tests (Python 3.11 + 3.12), integration tests, Docker build, code quality, security scans
- All CI checks must pass before merge

## Testing

Shared fixtures in `tests/conftest.py`: `mock_config`, `mock_llm_provider`, `sample_image_bytes`, `sample_boundary_result`, `sample_register_result`, etc. Use `AsyncMock` for provider mocking. Ruff rules are relaxed for `tests/` and `archived/` directories.
