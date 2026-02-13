---
name: security-review
description: 
  Automated security review checklist. Use when modifying authentication, authorization, input handling, database queries, file uploads, API endpoints, or any code that handles user input or sensitive data. Also use when someone asks for a "security review" or "security audit."
---

## Security Review Checklist

When this skill is invoked, systematically check the code against every item below.
Report findings grouped by severity (CRITICAL > HIGH > MEDIUM > LOW).
If a category has no findings, skip it silently.

### Input Validation
- [ ] All user inputs are validated server-side (not just client-side)
- [ ] Input length limits are enforced
- [ ] Input types are checked and coerced properly
- [ ] File uploads validate type, size, and content (not just extension)
- [ ] No regex patterns vulnerable to ReDoS

### Injection Prevention
- [ ] SQL uses parameterized queries (no string concatenation)
- [ ] HTML output is properly escaped (XSS prevention)
- [ ] Shell commands don't include user input (or are properly escaped)
- [ ] File paths are validated against traversal (../)
- [ ] Template engines have auto-escaping enabled
- [ ] NoSQL queries use safe operators (no $where with user input)

### Authentication
- [ ] Passwords hashed with bcrypt/argon2 (cost factor ≥ 10)
- [ ] Session tokens are cryptographically random
- [ ] JWT has expiration, proper algorithm, and strong secret
- [ ] No sensitive data stored in JWT payload
- [ ] Rate limiting on login/signup/password reset endpoints
- [ ] Account enumeration prevented (same response for valid/invalid emails)

### Authorization
- [ ] Every endpoint checks permissions (not just the UI)
- [ ] No IDOR vulnerabilities (object-level authorization)
- [ ] Admin functions require admin role server-side
- [ ] Resource ownership verified before access/modification
- [ ] API keys have minimum necessary permissions

### Data Protection
- [ ] No secrets in source code, config files, or comments
- [ ] Sensitive data not logged (passwords, tokens, PII, credit cards)
- [ ] Sensitive data not in URL query parameters
- [ ] Error responses don't leak internal details (stack traces, SQL)
- [ ] HTTPS enforced (HSTS header set)
- [ ] Security headers present (CSP, X-Frame-Options, X-Content-Type-Options)
- [ ] CORS configured to minimum necessary origins

### Dependencies
- [ ] No known CVEs in dependencies (run npm audit / pip audit / etc.)
- [ ] Dependencies pinned to specific versions
- [ ] No unnecessary dependencies

### Output Format

For each finding:
```
**[SEVERITY]** — Category
File: `path:line` — Description of the issue and how to fix it.
```