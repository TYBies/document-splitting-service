# GitHub Actions CI/CD Pipeline

This directory contains GitHub Actions workflows for automated testing,
security scanning, and code quality checks.

## Workflows

### 1. Security Scanning (`security.yml`)

Comprehensive security analysis on every PR and push to `develop` or `main` branches.

**Jobs:**

- **Secrets Detection**: Scans for hardcoded secrets using `detect-secrets`
- **Dependency Vulnerability Scan**: Checks for vulnerable dependencies using `pip-audit`
- **Python Security Analysis**: Static security analysis using `bandit`
- **Docker Image Security**: Scans Docker images for vulnerabilities using `trivy`
- **Dockerfile Linting**: Lints Dockerfile best practices using `hadolint`

**Triggers:**

- Pull requests to `develop` or `main`
- Push to `develop` or `main`
- Manual dispatch

### 2. Code Quality (`code-quality.yml`)

Ensures code quality standards across the codebase.

**Jobs:**

- **Pre-commit Checks**: Runs all pre-commit hooks
- **Ruff Linting**: Fast Python linting
- **Black Formatting**: Code style formatting checks
- **Type Checking**: Static type checking with `mypy`

**Triggers:**

- Pull requests to `develop` or `main`
- Push to `develop` or `main`
- Manual dispatch

### 3. Tests (`test.yml`)

Comprehensive test suite for unit, integration, and Docker tests.

**Jobs:**

- **Unit Tests**: Runs pytest with coverage on Python 3.11 and 3.12
- **Integration Tests**: End-to-end integration tests with LLM providers
- **Docker Build Test**: Validates Docker image builds and runs

**Triggers:**

- Pull requests to `develop` or `main`
- Push to `develop` or `main`
- Manual dispatch

### 4. Branch Protection (`branch-protection.yml`)

Enforces branch protection rules for the repository.

**Rules:**

- Only `develop` or `hotfix/*` branches can merge to `main`
- Feature branches must merge to `develop` first
- Enforces the workflow: `feature/* → develop → main`

**Triggers:**

- Pull requests to `main` only

## Branch Strategy

```text
feature/my-feature → develop → main
bugfix/my-fix     → develop → main
hotfix/urgent     → main (emergency only)
```

### Best Practices

1. **No Direct Push to Main**: All changes must go through PR review
2. **Feature Development**: Create feature branches from `develop`,
   merge back to `develop`
3. **Release Process**: Create PR from `develop` to `main` for releases
4. **Hotfixes**: Only critical production fixes should go directly to
   `main` via `hotfix/*` branches

## Required Secrets

Configure these secrets in repository settings:

- `MISTRAL_API_KEY`: API key for Mistral AI (optional, for integration tests)
- `CODECOV_TOKEN`: Codecov upload token (optional, for coverage reports)

## Status Badges

Add these to your main README.md:

```markdown
![Security Scanning](https://github.com/YOUR_USERNAME/document-splitting-service/workflows/Security%20Scanning/badge.svg)
![Code Quality](https://github.com/YOUR_USERNAME/document-splitting-service/workflows/Code%20Quality/badge.svg)
![Tests](https://github.com/YOUR_USERNAME/document-splitting-service/workflows/Tests/badge.svg)
```

## Local Testing

Run the same checks locally before pushing:

```bash
# Install pre-commit hooks
pre-commit install

# Run all pre-commit checks
pre-commit run --all-files

# Run tests
poetry run pytest tests/ -v --cov=src

# Security scan
detect-secrets scan --baseline .secrets.baseline
bandit -r src/

# Docker build test
docker build -t document-splitting-service:test .
```

## Troubleshooting

### Workflow Failures

1. **Secret Detection Fails**: Update `.secrets.baseline` with
   `detect-secrets scan --baseline .secrets.baseline`
2. **Pre-commit Fails Locally**: Run `pre-commit autoupdate` to update
   hook versions
3. **Docker Build Fails**: Check Dockerfile syntax and ensure all
   dependencies are available
4. **Integration Tests Fail**: Ensure `MISTRAL_API_KEY` secret is
   configured

### Branch Protection Issues

If a PR is blocked by branch protection:

- Feature branches should target `develop`, not `main`
- Only `develop` or `hotfix/*` branches can merge to `main`

## Contributing

All contributions must pass CI checks before merging:

- All tests pass
- No security vulnerabilities
- Code quality checks pass
- Pre-commit hooks pass
