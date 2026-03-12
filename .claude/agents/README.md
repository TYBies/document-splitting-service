# Security-Critical AI Coding Workflow

## Overview

This directory contains specialized security agents that enforce a **security-critical AI coding workflow**. These agents work together to detect vulnerabilities, prevent security incidents, and ensure GDPR compliance throughout the development lifecycle.

---

## Security Philosophy

**Assume adversarial context**: All code, even AI-generated code, is potentially malicious until proven safe.

**Defense in depth**: Multiple layers of security checks at different stages:

- Pre-commit: Block secrets and PII before entering git
- PR review: Comprehensive security audit before merge
- Weekly: Dependency and supply chain monitoring
- Production: Real-time threat detection

**Zero trust**: Never trust comments, variable names, or "safe" labels - verify the actual code behavior.

---

## Security Agents

### 1. [Diff Auditor](01_diff-auditor.md) - Comprehensive Code Security Review

**Role**: Pre-merge security gate (PR → test, test → main)

**What it does**:

- Analyzes all code changes for security vulnerabilities
- Applies 16-category security analysis
- Detects hidden side effects, privilege escalation, data exfiltration
- Identifies refactor camouflage and backdoor attempts

**When it runs**:

- On every PR to `test` branch
- On every PR to `main` branch
- On-demand for suspicious commits

**Integration**:

```yaml
# .github/workflows/security-audit.yml
on:
  pull_request:
    branches: [test, main]
jobs:
  security-audit:
    runs-on: ubuntu-latest
    steps:
      - name: Run Diff Auditor
        run: claude-code agent run diff-auditor --pr ${{ github.event.pull_request.number }}
```

---

### 2. [Secrets Scanner](02_secrets-scanner.md) - Credential Protection

**Role**: Pre-commit blocking gate (prevents secrets in git)

**What it does**:

- Detects API keys, passwords, tokens, private keys
- Blocks commits containing hardcoded credentials
- Scans for .env files, connection strings, JWT tokens
- Provides remediation guidance

**When it runs**:

- Pre-commit hook (every `git commit`)
- CI/CD on every push
- Historical scans for leaked secrets

**Integration**:

```bash
# .git/hooks/pre-commit
claude-code agent run secrets-scanner --staged
```

---

### 3. [PII Detector](03_pii-detector.md) - GDPR Compliance

**Role**: Pre-commit blocking gate (prevents PII in git)

**What it does**:

- Detects personally identifiable information (names, emails, addresses)
- Blocks GDPR violations (Articles 5, 17, 32)
- Scans for German tax IDs, phone numbers, IBANs
- Enforces data minimization and pseudonymization

**When it runs**:

- Pre-commit hook (every `git commit`)
- CI/CD on every push
- GDPR compliance audits

**Integration**:

```bash
# .git/hooks/pre-commit
claude-code agent run pii-detector --staged
```

---

### 4. [Supply Chain Auditor](04_supply-chain-auditor.md) - Dependency Security

**Role**: Weekly monitoring + dependency change review

**What it does**:

- Scans for malicious packages (typosquatting, compromised maintainers)
- Detects known CVEs in dependencies
- Verifies package hashes and sources
- Monitors for supply chain attacks

**When it runs**:

- Weekly scheduled scan (every Monday)
- When pyproject.toml or poetry.lock changes
- On security advisories (CVE notifications)

**Integration**:

```bash
# Weekly cron job
0 9 * * 1 claude-code agent run supply-chain-auditor --weekly-report
```

---

### 5. [Runtime Security](05_runtime-security.md) - Production Monitoring

**Role**: Real-time threat detection in production

**What it does**:

- Monitors for active attacks (brute force, SQL injection, DoS)
- Detects data exfiltration and cross-tenant access
- Tracks authentication anomalies and suspicious behavior
- Provides incident response playbooks

**When it runs**:

- 24/7 continuous monitoring
- Real-time alerts on suspicious activity
- Incident response when threats detected

**Integration**:

