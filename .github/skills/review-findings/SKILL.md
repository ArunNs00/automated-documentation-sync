---
name: review-findings
description: Standardizes design and code review findings, severity classification, evidence requirements, remediation ownership, resolution tracking, and independent re-review across the Agentic SDLC framework.
---

# Skill: Review Findings

## 1. Purpose

Provide a consistent approach for recording, evaluating, remediating, and closing design review and code review findings.

This skill is shared by:

- Design Review Agent
- Code Review Agent
- Architecture Agent
- Implementation Agent
- SDLC Orchestrator

The objective is to make reviews evidence-based, actionable, traceable, and independently verifiable.

## 2. Review Principles

Every review must:

- Evaluate actual repository content.
- Compare implementation or design against approved requirements.
- Identify security, correctness, maintainability, and reliability concerns.
- Provide evidence for each finding.
- Explain the impact of each issue.
- Recommend actionable remediation.
- Preserve reviewer independence.
- Avoid inventing defects or verification results.

Do not report a concern as a confirmed defect without sufficient evidence.

## 3. Finding Identifiers

Use the following prefixes:

| Finding Type | Identifier Prefix | Example |
|---|---|---|
| Design Review | DR | DR-001 |
| Code Review | CR | CR-001 |

Assign unique identifiers within the relevant project finding records.

Never reuse an identifier for an unrelated finding.

Preserve identifiers when a finding is updated or re-reviewed.

## 4. Severity Classification

Use the following severity levels:

| Severity | Meaning |
|---|---|
| CRITICAL | A severe security, data-integrity, or system failure risk requiring immediate attention. |
| HIGH | A major correctness, security, or reliability issue that should be resolved before approval. |
| MEDIUM | A meaningful defect or design weakness that should be addressed or explicitly accepted. |
| LOW | A minor issue with limited impact. |
| INFORMATIONAL | An observation or improvement recommendation that is not a confirmed defect. |

Severity must reflect the actual impact and available evidence.

Do not exaggerate severity to force remediation.

## 5. Required Finding Structure

Each finding should include:

### Finding ID
Unique DR or CR identifier.

### Title
A concise description of the issue.

### Severity
CRITICAL, HIGH, MEDIUM, LOW, or INFORMATIONAL.

### Category
Examples:

- Correctness
- Security
- Reliability
- Performance
- Maintainability
- Test Coverage
- Architecture
- Documentation
- Requirements Compliance

### Description
Explain the issue clearly.

### Evidence
Reference actual files, functions, line ranges, test output, or design artifacts.

### Impact
Explain the possible consequence.

### Related Traceability
Link relevant requirements, acceptance criteria, architecture decisions, or implementation tasks.

### Recommended Remediation
Describe the action needed to address the issue.

### Responsible Specialist
Identify the agent responsible for remediation.

### Status
Record the current finding status.

### Resolution Evidence
Record the changes and verification evidence after remediation.

## 6. Finding Status

Use these finding statuses:

- OPEN
- ACKNOWLEDGED
- IN_REMEDIATION
- RESOLVED_PENDING_REVIEW
- CLOSED
- ACCEPTED_RISK
- BLOCKED

Do not mark a finding CLOSED merely because a code or documentation change was proposed.

A finding can be CLOSED only after sufficient resolution evidence and required re-review.

Use ACCEPTED_RISK only when an authorized human explicitly accepts the documented risk.

## 7. Design Review Responsibilities

The Design Review Agent must:

- Review the proposed architecture independently.
- Check alignment with approved requirements.
- Examine component boundaries and responsibilities.
- Identify security and reliability risks.
- Review maintainability and scalability concerns.
- Record findings using DR identifiers.
- Provide evidence and recommendations.

The Design Review Agent must not silently rewrite the architecture it is reviewing.

Route design remediation to the Architecture Agent.

Require independent re-review after remediation.

## 8. Code Review Responsibilities

The Code Review Agent must:

- Inspect the relevant Git baseline and change diff.
- Review the actual implementation.
- Check correctness and edge cases.
- Examine security and data-handling behavior.
- Review test coverage and failure handling.
- Check consistency with approved requirements and architecture.
- Record findings using CR identifiers.
- Provide evidence and recommendations.

The Code Review Agent must not silently fix the implementation it is reviewing.

Route implementation remediation to the Implementation Agent.

Require independent re-review after remediation.

## 9. Remediation Workflow

Follow this sequence:

1. Identify the finding.
2. Record evidence and severity.
3. Assign the responsible specialist.
4. Obtain required human authorization where applicable.
5. Perform remediation.
6. Record modified files and changes.
7. Execute relevant tests or checks.
8. Submit the result for independent re-review.
9. Record the re-review outcome.
10. Close the finding only when closure criteria are satisfied.

Preserve the original finding and its history.

## 10. Review Outcomes

Use the following review outcomes:

| Outcome | Meaning |
|---|---|
| PASS | Review criteria are satisfied and no unresolved blocking findings remain. |
| FAIL | One or more findings prevent approval. |
| BLOCKED | Review cannot be completed because required information or capability is unavailable. |
| NOT_VERIFIED | Available evidence is insufficient to establish the result. |

A PASS outcome does not automatically represent human approval.

Human approval remains a separate lifecycle decision.

## 11. Finding Quality Rules

A useful finding must be:

- Specific.
- Evidence-based.
- Relevant to the reviewed scope.
- Reproducible or independently understandable.
- Clear about impact.
- Actionable.
- Traceable to affected artifacts.

Avoid:

- Vague statements.
- Unsupported assumptions.
- Duplicate findings.
- Personal criticism.
- Recommendations unrelated to the review scope.
- Claims about tests that were not executed.

## 12. Reporting Format

Use this structure when preparing review reports:

### Review Summary

State the reviewed scope and overall outcome.

### Findings

List findings with identifiers, severity, evidence, and impact.

### Positive Observations

Identify relevant strengths where supported by evidence.

### Remediation Required

List required corrective actions and responsible specialists.

### Re-review Requirements

Identify which findings require independent re-review.

### Approval Status

Report whether the review is:

- PASS
- FAIL
- BLOCKED
- NOT_VERIFIED

Clearly distinguish review outcome from human approval.

## 13. Completion Criteria

A review is complete only when:

- The defined review scope has been inspected.
- Findings are recorded consistently.
- Evidence supports each confirmed finding.
- Required remediation has been performed.
- Independent re-review has been completed where necessary.
- Remaining risks are documented.
- The review outcome is supported by evidence.

The objective is independent, consistent, and auditable review across the Agentic SDLC.
