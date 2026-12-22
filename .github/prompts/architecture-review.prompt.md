---
name: Architecture Review
description: Review the Automated Documentation Sync architecture, component responsibilities, data flow, security, and design decisions.
---

# Architecture Review

Act as a Senior Software Architect.

## Objective

Review the architecture of the Automated Documentation Sync application and evaluate whether the design is consistent with the approved requirements and actual implementation.

## Instructions

1. Read `docs/requirements.md`.
2. Read `docs/architecture.md`.
3. Read `docs/design-review.md`.
4. Read `docs/impl-plan.md`.
5. Inspect the actual source modules.
6. Review the existing test structure.
7. Identify architecture gaps and potential design risks.
8. Recommend improvements without automatically modifying files.

## Architecture Components

Review these components:

- Streamlit user interface (`app.py`)
- Git change detection (`src/change_detector.py`)
- Documentation mapping (`src/documentation_mapper.py`)
- Suggestion generation (`src/suggestion_generator.py`)
- Content validation (`src/content_validator.py`)
- Approval management (`src/approval_service.py`)
- Safe file operations (`src/file_operations.py`)
- JSONL audit logging

## Review Areas

### 1. Component Responsibilities
Check whether each module has a clear and independent responsibility.

### 2. Data Flow
Review the flow from source change detection to documentation application.

### 3. Security
Evaluate path validation, symlink handling, project boundaries, and safe file operations.

### 4. Reliability
Review error handling, stale proposal detection, atomic replacement, and audit consistency.

### 5. Maintainability
Evaluate modularity, code duplication, readability, and dependency management.

### 6. Testing
Check whether important components and integration workflows have appropriate tests.

### 7. Technology Decisions
Evaluate the suitability of Python, Streamlit, Git, Pytest, and GitHub Actions.

## Constraints

- Do not invent architecture components.
- Distinguish implemented functionality from proposed functionality.
- Do not recommend unnecessary complexity.
- Preserve the human approval workflow.
- Do not modify source code or documentation without explicit approval.

## Expected Output

### 1. Architecture Summary
Explain the existing architecture.

### 2. Component Review
Describe responsibilities and dependencies.

### 3. Data Flow Review
Explain the end-to-end workflow.

### 4. Security Review
Identify security strengths and weaknesses.

### 5. Design Gaps
List identified architecture gaps.

### 6. Recommendations
Provide prioritized improvements with justification.

### 7. Requirement Alignment
Explain how the architecture supports project requirements.

### 8. Approval Required
List changes requiring human approval.