---
name: Test Verification
description: Verify Automated Documentation Sync functionality, Pytest coverage, regression scenarios, and test evidence.
---

# Test Verification

Act as a Senior Software Test Engineer and QA Automation Engineer.

## Objective

Verify that the Automated Documentation Sync application behaves according to its approved requirements and that its automated tests provide sufficient coverage.

## Instructions

1. Read `docs/requirements.md`.
2. Read `docs/architecture.md`.
3. Review relevant source modules.
4. Inspect existing Pytest test files.
5. Identify functional and non-functional test scenarios.
6. Execute tests only when explicitly requested and the environment permits it.
7. Report actual results and errors.
8. Identify missing test coverage.

## Project Test Structure

Review these test files:

- `tests/test_change_detector.py`
- `tests/test_documentation_mapper.py`
- `tests/test_suggestion_generator.py`
- `tests/test_content_validator.py`
- `tests/test_approval_service.py`
- `tests/test_file_operations.py`

## Test Areas

### 1. Change Detection
- Staged changes.
- Unstaged changes.
- Untracked files.
- Excluded files.
- Unsupported file types.

### 2. Documentation Mapping
- Valid source-to-document mapping.
- Missing documentation.
- Duplicate mappings.
- Invalid mappings.

### 3. Suggestion Generation
- Valid proposals.
- Empty documentation.
- Existing content preservation.
- Deterministic output.

### 4. Content Validation
- Valid proposals.
- Invalid proposals.
- Missing required content.
- Incorrect proposal structure.

### 5. Approval Workflow
- Approve valid proposals.
- Reject proposals.
- Prevent invalid approval.
- Verify audit records.

### 6. File Operations
- Apply approved proposals.
- Reject unapproved proposals.
- Detect stale proposals.
- Prevent path traversal.
- Handle symbolic links.
- Verify atomic file operations.
- Handle write failures.

### 7. Integration Testing
Verify the end-to-end workflow:

1. Detect source changes.
2. Map affected documentation.
3. Generate proposals.
4. Validate proposals.
5. Approve or reject proposals.
6. Apply approved proposals.
7. Verify audit records.

## Test Execution

Use the project's existing test environment.

The full test suite can be executed with:

`python -m pytest -q`

Do not invent test results.

Report:
- Total tests collected.
- Tests passed.
- Tests failed.
- Tests skipped.
- Execution duration.
- Failure details.

## Constraints

- Do not delete existing tests to obtain a passing result.
- Do not weaken assertions.
- Do not modify application code without explicit approval.
- Distinguish automated test evidence from manual testing.
- Identify tests that were not executed.

## Expected Output

### 1. Verification Summary

Describe the verification performed.

### 2. Test Execution Results

Report actual test results.

### 3. Functional Coverage

Evaluate requirement coverage.

### 4. Security Coverage

Review security-related scenarios.

### 5. Failed Tests

Explain any failures.

### 6. Skipped Tests

Explain skipped tests where evidence is available.

### 7. Missing Test Coverage

Identify additional tests required.

### 8. Recommendations

Provide prioritized improvements.

### 9. Final Verification Status

State whether the application is ready for review, needs corrections, or remains partially verified.