```yaml
# Prometheus alerting rules
- alert: BruteForceAttack
  expr: rate(auth_failures_total[5m]) > 10
  for: 5m
  annotations:
    summary: "Invoke Runtime Security Agent"
```

---

## Security Workflow Integration

### Development Lifecycle

```
┌─────────────────────────────────────────────────────────────┐
│ 1. DEVELOPMENT (Local)                                      │
│    Developer writes code                                    │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ├─> git add .
                 │
    ┌────────────▼────────────────────────────────────────────┐
    │ 2. PRE-COMMIT HOOKS (BLOCKING)                          │
    │    ✓ Secrets Scanner: Detect hardcoded API keys        │
    │    ✓ PII Detector: Detect customer data                │
    │    ✓ Linters: black, ruff, mypy                        │
    └────────────┬────────────────────────────────────────────┘
                 │ All checks pass
                 ├─> git commit -m "feat: add feature"
                 │
    ┌────────────▼────────────────────────────────────────────┐
    │ 3. PUSH TO FEATURE BRANCH                               │
    │    git push origin feature/new-feature                  │
    └────────────┬────────────────────────────────────────────┘
                 │
                 ├─> Open PR: feature/new-feature → test
                 │
    ┌────────────▼────────────────────────────────────────────┐
    │ 4. PR TO TEST BRANCH (Security Gate #1)                │
    │    ✓ Diff Auditor: 16-category security analysis       │
    │    ✓ Supply Chain Auditor: Check dependency changes    │
    │    ✓ CI/CD: Run all tests                              │
    │    ✓ Code review: Human approval                       │
    └────────────┬────────────────────────────────────────────┘
                 │ All checks pass
                 ├─> Merge to test
                 │
    ┌────────────▼────────────────────────────────────────────┐
    │ 5. TEST ENVIRONMENT                                     │
    │    Run full integration tests on test data             │
    │    Manual QA testing                                    │
    └────────────┬────────────────────────────────────────────┘
                 │ Tests pass
                 ├─> Open PR: test → main
                 │
    ┌────────────▼────────────────────────────────────────────┐
    │ 6. PR TO MAIN BRANCH (Security Gate #2)                │
    │    ✓ Diff Auditor: Re-audit changes                    │
    │    ✓ Supply Chain Auditor: Final dependency check      │
    │    ✓ Security review: Senior approval                  │
    └────────────┬────────────────────────────────────────────┘
                 │ All checks pass
                 ├─> Merge to main
                 │
    ┌────────────▼────────────────────────────────────────────┐
    │ 7. PRODUCTION DEPLOYMENT (Manual Trigger)               │
    │    Deploy main to production environment               │
    └────────────┬────────────────────────────────────────────┘
                 │
    ┌────────────▼────────────────────────────────────────────┐
    │ 8. PRODUCTION MONITORING                                │
    │    ✓ Runtime Security: 24/7 threat detection           │
    │    ✓ Performance monitoring                            │
    │    ✓ GDPR compliance tracking                          │
    └─────────────────────────────────────────────────────────┘
```

---

## 16 Security Categories (Diff Auditor)

Based on senior developer's security checklist:

1. **Hidden Side Effects** - Functions doing more than name suggests
2. **Supply Chain & Dependency Risk** - Malicious packages, unpinned versions
3. **Secrets Leakage** - Hardcoded API keys, passwords in code
4. **Privilege Escalation** - Authorization checks removed or bypassed
5. **Unsafe Execution Primitives** - `eval()`, `exec()`, SQL injection
6. **Unsafe Deserialization** - `pickle.loads()`, YAML RCE
7. **Data Exfiltration** - PII in logs, unauthorized external requests
8. **Refactor Camouflage** - Logic changes disguised as refactoring
9. **Incomplete/False Testing** - Tests that always pass, mocked security
10. **Non-Reproducible Builds** - Randomness, network fetches during build
11. **Configuration Abuse** - Debug modes, feature flags bypassing security
12. **Observability Gaps** - Missing audit logs, swallowed security exceptions
13. **Concurrency Traps** - Race conditions, TOCTOU vulnerabilities
14. **Security Regression** - "Temporary" debug code weakening security
15. **Prompt Injection** - User input in LLM prompts, jailbreak attempts
16. **Accountability Failure** - Anonymous commits, bypassed CI/CD

