---
name: document-quality
description: Defines documentation structure, accuracy, completeness, consistency, traceability, review, and quality standards for lifecycle artifacts in the Agentic SDLC framework.
---

# Skill: Document Quality

## 1. Purpose

Establish consistent quality standards for project documentation throughout the Agentic SDLC lifecycle.

This skill is shared by:

- Requirements Agent
- Architecture Agent
- Design Review Agent
- Implementation Planning Agent
- Implementation Agent
- Documentation Sync Agent
- Code Review Agent
- Verification Agent
- PR Agent
- SDLC Orchestrator

The objective is to ensure that documentation is accurate, understandable, traceable, maintainable, and supported by project evidence.

## 2. Documentation Principles

All lifecycle documentation must be:

- Accurate: reflect actual requirements, design, implementation, and verification evidence.
- Complete: include the information required by the document's purpose.
- Consistent: use consistent terminology, identifiers, and status values.
- Traceable: connect relevant artifacts across lifecycle phases.
- Readable: use clear headings, concise explanations, and structured content.
- Maintainable: avoid unnecessary duplication and outdated information.
- Evidence-based: distinguish confirmed facts from assumptions and recommendations.

Do not create unsupported claims to make a document appear complete.

## 3. Documentation Ownership

Each specialist owns the artifacts assigned to its lifecycle responsibility.

| Agent | Primary Documentation |
|---|---|
| Requirements Agent | `docs/requirements.md` |
| Architecture Agent | `docs/architecture.md` |
| Design Review Agent | `docs/design-review.md` |
| Implementation Planning Agent | `docs/impl-plan.md` |
| Implementation Agent | `docs/implementation-log.md` |
| Code Review Agent | `docs/code-review.md` |
| Verification Agent | `docs/verification.md` |
| PR Agent | `docs/pr-description.md` |
| Documentation Sync Agent | Relevant existing project documentation |
| SDLC Orchestrator | Lifecycle status and orchestration records |

Before creating a new artifact, inspect the repository for an existing equivalent.

Do not create duplicate documents unnecessarily.

## 4. Standard Document Structure

Use a structure appropriate to the document type.

Where applicable, include:

1. Title
2. Purpose
3. Scope
4. Context and assumptions
5. Main content
6. Related requirements or artifacts
7. Decisions and rationale
8. Risks and limitations
9. Review or approval status
10. References and evidence

Not every document requires every section.

Do not add empty headings simply to satisfy a template.

## 5. Markdown Standards

Use clear and consistent Markdown.

### Headings

- Use one top-level heading for the document title.
- Organize sections with logical heading levels.
- Do not skip heading levels unnecessarily.

### Lists

- Use numbered lists for ordered procedures.
- Use bullet lists for unordered information.
- Keep list items concise and consistent.

### Tables

Use tables for structured information such as:

- Requirement identifiers.
- Acceptance criteria.
- Component responsibilities.
- Risks and mitigations.
- Review findings.
- Verification results.
- Traceability mappings.

Avoid excessively wide or complicated tables.

### Code and Commands

- Use fenced code blocks for commands and source examples.
- Specify the language where appropriate.
- Ensure commands match the documented project environment.
- Do not include credentials, tokens, or secrets.

### Links

- Use meaningful link text.
- Verify internal file paths before documenting them.
- Avoid broken or outdated references.

## 6. Requirements Documentation Quality

Requirements documents should:

- Describe the problem and intended outcome.
- Identify scope and exclusions.
- Separate functional and non-functional requirements.
- Include measurable acceptance criteria where possible.
- Record assumptions and dependencies.
- Use stable identifiers where applicable.
- Avoid ambiguous or contradictory statements.

Each requirement should be understandable and verifiable.

## 7. Architecture Documentation Quality

Architecture documents should:

- Explain the system context.
- Identify major components and responsibilities.
- Describe important interactions and data flows.
- Explain relevant technology choices.
- Document security and reliability considerations.
- Record architecture decisions and trade-offs.
- Link components to relevant requirements.

Diagrams must represent the actual proposed or implemented design.

Do not present an illustrative diagram as a verified production architecture.

## 8. Review and Planning Documentation Quality

Design review and code review documents should:

- Identify the review scope.
- Record evidence-based findings.
- Use consistent finding identifiers and severity.
- Distinguish confirmed defects from recommendations.
- Record remediation and re-review status.

Implementation plans should:

- Break work into actionable tasks.
- Include task identifiers where applicable.
- Identify dependencies.
- Define task acceptance criteria.
- Connect tasks to approved requirements.
- Avoid claiming implementation completion before work is verified.

## 9. Implementation and Verification Documentation Quality

Implementation logs should record:

- Work performed.
- Relevant files changed.
- Important implementation decisions.
- Tests executed.
- Actual test outcomes.
- Known limitations.

Verification documents should distinguish:

- Tests executed.
- Tests passed.
- Tests failed.
- Tests blocked.
- Tests not verified.
- Tests not applicable.

Never convert planned verification into completed verification without execution evidence.

## 10. Documentation Synchronization

When source-code changes affect documentation:

1. Inspect the actual source changes.
2. Identify relevant existing documentation.
3. Check related requirements and architecture.
4. Compare existing documentation with the actual behavior.
5. Propose specific documentation changes.
6. Validate the proposal.
7. Obtain required human approval.
8. Apply only approved changes.
9. Record the result and audit evidence.

For the existing Automated Documentation Sync application:

- Preserve the current source-to-document mapping behavior.
- Preserve deterministic, rule-based proposal generation.
- Do not describe the generator as an LLM-powered semantic analysis engine.
- Preserve content validation and original-content integrity checks.
- Preserve human approval and safe application behavior.
- Do not apply unapproved documentation proposals.

## 11. Consistency and Traceability

Check consistency across:

- Requirements and acceptance criteria.
- Architecture and design decisions.
- Implementation plans and actual source changes.
- Review findings and remediation records.
- Verification reports and actual test evidence.
- Documentation and current application behavior.
- PR descriptions and reviewed changes.

Use the SDLC Traceability Skill when identifiers and lifecycle relationships are required.

Report missing links rather than inventing them.

## 12. Documentation Review Checklist

Before considering a document ready, check:

- [ ] The document has a clear purpose.
- [ ] The content matches the actual project scope.
- [ ] Statements are accurate and evidence-based.
- [ ] Terminology and identifiers are consistent.
- [ ] Relevant requirements and artifacts are linked.
- [ ] Headings and Markdown formatting are clear.
- [ ] Tables and code blocks are readable.
- [ ] Internal links and file paths are valid.
- [ ] No secrets or sensitive credentials are exposed.
- [ ] Assumptions and limitations are disclosed.
- [ ] Approval status is represented accurately.

## 13. Documentation Status

Use these statuses where applicable:

- DRAFT
- IN_REVIEW
- NEEDS_REVISION
- APPROVED
- SUPERSEDED
- NOT_VERIFIED

Do not mark documentation APPROVED without the required human approval.

A generated proposal is not an approved document.

## 14. Completion Criteria

Documentation is ready for its intended lifecycle gate when:

- Required content is present.
- Accuracy and consistency checks are complete.
- Relevant traceability links are established.
- Evidence and limitations are disclosed.
- Review feedback is addressed or documented.
- Required human approval is obtained.

## 15. Core Principle

Documentation must describe what is required, designed, implemented, reviewed, and verified.

It must never claim more than the available evidence supports.
