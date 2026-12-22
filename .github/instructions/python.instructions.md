
---
applyTo: "**/*.py"
---

# Python Development Instructions

## Project Standards
- Use Python 3.13 and follow the existing project structure.
- Follow PEP 8 naming and formatting conventions.
- Use type hints for function parameters and return values.
- Write small, readable, reusable functions.
- Add docstrings where they improve clarity.
- Follow existing coding patterns before introducing new approaches.

## Application Design
- Keep responsibilities separated across the existing modules.
- Avoid unnecessary dependencies and unrelated refactoring.
- Do not duplicate existing functionality.
- Use clear variable and function names.
- Handle exceptions explicitly. Do not silently ignore errors.

## Security and Safety
- Validate file paths before reading, writing, or modifying files.
- Prevent path traversal and unsafe access outside the selected project.
- Preserve existing symlink and file-safety protections.
- Never execute untrusted source-code content.
- Never hardcode passwords, tokens, API keys, or other secrets.
- Preserve human approval before applying documentation changes.
- Preserve audit logging for approval and application operations.

## Testing
- Use pytest for automated tests.
- Add tests for new functionality and bug fixes.
- Include positive, negative, and edge-case scenarios where relevant.
- Do not weaken or remove existing tests just to make them pass.
- Keep tests independent and deterministic.

## Change Management
- Make only changes relevant to the requested task.
- Preserve existing application behavior unless a change is explicitly required.
- Explain important design decisions and potential risks.
- Do not claim tests passed unless they were actually executed.
