# GitHub Copilot Instructions – Automated Documentation Sync

## 1. Project Overview

This project is an Automated Documentation Sync application developed using Python, Streamlit, Git, and Pytest.

The application detects source-code changes in a selected Git repository and generates documentation update proposals for corresponding Markdown files.

The application follows a human-in-the-loop workflow. Documentation changes must be validated and explicitly approved before they are applied.

## 2. Technology Stack

- Python 3.13
- Streamlit
- Git
- Pytest
- GitHub Actions
- Markdown
- JSON and JSONL

## 3. Project Architecture

The application is organized into the following modules:

- `app.py`: Streamlit user interface and workflow orchestration.
- `src/change_detector.py`: Detects relevant Git source-file changes.
- `src/documentation_mapper.py`: Maps source files to documentation files.
- `src/suggestion_generator.py`: Generates deterministic documentation proposals.
- `src/content_validator.py`: Validates proposed documentation content.
- `src/approval_service.py`: Manages proposal approval, rejection, and audit events.
- `src/file_operations.py`: Safely applies approved documentation changes.

Keep responsibilities separated and avoid unnecessary duplication.

## 4. Coding Standards

- Follow Python best practices and PEP 8.
- Use meaningful variable and function names.
- Prefer small, reusable functions.
- Add type hints where appropriate.
- Handle errors explicitly.
- Avoid unnecessary dependencies.
- Preserve existing project conventions.
- Do not introduce unrelated refactoring.

## 5. Security and Safety Requirements

- Never execute source files being analyzed.
- Never expose passwords, tokens, environment variables, or secrets.
- Prevent path traversal and unsafe file access.
- Validate paths before reading or writing files.
- Preserve project-directory boundaries.
- Handle symbolic links safely.
- Never overwrite documentation without explicit approval.
- Check for stale proposals before applying changes.
- Use safe atomic file replacement where appropriate.
- Maintain audit records for relevant approval and application events.

## 6. Documentation Requirements

- Keep documentation consistent with the actual implementation.
- Do not invent application features or claim unsupported functionality.
- Preserve existing documentation unless an approved change requires an update.
- Explain architecture and module responsibilities clearly.
- Update relevant documentation when implementation changes.
- Keep requirements, architecture, design review, and implementation plans aligned.

## 7. Testing Requirements

- Use Pytest for automated tests.
- Add tests for new functionality and bug fixes.
- Include positive, negative, and edge-case scenarios.
- Do not remove existing tests simply to make the test suite pass.
- Run the relevant tests after changes.
- Run the complete test suite before finalizing significant changes.
- Report actual test results without inventing test evidence.

## 8. Human Approval Workflow

The application must follow this sequence:

1. Detect source changes.
2. Map changed files to documentation.
3. Generate documentation proposals.
4. Validate proposed content.
5. Request explicit human approval.
6. Apply only approved and valid proposals.
7. Record relevant audit events.

Copilot must not bypass this approval workflow.

## 9. AI Assistance Guidelines

- Explain proposed changes before implementation.
- Inspect existing code before modifying it.
- Prefer minimal, maintainable changes.
- Identify potential risks and affected tests.
- Do not claim that an AI feature, agent, skill, hook, or MCP integration exists unless it is actually configured and verified.
- Clearly distinguish deterministic rule-based functionality from AI-generated suggestions.

## 10. Git and Pull Request Guidelines

- Do not commit or push changes without the user's explicit instruction.
- Do not automatically create commits or push code.
- Keep commits focused and descriptive.
- Include implementation details and test evidence in pull request descriptions.
- Document known limitations and remaining risks.