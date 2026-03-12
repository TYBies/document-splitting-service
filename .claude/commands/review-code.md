# Review Code Command

Review code for SOLID principles, security, and best practices.

## Review Checklist

### SOLID Principles

- [ ] Single Responsibility: Each class has one job
- [ ] Open/Closed: Extensible without modification
- [ ] Liskov Substitution: Subclasses work as base class
- [ ] Interface Segregation: Minimal, focused interfaces
- [ ] Dependency Inversion: Depend on abstractions

### Code Quality

- [ ] Type hints on all functions
- [ ] Docstrings (Google style)
- [ ] Functions < 50 lines
- [ ] Clear variable names
- [ ] No hardcoded values
- [ ] Error handling present
- [ ] Logging where appropriate

### Security

- [ ] No secrets in code
- [ ] Input validation
- [ ] Output sanitization
- [ ] No SQL injection risks
- [ ] No command injection risks

### Testing

- [ ] Tests exist and pass
- [ ] Edge cases covered
- [ ] Mocks used appropriately
- [ ] Test coverage >80%

### Documentation

- [ ] README updated if needed
- [ ] Architecture docs updated
- [ ] Examples provided

## Output

Provide detailed feedback with:

- Issues found (severity: critical, high, medium, low)
- Specific locations (file:line)
- Suggested fixes
- Overall assessment
