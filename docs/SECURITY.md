# Security Policy

## 🔒 Security Measures

This project implements multiple layers of security to ensure production-grade quality.

### Pre-Commit Hooks

All code must pass security checks before commit:

```bash
# Install pre-commit hooks
poetry run pre-commit install

# Run manually on all files
poetry run pre-commit run --all-files
```

### Security Tools

1. **Bandit** - Python security linter
   - Detects common security issues
   - Checks for SQL injection, hardcoded passwords, etc.
   - Run: `poetry run bandit -r src/`

2. **Safety** - Dependency vulnerability scanner
   - Checks for known security vulnerabilities in dependencies
   - Run: `poetry run safety check`

3. **Ruff Security Rules** - Built-in security linting
   - S-prefixed rules from Bandit
   - Automatically run with `poetry run ruff check src/`

4. **Detect-Secrets** - Prevents secrets in code
   - Scans for API keys, passwords, tokens
   - Baseline: `.secrets.baseline`

### Security Best Practices

#### API Keys

❌ **NEVER** commit API keys to git:

```python
# BAD
api_key = "sk-1234567890abcdef"  # NEVER DO THIS!  # pragma: allowlist secret
```

✅ **ALWAYS** use environment variables:

```python
# GOOD
from pydantic_settings import BaseSettings

class Config(BaseSettings):
    mistral_api_key: str  # Loaded from .env
```

#### Input Validation

✅ All inputs validated with Pydantic:

```python
from pydantic import BaseModel, Field

class ImageInput(BaseModel):
    image_base64: str = Field(..., min_length=1)
    # Automatic validation!
```

#### SQL Injection Prevention

✅ Using SQLAlchemy ORM (when database added):

```python
# GOOD - Parameterized queries
result = session.query(Document).filter(Document.id == doc_id).first()

# BAD - String concatenation
# query = f"SELECT * FROM documents WHERE id = {doc_id}"  # NEVER!
```

#### Secrets in Docker

❌ **NEVER** bake secrets into Docker images:

```dockerfile
# BAD
ENV MISTRAL_API_KEY=sk-1234567890  # NEVER!
```

✅ **ALWAYS** pass secrets at runtime:

```bash
# GOOD
docker run -e MISTRAL_API_KEY=${MISTRAL_API_KEY} ...
```

Or use Docker secrets:

```yaml
# docker-compose.yml
services:
  api:
    secrets:
      - mistral_api_key

secrets:
  mistral_api_key:
    file: ./secrets/mistral_api_key.txt
```

### GDPR Compliance

This service is GDPR-compliant:

1. **Data Minimization**: Only processes necessary data
2. **Purpose Limitation**: Data used only for document splitting
3. **Storage Limitation**: No persistent storage of user data
4. **Right to Erasure**: All data in-memory, deleted after processing
5. **Data Sovereignty**: Mistral AI is EU-based, no US CLOUD Act

### Dependency Security

Keep dependencies updated:

```bash
# Check for vulnerabilities
poetry run safety check

# Update dependencies
poetry update

# Update pre-commit hooks
pre-commit autoupdate
```

### Security Checklist for Production

Before deploying to production:

- [ ] All API keys in environment variables
- [ ] No secrets in git history
- [ ] Pre-commit hooks installed
- [ ] All security tools passing
- [ ] Dependencies scanned for vulnerabilities
- [ ] Docker secrets configured
- [ ] TLS/HTTPS enabled
- [ ] Rate limiting configured
- [ ] Input validation on all endpoints
- [ ] Logging excludes sensitive data
- [ ] Error messages don't leak information
- [ ] File upload size limits enforced
- [ ] CORS properly configured

### Reporting Security Issues

**DO NOT** create public GitHub issues for security vulnerabilities.

Instead:

1. Email: [security contact email]
2. Include:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

We will respond within 48 hours and provide updates every 72 hours until resolved.

### Security Headers

When running as a service, FastAPI includes these security headers:

```python
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*.example.com"])
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://example.com"],  # Specific domains only!
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
```

### Audit Log

Security-relevant events are logged:

- Authentication attempts
- API key usage
- Rate limit violations
- Input validation failures
- Errors and exceptions

### Security Updates

This document is reviewed and updated:

- With each major release
- When new threats are identified
- When security tools are added/updated
- At least quarterly

---

**Last Updated**: 2026-02-06
**Next Review**: 2026-05-06
**Security Contact**: [To be configured]
