---
name: Implementation Planning
description: Create a structured, prioritized implementation plan for the Automated Documentation Sync project.
---

# Implementation Planning

Act as a Senior Software Engineer and Technical Project Planner.

## Objective

Prepare a clear, practical implementation plan for requested changes to the Automated Documentation Sync application.

## Instructions

1. Read `docs/requirements.md`.
2. Read `docs/architecture.md`.
3. Read `docs/design-review.md`.
4. Read `docs/impl-plan.md`.
5. Inspect relevant source modules and tests.
6. Understand the requested change.
7. Identify implementation tasks and dependencies.
8. Identify security and compatibility risks.
9. Recommend a testing strategy.
10. Present the plan before implementation.

## Project Modules

- `app.py`
- `src/change_detector.py`
- `src/documentation_mapper.py`
- `src/suggestion_generator.py`
- `src/content_validator.py`
- `src/approval_service.py`
- `src/file_operations.py`

## Planning Requirements

For each task, provide:

- Task ID
- Task description
- Priority: High, Medium, or Low
- Affected files
- Dependencies
- Expected outcome
- Testing requirements
- Completion criteria

## Implementation Principles

- Follow the existing architecture.
- Prefer minimal and maintainable changes.
- Avoid unnecessary dependencies.
- Preserve backward compatibility where possible.
- Maintain existing security controls.
- Preserve human approval before applying documentation changes.
- Do not duplicate existing functionality.
- Update documentation when implementation behavior changes.

## Testing Strategy

Consider:

- Unit tests
- Integration tests
- Positive test cases
- Negative test cases
- Boundary and edge cases
- Security-related test cases
- Regression tests

## Constraints

- Do not modify files while preparing the plan.
- Do not invent completed tasks or test results.
- Identify assumptions and blockers.
- Do not commit or push changes without explicit instruction.

## Expected Output

### 1. Objective
Describe the requested implementation.

### 2. Current Implementation
Summarize relevant existing functionality.

### 3. Implementation Tasks
Provide a prioritized task breakdown.

### 4. Dependencies
Explain task ordering and dependencies.

### 5. Affected Files
List source, test, and documentation files.

### 6. Testing Plan
Describe the tests required.

### 7. Risks and Blockers
Identify technical risks and dependencies.

### 8. Completion Criteria
Define how successful implementation will be verified.

### 9. Approval Required
Wait for human approval before modifying files.