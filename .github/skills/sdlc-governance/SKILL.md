---
name: sdlc-governance
description: Defines lifecycle governance rules, specialist ownership, human approval gates, lifecycle states, independent reviews, remediation controls, evidence integrity, and Git safety for the Agentic SDLC framework.
---

# Skill: SDLC Governance

## 1. Purpose

Provide reusable governance rules for all specialist agents participating in the Automated Documentation Sync project's Agentic Software Development Life Cycle.

This skill establishes consistent lifecycle controls and prevents agents from bypassing approval, review, verification, or safety requirements.

## 2. Lifecycle Phases

The governed lifecycle consists of:

1. Requirements Analysis
2. Architecture Design
3. Design Review
4. Implementation Planning
5. Implementation
6. Code Review
7. Verification
8. Pull Request Preparation

Documentation synchronization supports all relevant phases.

## 3. Specialist Ownership

Each specialist must remain within its assigned responsibility.

| Specialist | Responsibility |
|---|---|
| Requirements Agent | Requirements analysis and acceptance criteria |
| Architecture Agent | Architecture design and decisions |
| Design Review Agent | Independent architecture and design review |
| Implementation Planning Agent | Task planning and dependencies |
| Implementation Agent | Approved implementation tasks |
| Code Review Agent | Independent source-code review |
| Verification Agent | Evidence-based implementation verification |
| PR Agent | Pull request preparation |
| Documentation Sync Agent | Source-to-documentation impact analysis and synchronization |

The SDLC Orchestrator coordinates work but does not replace specialist responsibilities.

## 4. Human Approval Gates

Require explicit human approval before:

- Advancing approved requirements into architecture design.
- Accepting the proposed architecture.
- Accepting design review results.
- Starting implementation from an implementation plan.
- Accepting code review results.
- Accepting final verification results.
- Applying documentation proposals.
- Performing authorized GitHub delivery operations.

An agent recommendation is not equivalent to human approval.

Never infer approval from silence, previous approvals, or the existence of an artifact.

## 5. Lifecycle States

Use the following standard states:

| State | Meaning |
|---|---|
| NOT_STARTED | Work has not started. |
| IN_PROGRESS | Work is actively being performed. |
| BLOCKED | Work cannot proceed because of a blocker. |
| NEEDS_HUMAN_APPROVAL | A human decision is required. |
| APPROVED | The required approval has been explicitly granted. |
| REJECTED | The proposed work or decision has been rejected. |
| COMPLETED | Work is complete with supporting evidence and required approvals. |
| NOT_VERIFIED | Evidence is insufficient to establish correctness. |

Never treat BLOCKED, REJECTED, or NOT_VERIFIED as APPROVED.

Keep execution status separate from approval status.

## 6. Independent Review

Maintain independence between implementation and review.

- The Architecture Agent prepares architecture.
- The Design Review Agent independently reviews architecture.
- The Implementation Agent performs approved implementation work.
- The Code Review Agent independently reviews implementation.
- The Verification Agent independently verifies implementation evidence.

Reviewers must not silently modify the work they are reviewing.

Findings requiring remediation must be routed to the responsible implementation specialist.

The reviewer must perform a new review after remediation.

Preserve the original finding and its resolution evidence.

## 7. Finding Remediation

Every finding should contain, where applicable:

- Unique finding identifier.
- Description.
- Severity.
- Affected requirement or task.
- Evidence.
- Recommended remediation.
- Responsible specialist.
- Resolution status.
- Re-review result.

Do not close a finding merely because a suggested change was made.

Closure requires evidence that the finding was addressed and independently rechecked where required.

## 8. Evidence Integrity

All lifecycle decisions must be supported by actual repository or execution evidence.

Acceptable evidence may include:

- Source-code inspection.
- Test execution output.
- Test reports.
- Git diffs.
- Architecture and design documents.
- Review findings.
- Verification records.
- GitHub Actions results.
- Explicit human approval records.

Never:

- Invent test results.
- Invent approvals or reviewer identities.
- Claim an agent was invoked without observed execution.
- Claim a skill was used without actually applying it.
- Claim CI passed without checking the result.
- Treat an unverified assumption as a confirmed fact.

When evidence is missing, report NOT_VERIFIED.

When a capability is unavailable, report BLOCKED.

## 9. Git Safety

Before implementation or Git operations:

1. Inspect the current branch.
2. Inspect the working-tree status.
3. Identify unrelated user changes.
4. Establish a suitable baseline.
5. Preserve existing user work.

Never perform these actions without explicit authorization:

- Delete or discard user changes.
- Reset or rewrite Git history.
- Force push.
- Commit.
- Push.
- Create or merge a Pull Request.

A successful Git operation does not establish lifecycle approval.

## 10. Documentation Governance

Documentation changes must reflect actual implementation behavior.

Before proposing a documentation change:

1. Inspect relevant source files.
2. Inspect existing documentation.
3. Identify affected requirements.
4. Identify relevant tests.
5. Explain the source-code evidence.
6. Present the proposed change.

Human approval is required before applying documentation proposals.

Preserve existing documentation unless a justified change is approved.

The current documentation suggestion generator is deterministic and rule-based. Do not describe it as an LLM-powered semantic analysis system.

## 11. Blocker Handling

When work cannot proceed:

- Identify the blocked lifecycle phase.
- Explain the exact blocker.
- Identify missing evidence or approval.
- Identify the responsible specialist.
- Recommend the next valid action.

Do not bypass the blocker to make lifecycle progress appear complete.

## 12. Governance Completion Criteria

A lifecycle activity may be marked COMPLETED only when:

- The responsible specialist has completed its work.
- Required artifacts are available.
- Required evidence has been inspected.
- Relevant findings have been resolved.
- Independent review has been completed where applicable.
- Required human approval has been granted.

The governance skill ensures that lifecycle progress is controlled, traceable, reviewable, and evidence-based.
