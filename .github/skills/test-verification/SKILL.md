---
name: test-verification
description: Defines evidence-based test execution, test coverage assessment, result classification, defect reporting, regression verification, and quality gates for the Agentic SDLC framework.
---

# Skill: Test Verification

## 1. Purpose

Establish a consistent, evidence-based approach to verifying requirements, implementation changes, regression behavior, and release readiness.

This skill is shared by:

- Verification Agent
- Implementation Agent
- Code Review Agent
- SDLC Orchestrator

The objective is to ensure that verification results are accurate, reproducible, traceable, and supported by actual evidence.

## 2. Verification Principles

Every verification activity must:

- Start with an understood scope.
- Identify the requirements and acceptance criteria being verified.
- Inspect the relevant implementation and tests.
- Execute appropriate checks where authorized.
- Record actual commands and results.
- Report failures without hiding or modifying evidence.
- Distinguish executed tests from planned tests.
- Preserve existing test coverage and behavior.

Never claim that a test passed unless it was actually executed and its result was observed.

## 3. Verification Scope

Consider the following verification categories when relevant:

| Category | Verification Focus |
|---|---|
| Functional Testing | Expected application behavior and business rules. |
| Unit Testing | Individual functions, classes, and modules. |
| Integration Testing | Interaction between components and services. |
| Regression Testing | Previously working behavior after changes. |
| API Testing | Request, response, status, schema, and error handling. |
| Database Testing | Data integrity, queries, transformations, and persistence. |
| Security Testing | Input validation, access control, path safety, and sensitive data handling. |
| Performance Testing | Response time, resource usage, and scalability where required. |
| Documentation Testing | Accuracy, completeness, and consistency of documentation. |
| CI Verification | Automated workflow execution and reported results. |

Select verification categories based on actual project requirements. Do not claim unsupported test coverage.

## 4. Requirement Traceability

Every verification activity should link to relevant identifiers where available:

- RQ-xxx: Requirement
- FR-xxx: Functional Requirement
- NFR-xxx: Non-Functional Requirement
- AC-xxx: Acceptance Criterion
- TASK-xxx: Implementation Task
- CR-xxx: Code Review Finding
- VR-xxx: Verification Record

For each acceptance criterion, record:

1. What needs to be verified.
2. Which test or verification method covers it.
3. The expected result.
4. The actual result.
5. The evidence.
6. The final verification status.

Identify requirements without corresponding verification coverage.

Do not invent requirement or test identifiers.

## 5. Verification Status

Use only these result classifications:

| Status | Meaning |
|---|---|
| PASS | Verification was executed and the expected result was achieved. |
| FAIL | Verification was executed and the expected result was not achieved. |
| BLOCKED | Verification could not proceed because of a known blocker. |
| NOT_VERIFIED | Verification has not been performed or evidence is insufficient. |
| NOT_APPLICABLE | The verification does not apply to the defined scope, with justification. |

Do not treat BLOCKED or NOT_VERIFIED as PASS.

## 6. Test Execution Evidence

For each executed test or check, record:

- Verification ID.
- Related requirement or acceptance criterion.
- Test category.
- Test objective.
- Execution command or procedure.
- Environment and relevant configuration.
- Execution date when available.
- Expected result.
- Actual result.
- Execution status.
- Evidence source.
- Failure details, if applicable.

Examples of acceptable evidence include:

- Actual terminal output.
- Test reports.
- CI workflow results.
- API response captures.
- Database query results.
- Relevant application logs.
- Reproducible manual test observations.

Never fabricate terminal output, CI results, test reports, or timestamps.

## 7. Python and Pytest Verification

For Python projects, use the project's configured Python environment and dependencies.

For this repository:

- Python version: 3.13.
- Test framework: pytest.
- Run commands from the project root.
- Use the project's existing `.venv` where appropriate.

Typical commands:

### Run the full test suite

```powershell
python -m pytest -q
```

### Run tests with detailed output

```powershell
python -m pytest -v
```

### Run a specific test module

```powershell
python -m pytest tests/test_change_detector.py -v
```

### Run tests with coverage when configured

```powershell
python -m pytest --cov=src --cov-report=term-missing
```

Do not assume coverage tooling is installed or configured. Check project dependencies before using it.

## 8. Regression Verification

After implementation changes:

1. Identify affected modules.
2. Identify related tests.
3. Run focused tests.
4. Review failures and unexpected behavior.
5. Run the full test suite when appropriate.
6. Compare results against the established baseline.
7. Record any new failures and previously existing failures separately.

Do not modify or delete a test merely to make the suite pass.

Any intentional behavior change must be supported by an approved requirement or decision.

## 9. Failure Management

When a test fails:

- Capture the actual failure output.
- Identify the failing test and affected functionality.
- Determine whether the failure is related to the current change.
- Record reproduction steps.
- Link the failure to a requirement or review finding where possible.
- Route implementation defects to the Implementation Agent.
- Require relevant regression verification after remediation.

Do not report a failure as resolved until the relevant verification has passed.

## 10. Independent Verification

The Verification Agent must independently evaluate the available implementation and test evidence.

It must:

- Verify the claimed scope.
- Inspect relevant test results.
- Check requirement coverage.
- Identify missing evidence.
- Review unresolved defects and findings.
- Report limitations and blockers.
- Avoid changing implementation code merely to obtain a passing result.

Implementation and verification responsibilities must remain distinguishable.

## 11. CI Verification

When a CI workflow is available:

- Confirm the correct workflow and branch.
- Inspect the actual execution result.
- Check the configured Python version and dependencies.
- Review failed steps and logs.
- Distinguish local test results from CI test results.
- Record workflow evidence and limitations.

A local passing test suite does not prove that CI passed.

A successful CI workflow does not prove that every requirement has been verified.

## 12. Quality Gate

Before declaring verification complete, confirm:

- The defined scope has been evaluated.
- Applicable acceptance criteria have verification coverage.
- Required tests have actually been executed.
- Results are recorded accurately.
- Failures and blockers are documented.
- Relevant regression checks have been performed.
- Evidence is available and traceable.
- Remaining limitations are disclosed.

Unresolved critical or high-severity findings must prevent a PASS release-readiness recommendation unless an authorized exception is documented.

## 13. Reporting Format

Use this structure for verification reports:

### Verification Summary

Describe the scope and overall result.

### Environment

Record the relevant runtime, dependencies, and configuration.

### Execution Details

List the commands, procedures, and tests executed.

### Results

Summarize PASS, FAIL, BLOCKED, NOT_VERIFIED, and NOT_APPLICABLE results.

### Requirement Coverage

Identify covered and uncovered requirements.

### Defects and Blockers

List unresolved failures and their responsible owners.

### Evidence

Reference actual test output, CI results, logs, or other evidence.

### Limitations

Disclose tests not executed and areas not verified.

### Final Outcome

Report the evidence-supported verification status.

## 14. Core Principle

Verification is an evidence-based activity, not an assumption.

Only report what was actually inspected, executed, and demonstrated.
