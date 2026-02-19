---
name: commit-guard
description: >
  Pre-commit quality gate. Use before committing code to verify it meets
  project standards. Checks for secrets, debug code, type errors, and
  test coverage. Invoke with /commit-guard or before any git commit.
disable-model-invocation: true
---

## Pre-Commit Quality Gate

Run these checks on all staged/changed files before committing.

### Step 1: Detect Secrets
Scan for accidentally committed secrets:
- API keys, tokens, passwords in code or config
- Private keys (RSA, ED25519, PEM)
- Connection strings with embedded credentials
- `.env` file contents pasted into source files
- AWS/GCP/Azure credentials

Use `grep -rn` to search for patterns like:
- `password\s*=\s*['"]`
- `api[_-]?key\s*=\s*['"]`
- `secret\s*=\s*['"]`
- `AKIA[0-9A-Z]{16}` (AWS access key)
- `-----BEGIN.*PRIVATE KEY-----`

### Step 2: Remove Debug Code
Check for leftover debug artifacts:
- `console.log` / `print()` / `debugger` statements
- `binding.pry` / `byebug` / `pdb.set_trace()`
- `TODO` or `FIXME` without issue references
- `sleep()` / `time.sleep()` used for debugging
- Hardcoded `localhost` URLs in non-dev configs

### Step 3: Verify Types
Run the project's type checker:
- TypeScript: `npx tsc --noEmit`
- Python: `mypy` or `pyright`
- Go: `go vet`

### Step 4: Run Linter
Run the project's linter:
- JS/TS: `eslint` or `biome`
- Python: `ruff` or `flake8`
- Go: `golangci-lint`
- Rust: `cargo clippy`

### Step 5: Run Affected Tests
Identify and run tests related to changed files.

### Step 6: Report
```
## Commit Guard Report

✅ Passed / ❌ Failed

**Secrets:** [None found / BLOCKED — details]
**Debug code:** [None found / Found X instances]
**Type check:** [Passed / Failed — details]
**Lint:** [Passed / X warnings, Y errors]
**Tests:** [X passed, Y failed]

**Verdict:** [SAFE TO COMMIT / DO NOT COMMIT — fix issues above]
```