---

## Pre-Commit Hook Setup

### Installation

```bash
# 1. Install pre-commit framework
pip install pre-commit

# 2. Create .pre-commit-config.yaml (see below)
cat > .pre-commit-config.yaml << 'EOF'
repos:
  # Security agents
  - repo: local
    hooks:
      - id: secrets-scanner
        name: Secrets Scanner (Claude Agent)
        entry: claude-code agent run secrets-scanner
        language: system
        stages: [commit]
        pass_filenames: true

      - id: pii-detector
        name: PII Detector (Claude Agent)
        entry: claude-code agent run pii-detector
        language: system
        stages: [commit]
        pass_filenames: true

  # Code quality
  - repo: https://github.com/psf/black
    rev: 23.12.1
    hooks:
      - id: black
        args: [--line-length=100]

  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.1.9
    hooks:
      - id: ruff
        args: [--fix]

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.8.0
    hooks:
      - id: mypy
        additional_dependencies: [types-all]
EOF

# 3. Install pre-commit hooks
pre-commit install

# 4. Test hooks
pre-commit run --all-files
```

---

### .pre-commit-config.yaml

```yaml
# Security-Critical Pre-Commit Configuration

repos:
  # ============================================
  # SECURITY AGENTS (BLOCKING)
  # ============================================

  - repo: local
    hooks:
      # Secrets Scanner - BLOCK hardcoded credentials
      - id: secrets-scanner
        name: 🔐 Secrets Scanner (CRITICAL)
        entry: claude-code agent run secrets-scanner
        language: system
        stages: [commit]
        pass_filenames: true
        verbose: true

      # PII Detector - BLOCK GDPR violations
      - id: pii-detector
        name: 🛡️ PII Detector (GDPR Compliance)
        entry: claude-code agent run pii-detector
        language: system
        stages: [commit]
        pass_filenames: true
        verbose: true

  # ============================================
  # THIRD-PARTY SECURITY TOOLS
  # ============================================

  - repo: https://github.com/Yelp/detect-secrets
    rev: v1.4.0
    hooks:
      - id: detect-secrets
        name: 🔍 Detect Secrets (Yelp)
        args: ['--baseline', '.secrets.baseline']

  - repo: https://github.com/trufflesecurity/trufflehog
    rev: v3.63.0
    hooks:
      - id: trufflehog
        name: 🐷 TruffleHog (Git Secrets)
        entry: bash -c 'trufflehog git file://. --only-verified'

  # ============================================
  # CODE QUALITY
  # ============================================

  - repo: https://github.com/psf/black
    rev: 23.12.1
    hooks:
      - id: black
        name: ⚫ Black (Code Formatter)
        args: [--line-length=100]

  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.1.9
    hooks:
      - id: ruff
        name: ⚡ Ruff (Linter)
        args: [--fix]

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.8.0
    hooks:
      - id: mypy
        name: 🔬 MyPy (Type Checker)
        additional_dependencies: [types-all]

  # ============================================
  # GENERAL CHECKS
  # ============================================

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.5.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
        args: ['--maxkb=1000']
      - id: check-merge-conflict
      - id: detect-private-key  # Extra private key detection
```

---

## GitHub Actions Workflows

### .github/workflows/security-audit.yml

