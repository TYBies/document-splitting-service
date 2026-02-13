---
name: refactor
description: >
  Safe refactoring workflow. Use when refactoring, restructuring, cleaning up,
  or simplifying code. Ensures behavior is preserved with tests before and after
  changes. Also use for "clean this up" or "simplify this" requests.
---

## Safe Refactoring Workflow

### Step 1: Verify Test Coverage
Before changing anything:
- Check if tests exist for the code being refactored
- If tests are missing, **write them first** (use the generate-tests skill)
- Run existing tests to confirm they pass (green baseline)

### Step 2: Identify Refactoring Type

Common refactoring patterns:
- **Extract Function** — long function → smaller named functions
- **Extract Module** — god file → focused files
- **Rename** — unclear name → descriptive name
- **Remove Duplication** — copy-pasted logic → shared function
- **Simplify Conditionals** — nested ifs → guard clauses / early returns
- **Replace Magic Values** — literals → named constants
- **Introduce Types** — loose objects → typed interfaces/classes
- **Invert Dependencies** — hardcoded deps → injected deps
- **Remove Dead Code** — unused code → deleted

### Step 3: Make Changes
Apply the refactoring with these rules:
- **One refactoring at a time** — don't combine multiple changes
- **Preserve behavior** — the external API/contract must not change
- **Keep diffs small** — easier to review and revert
- **Update imports** — ensure all references are updated
- **Update tests** — if test structure changes, update them (behavior stays same)

### Step 4: Verify
After each refactoring:
- Run the full test suite
- If tests fail, the refactoring changed behavior — fix or revert
- Verify no new linting errors or type errors

### Step 5: Report
```
## Refactoring Summary

**What changed:**
- [Description of each refactoring applied]

**Files modified:** X
**Lines added/removed:** +X / -X

**Tests:** All passing ✅ / Failures ❌ [details]
**Type check:** Passed ✅ / Failed ❌ [details]

**Before/After comparison:**
[Show key structural changes]
```