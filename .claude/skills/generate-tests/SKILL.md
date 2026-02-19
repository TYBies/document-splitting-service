---
name: generate-tests
description: >
  Generate comprehensive tests for a file or function. Use when asked to
  "write tests", "add tests", "test this", or when creating new functionality
  that needs test coverage. Covers happy path, edge cases, and error scenarios.
---

## Test Generation Workflow

### Step 1: Analyze the Target
Read the file or function to be tested. Identify:
- **Public API surface** — what does it expose?
- **Dependencies** — what does it call? (DB, APIs, file system, other modules)
- **Input types** — what does it accept?
- **Output types** — what does it return?
- **Side effects** — does it write to DB, send emails, modify state?
- **Error conditions** — what can go wrong?

### Step 2: Detect Test Framework
Check the project for existing test infrastructure:
- Look for `jest.config`, `vitest.config`, `pytest.ini`, `go.test`, `Cargo.toml [test]`
- Look at existing test files for patterns, naming conventions, helper utilities
- Match the existing test style exactly

### Step 3: Generate Test Cases

For each function/method, generate tests covering:

**Happy Path (minimum 2 tests)**
- Standard input → expected output
- Different valid inputs exercising different code branches

**Edge Cases (minimum 3 tests)**
- Empty input (empty string, empty array, empty object, null, undefined)
- Boundary values (0, 1, -1, MAX_INT, very long strings)
- Unicode, special characters, emoji
- Concurrent calls (if applicable)

**Error Cases (minimum 2 tests)**
- Invalid input types
- Missing required fields
- Network/DB failures (mock these)
- Timeout scenarios
- Permission denied scenarios

**Integration Points (if applicable)**
- Verify correct calls to dependencies (with proper arguments)
- Verify behavior when dependencies fail

### Step 4: Write Tests

Follow these rules:
- **Name tests after behavior**: `test('returns 404 when user not found')`
- **Arrange-Act-Assert** structure
- **One concept per test** — don't test 5 things in one test
- **Independent tests** — no shared mutable state, any execution order
- **Mock at boundaries** — mock external services, not internal logic
- **Assert on behavior** — not implementation details

### Step 5: Verify
Run the generated tests to confirm they pass. Fix any that don't.