
---
applyTo: "tests/**/*.py"
---

# Pytest Testing Instructions

## Testing Standards
- Use pytest for all automated tests.
- Follow the existing test structure and naming conventions.
- Name test files using the `test_*.py` pattern.
- Name test functions using the `test_*` pattern.
- Keep tests readable, independent, and deterministic.

## Test Coverage
- Cover normal and expected application behavior.
- Include invalid inputs and error scenarios.
- Include boundary conditions and edge cases.
- Test security-sensitive behavior, especially file paths and file operations.
- Verify approval, rejection, validation, and audit workflows.

## Test Quality
- Use fixtures to avoid unnecessary duplication.
- Use `tmp_path` for temporary file-system tests.
- Mock external dependencies when appropriate.
- Avoid depending on execution order or external services.
- Do not use real user data or secrets in tests.

## Important Rules
- Never delete or weaken an existing test just to obtain a passing result.
- Do not change expected results without understanding the requirement.
- When a test fails, investigate the root cause before modifying application code.
- Keep test changes limited to the requested functionality.
- Do not claim tests passed unless pytest was actually executed.

## Reporting
When reporting test results, include:
- Test command executed.
- Passed test count.
- Failed test count.
- Skipped test count.
- Any important warnings or unresolved issues.