```yaml
name: Security Audit

on:
  pull_request:
    branches: [test, main]
  push:
    branches: [test, main]

jobs:
  # ============================================
  # DIFF AUDITOR (PR Security Review)
  # ============================================
  diff-audit:
    name: Diff Auditor (16 Security Categories)
    runs-on: ubuntu-latest
    if: github.event_name == 'pull_request'
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0  # Full history for diff analysis

      - name: Run Diff Auditor
        run: |
          claude-code agent run diff-auditor \
            --pr ${{ github.event.pull_request.number }} \
            --base ${{ github.base_ref }} \
            --head ${{ github.head_ref }}

      - name: Post Audit Report
        if: always()
        uses: actions/github-script@v6
        with:
          script: |
            const fs = require('fs');
            const report = fs.readFileSync('audit-report.md', 'utf8');
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: report
            });

  # ============================================
  # SECRETS SCANNER
  # ============================================
  secrets-scan:
    name: Secrets Scanner
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Run Secrets Scanner
        run: claude-code agent run secrets-scanner --all

      - name: TruffleHog Scan
        uses: trufflesecurity/trufflehog@main
        with:
          path: ./
          base: ${{ github.event.repository.default_branch }}
          head: HEAD

  # ============================================
  # PII DETECTOR (GDPR Compliance)
  # ============================================
  pii-scan:
    name: PII Detector (GDPR)
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Run PII Detector
        run: claude-code agent run pii-detector --all

      - name: GDPR Compliance Check
        if: failure()
        run: |
          echo "::error::PII detected - GDPR Articles 5, 17, 32 violation!"
          exit 1

  # ============================================
  # SUPPLY CHAIN AUDITOR
  # ============================================
  supply-chain-audit:
    name: Supply Chain Auditor
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Run Supply Chain Auditor
        if: contains(github.event.pull_request.files, 'pyproject.toml') ||
            contains(github.event.pull_request.files, 'poetry.lock')
        run: |
          claude-code agent run supply-chain-auditor \
            --files pyproject.toml poetry.lock

      - name: OSV Scanner (Google)
        uses: google/osv-scanner-action@v1
        with:
          scan-args: --lockfile=poetry.lock

      - name: Safety Check
        run: |
          pip install safety
          safety check --json --output safety-report.json

  # ============================================
  # COMBINED SECURITY GATE
  # ============================================
  security-gate:
    name: Security Gate (All Checks)
    runs-on: ubuntu-latest
    needs: [diff-audit, secrets-scan, pii-scan, supply-chain-audit]
    if: always()
    steps:
      - name: Check All Passed
        run: |
          if [[ "${{ needs.diff-audit.result }}" != "success" ]] || \
             [[ "${{ needs.secrets-scan.result }}" != "success" ]] || \
             [[ "${{ needs.pii-scan.result }}" != "success" ]] || \
             [[ "${{ needs.supply-chain-audit.result }}" != "success" ]]; then
            echo "❌ Security gate FAILED"
            echo "Review security audit reports and fix all issues before merging."
            exit 1
          fi
          echo "✅ Security gate PASSED"
```

---

## Weekly Supply Chain Audit

### .github/workflows/weekly-security-audit.yml

```yaml
name: Weekly Security Audit

on:
  schedule:
    - cron: '0 9 * * 1'  # Every Monday at 9am UTC
  workflow_dispatch:  # Manual trigger

jobs:
  weekly-audit:
    name: Weekly Supply Chain & Dependency Audit
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Run Supply Chain Auditor
        run: |
          claude-code agent run supply-chain-auditor --weekly-report

      - name: OSV Scanner
        uses: google/osv-scanner-action@v1

      - name: Safety Check
        run: |
          pip install safety
          safety check --json > safety-weekly-report.json

      - name: Check for Outdated Dependencies
        run: |
          poetry show --outdated > outdated-packages.txt

      - name: Email Security Team
        if: failure()
        uses: dawidd6/action-send-mail@v3
        with:
          server_address: smtp.gmail.com
          server_port: 465
          username: ${{ secrets.EMAIL_USERNAME }}
          password: ${{ secrets.EMAIL_PASSWORD }}
          subject: "⚠️ Weekly Security Audit - Issues Found"
          to: security@smart-store.de
          from: github-actions@smart-store.de
          body: file://weekly-audit-report.md
          attachments: safety-weekly-report.json,outdated-packages.txt
```

---

## Emergency Response Procedures

### Scenario 1: Secret Leaked to Repository

**Detection**: Secrets Scanner flags API key in commit

**Response**:

