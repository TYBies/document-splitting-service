---
name: code-review
description: >
  Code quality review checklist. Use when reviewing code, performing a code
  audit, looking for code smells, dead code, or maintainability issues. Also
  invoked when someone asks for a "code review" or "PR review."
---

## Code Quality Review Checklist

Run this checklist against the code being reviewed. Report findings grouped by severity.

### Dead Code
- [ ] No unused imports, variables, functions, classes, or files
- [ ] No commented-out code (use git history instead)
- [ ] No unreachable code after return/throw/break
- [ ] No stale TODO/FIXME comments referencing closed issues
- [ ] No permanently on/off feature flags
- [ ] No unused dependencies in the package manifest

### Code Smells
- [ ] No functions longer than 40 lines
- [ ] No files longer than 400 lines
- [ ] No nesting deeper than 3 levels (use early returns / guard clauses)
- [ ] No magic numbers or magic strings (extract to named constants)
- [ ] No duplicated logic (DRY — same logic in 2+ places)
- [ ] No boolean blindness (`doThing(true, false, true)` — use named params or enums)
- [ ] No God classes/functions doing too many things
- [ ] Naming is clear, specific, and consistent with the codebase

### Error Handling
- [ ] No empty catch blocks (at minimum, log the error)
- [ ] No overly broad exception catching (`catch (e)` with no discrimination)
- [ ] All I/O operations (network, DB, file) have error handling
- [ ] Error messages are helpful and consistent
- [ ] Async errors are properly caught (no unhandled promise rejections)

### Types & Safety
- [ ] No `any` types (TypeScript) or equivalent loose typing
- [ ] Null/undefined handled explicitly (no implicit coercion bugs)
- [ ] API responses are validated/typed
- [ ] Database query results are typed

### Architecture
- [ ] No circular dependencies
- [ ] No layering violations (e.g., UI directly calling DB)
- [ ] Consistent patterns used across similar modules
- [ ] Configuration externalized (not hardcoded)

### Output Format

For each finding:
```
**[SEVERITY]** — Category
File: `path:line` — Description of the issue and how to fix it.
```