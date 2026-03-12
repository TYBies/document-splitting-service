# Implement Feature Command

Implement a specific feature following TDD and SOLID principles.

## Prerequisites

1. Read relevant docs (ARCHITECTURE.md, DATA_ANALYSIS.md, etc.)
2. Review existing code in src/
3. Understand feature requirements

## Process

1. **Plan First** (DO NOT SKIP)
   - Understand requirements
   - Identify affected components
   - Design approach (classes, patterns, interfaces)
   - Get user approval before coding

2. **Write Tests First** (TDD)
   - Create test file in tests/
   - Write test cases for expected behavior
   - Run tests (should fail)

3. **Implement** (Small diffs)
   - Follow SOLID principles
   - Use type hints
   - Add docstrings
   - Keep functions small and focused

4. **Verify**
   - Run tests (should pass)
   - Check types with mypy
   - Format with black
   - Lint with ruff

5. **Document**
   - Update relevant docs
   - Add examples if needed

## Rules

- ALWAYS plan before implementing
- ALWAYS write tests first
- NEVER skip validation steps
- KEEP diffs small and focused