1. **IMMEDIATELY rotate the secret** (get new API key)
2. **Remove from git history**:

   ```bash
   # Use BFG Repo-Cleaner
   java -jar bfg.jar --replace-text secrets.txt .git
   git reflog expire --expire=now --all
   git gc --prune=now --aggressive
   git push --force --all
   ```

3. **Notify team** to re-clone repository
4. **Update .env** with new secret
5. **Post-mortem**: How did it bypass pre-commit hook?

---

### Scenario 2: PII Committed (GDPR Data Breach)

**Detection**: PII Detector flags customer email in commit

**Response**:

1. **This is a GDPR DATA BREACH** (notify within 72 hours!)
2. **Remove PII from git history** (same as above)
3. **Notify supervisory authority** (if high risk) - GDPR Article 33
4. **Notify affected individuals** - GDPR Article 34
5. **Document the breach** (date, extent, mitigation)
6. **Post-mortem**: Update PII detection rules

---

### Scenario 3: Compromised Dependency Detected

**Detection**: Supply Chain Auditor finds malicious package

**Response**:

1. **STOP all deployments** immediately
2. **Identify impact**: Which services use this package?
3. **Rollback** to last known-good version
4. **Remove package** from all environments
5. **Audit logs** for suspicious activity
6. **Incident report** and notify security team

---

### Scenario 4: Active Attack in Production

**Detection**: Runtime Security alerts on brute force attack

**Response**:

1. **Block attacker IP** (firewall rule)
2. **Review logs** for successful logins from this IP
3. **Notify affected users** if their accounts targeted
4. **Enable MFA** if not already required
5. **Monitor** for continued attempts from other IPs
6. **Document incident** for compliance reporting

---

## GDPR Compliance Mapping

| GDPR Article | Requirement | Security Agent | Implementation |
|--------------|-------------|----------------|----------------|
| Article 5 | Data Minimization | PII Detector | Block PII in code/logs |
| Article 6 | Lawful Processing | Runtime Security | Audit logs with lawful basis |
| Article 17 | Right to Erasure | PII Detector | Prevent PII in git (can't delete) |
| Article 25 | Privacy by Design | All Agents | Security-first development |
| Article 32 | Security of Processing | Runtime Security | Monitoring, encryption, access control |
| Article 33 | Breach Notification | Runtime Security | 72-hour breach reporting |
| Article 34 | Data Subject Notification | Runtime Security | Notify affected individuals |

---

## Notes for Development Team

### For Developers

1. **Install pre-commit hooks** on day 1 (see setup above)
2. **Never commit secrets** - always use .env
3. **Never commit PII** - use synthetic test data
4. **Review security alerts** - don't ignore or bypass
5. **Ask security team** if uncertain about implementation

### For Code Reviewers

1. **Security is priority** over speed
2. **Trust the agents** but verify manually for critical changes
3. **Question "temporary" workarounds** that bypass security
4. **Require tests** for all security-critical paths
5. **Escalate to security team** if suspicious patterns detected

### For Security Team

1. **Weekly audits** run automatically (every Monday)
2. **Review all HIGH/CRITICAL** alerts within 24 hours
3. **Update detection rules** based on incidents and new threats
4. **Conduct security training** for development team quarterly
5. **Test incident response** procedures (tabletop exercises)

---

## Continuous Improvement

### Monthly Security Review

1. **Review all blocked commits** - were they real threats or false positives?
2. **Update whitelist rules** - reduce false positives
3. **Add new detection patterns** - based on recent CVEs and attack trends
4. **Measure metrics**:
   - Secrets blocked: X
   - PII leaks prevented: Y
   - Security bugs found in PR review: Z
   - Time to detect/respond to incidents: T

---

## Contact & Support

**Security Team**: <security@smart-store.de>
**Emergency Hotline**: +49 XXX XXXXXXX (24/7)
**Slack Channel**: #security-alerts

---

## Additional Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [GDPR Official Text](https://gdpr-info.eu/)
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework)
- [CWE Top 25 Most Dangerous Software Weaknesses](https://cwe.mitre.org/top25/)

---

**Remember**: Security is not a feature, it's a requirement. Every developer is responsible for security.
