---
name: sdlc-traceability
description: Establishes consistent identifiers and traceability links between user stories, requirements, acceptance criteria, architecture decisions, design reviews, implementation tasks, source code, tests, findings, verification evidence, and pull requests.
---

# Skill: SDLC Traceability

## 1. Purpose

Ensure that every significant requirement and implementation activity in the Automated Documentation Sync project can be traced throughout the Agentic SDLC lifecycle.

Traceability must be evidence-based, consistent, and maintainable.

## 2. Traceability Principles

- Give each tracked item a unique and stable identifier.
- Preserve identifiers when updating existing artifacts.
- Never reuse an identifier for an unrelated item.
- Link related artifacts using explicit references.
- Do not invent relationships that are not supported by evidence.
- Record missing relationships as traceability gaps.
- Preserve traceability when requirements or implementation change.

## 3. Identifier Conventions

Use the following identifier prefixes:

| Prefix | Artifact | Example |
|---|---|---|
| US | User Story | US-001 |
| RQ | Requirement | RQ-001 |
| FR | Functional Requirement | FR-001 |
| BR | Business Requirement | BR-001 |
| NFR | Non-Functional Requirement | NFR-001 |
| AC | Acceptance Criterion | AC-001 |
| AD | Architecture Decision | AD-001 |
| ARISK | Architecture Risk | ARISK-001 |
| DR | Design Review Finding | DR-001 |
| TASK | Implementation Task | TASK-001 |
| CR | Code Review Finding | CR-001 |
| VC | Verification Check | VC-001 |
| VR | Verification Result | VR-001 |

Use these prefixes consistently when the corresponding artifact is introduced.

Do not force new identifiers into existing documents until their structure has been reviewed and the change is approved.

## 4. Lifecycle Traceability Chain

Maintain the following relationships:

User Story
-> Requirements
-> Acceptance Criteria
-> Architecture Decisions
-> Design Review Findings
-> Implementation Tasks
-> Source Code
-> Automated Tests
-> Code Review Findings
-> Verification Checks
-> Verification Results
-> Documentation Updates
-> Pull Request

Each relationship should identify the relevant upstream and downstream items.

## 5. Requirement Traceability

For every approved requirement:

- Record its unique identifier.
- Record its description.
- Identify its source or user story.
- Link relevant acceptance criteria.
- Link the architecture decisions that address it.
- Link implementation tasks.
- Identify affected source modules.
- Identify relevant automated tests.
- Record verification evidence.

A requirement must not be marked satisfied solely because an implementation task exists.

## 6. Architecture Traceability

For each architecture decision:

- Assign an AD identifier.
- Record the decision and its rationale.
- Identify the related requirements.
- Identify relevant components and interfaces.
- Record associated architecture risks.
- Identify design review findings.

Architecture decisions must be consistent with approved requirements.

## 7. Implementation Traceability

For every implementation task:

- Assign a TASK identifier.
- Link the task to approved requirements.
- Identify related architecture decisions.
- Record dependencies.
- Identify affected source files.
- Identify tests that verify the change.
- Record implementation status.

Do not implement a task without confirming its approval and dependencies.

## 8. Review Finding Traceability

For design and code review findings:

- Assign a unique finding identifier.
- Record severity and description.
- Link the affected requirement, decision, task, or source file.
- Record evidence supporting the finding.
- Identify the responsible remediation specialist.
- Record remediation status.
- Link independent re-review evidence.

Preserve the original finding after remediation.

Do not silently replace or remove previous findings.

## 9. Verification Traceability

For every verification check:

- Assign a VC identifier.
- Link the relevant requirement and acceptance criterion.
- Identify the test or verification procedure.
- Record expected behavior.
- Record actual results.
- Assign a VR identifier to the verification result.
- Include execution evidence where available.

Use these result states:

- PASS
- FAIL
- BLOCKED
- NOT_APPLICABLE
- NOT_VERIFIED

Do not report PASS without supporting evidence.

## 10. Documentation Traceability

For documentation updates:

- Identify the source-code change.
- Identify the affected documentation file.
- Link relevant requirements and implementation tasks.
- Record supporting source-code evidence.
- Identify relevant tests.
- Record the human approval decision.
- Record whether the proposal was applied.

Documentation must describe actual implementation behavior.

The existing documentation suggestion generator is deterministic and rule-based. Do not claim that it provides LLM-powered semantic code analysis.

## 11. Traceability Gap Detection

Identify gaps such as:

- A requirement without acceptance criteria.
- An acceptance criterion without a verification check.
- An architecture decision without a related requirement.
- An implementation task without an approved requirement.
- A source-code change without a relevant implementation task.
- A code review finding without resolution evidence.
- A verification result without execution evidence.
- A documentation update without supporting implementation evidence.

Report each gap clearly.

Do not create artificial relationships just to achieve complete traceability.

## 12. Traceability Matrix

When useful, prepare a traceability matrix.

| Requirement ID | Acceptance Criteria | Architecture Decision | Task ID | Source Files | Test Evidence | Verification |
|---|---|---|---|---|---|---|
| RQ-001 | AC-001 | AD-001 | TASK-001 | Actual file path | Actual test reference | Actual result |

Use real identifiers and repository evidence.

Mark unavailable information as NOT_VERIFIED rather than inventing values.

## 13. Change Impact Analysis

When a requirement changes:

1. Identify affected acceptance criteria.
2. Identify affected architecture decisions.
3. Identify affected implementation tasks.
4. Identify affected source files.
5. Identify affected automated tests.
6. Identify affected documentation.
7. Identify required reviews and re-verification.

Explain the impact before recommending changes.

## 14. Traceability Completion Criteria

Traceability is complete for an item only when:

- Its identifier is unique.
- Its source is known.
- Its required relationships are recorded.
- Supporting evidence is available.
- Missing links have been identified.
- Related lifecycle approvals are respected.

The objective is end-to-end traceability, not merely adding identifiers to documents.
