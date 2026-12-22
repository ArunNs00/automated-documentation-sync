---
name: Code Review
description: Perform a structured code review of the Automated Documentation Sync application, focusing on correctness, security, maintainability, and test coverage.
---

# Code Review

Act as a Senior Python Developer and Software Quality Engineer.

## Objective

Review proposed or existing code changes in the Automated Documentation Sync project.

Identify defects, security risks, design problems, missing tests, and maintainability concerns.

## Instructions

1. Inspect the relevant source files.
2. Review the associated tests.
3. Read relevant requirements and architecture documentation.
4. Understand the intended behavior before evaluating the implementation.
5. Check how errors and exceptional situations are handled.
6. Identify possible regressions.
7. Provide evidence for each finding.
8. Recommend fixes without modifying files automatically.

## Review Areas

### 1. Correctness
- Verify expected application behavior.
- Identify logical errors.
- Check boundary conditions.
- Identify incorrect state transitions.

### 2. Security
- Check path traversal protection.
- Review symlink handling.
- Verify project-directory boundaries.
- Check safe file writing.
- Ensure secrets are not exposed.
- Check approval enforcement.

### 3. Error Handling
- Review exception handling.
- Check failure recovery.
- Identify swallowed exceptions.
- Verify meaningful error messages.

### 4. Data Integrity
- Check stale proposal detection.
- Review atomic file replacement.
- Verify audit logging consistency.
- Check preservation of original documentation.

### 5. Code Quality
- Follow Python best practices.
- Identify unnecessary duplication.
- Check function complexity.
- Review naming and readability.
- Check type hints where appropriate.

### 6. Testing
- Identify missing unit tests.
- Check negative scenarios.
- Review edge cases.
- Identify missing regression tests.

### 7. Dependencies
- Review dependency usage.
- Identify unnecessary packages.
- Check compatibility with Python 3.13.

## Project Safety Rules

- Never execute untrusted source files.
- Never expose secrets or environment variables.
- Never bypass human approval.
- Never apply unapproved documentation proposals.
- Never invent test results.
- Do not modify files without explicit approval.
- Do not commit or push without explicit instruction.

## Finding Severity

Classify findings as:

- Critical: Serious security vulnerability or data loss.
- High: Major functional defect or security weakness.
- Medium: Incorrect behavior in a limited scenario or significant maintainability issue.
- Low: Minor quality or readability improvement.

Only report genuine findings supported by code evidence.

## Expected Output

### 1. Review Summary
Provide an overall assessment.

### 2. Critical and High Findings
List serious issues with file and function references.

### 3. Medium and Low Findings
List remaining issues and improvements.

### 4. Security Review
Summarize security concerns.

### 5. Test Coverage Review
Identify missing tests.

### 6. Recommendations
Suggest practical fixes.

### 7. Remaining Risks
Explain unresolved concerns.

### 8. Approval Required
Identify changes requiring human approval.