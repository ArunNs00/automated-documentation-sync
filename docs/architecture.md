# Automated Documentation Sync – System Architecture

## 1. Introduction

Automated Documentation Sync is a Python-based application designed to generate documentation update proposals based on source-code changes in a Git repository.

The application follows a modular architecture with backend components and a Streamlit user interface.

The workflow ensures that documentation updates are generated, validated, reviewed, approved, and safely applied.

The application uses deterministic, rule-based proposal generation. It does not automatically execute source code or apply documentation changes without human approval.

The project has also been extended with a governed Agentic Software Development Life Cycle (SDLC) framework that supports structured software development activities through specialist agent definitions, reusable skills, lifecycle governance, traceability, and verification evidence.

## 2. High-Level Architecture

```mermaid
flowchart TD
    A[User] --> B[Streamlit UI - app.py]
    B --> C[Git Change Detector]
    C --> D[Documentation Mapper]
    D --> E[Suggestion Generator]
    E --> F[Content Validator]
    F --> G[Human Approval Service]
    G --> H{Reviewer Decision}
    H -->|Approved| I[Safe File Operations]
    H -->|Rejected| J[Rejected Proposal]
    I --> K[Updated Documentation]
    G --> L[Audit Service]
    I --> L
    J --> L
    L --> M[Shared JSON Lines Audit File]
```

The architecture separates application responsibilities into independent modules.

The audit service is shared by the approval and file-operation workflows. All audit events are stored in one JSON Lines file.

## 3. Application Components

### 3.1 Streamlit User Interface – app.py

**Responsibility:**

Provides the web interface for interacting with the documentation synchronization workflow.

**Main functions:**

- Accepts the project directory.
- Starts Git change detection.
- Accepts documentation mapping configuration.
- Displays generated proposals.
- Provides content validation controls.
- Supports human approval and rejection.
- Applies approved documentation proposals.
- Displays application results.
- Allows users to download proposed Markdown documentation content.

### 3.2 Git Change Detector – change_detector.py

**Responsibility:**

Identifies source-code changes in a Git repository.

**Capabilities:**

- Detects staged changes.
- Detects unstaged changes.
- Detects untracked files.
- Filters supported text files.
- Excludes unsupported and deleted files.
- Validates project paths.
- Excludes configured directories and unsafe files.

**Output:**

A collection of detected source-code changes.

### 3.3 Documentation Mapper – documentation_mapper.py

**Responsibility:**

Maps detected source-code files to their corresponding documentation files.

**Capabilities:**

- Reads mapping configuration.
- Identifies mapped files.
- Detects missing documentation.
- Identifies unmapped source files.
- Validates mapping paths.
- Rejects unsafe and conflicting mappings.

**Output:**

Documentation mapping results.

### 3.4 Suggestion Generator – suggestion_generator.py

**Responsibility:**

Generates documentation update proposals based on detected source-code changes.

**Capabilities:**

- Reads source-code changes.
- Reads existing documentation.
- Generates deterministic Markdown proposals.
- Creates proposal identifiers.
- Calculates original documentation hashes.
- Maintains proposal lifecycle information.

**Output:**

A collection of documentation proposals awaiting validation and review.

### 3.5 Content Validator – content_validator.py

**Responsibility:**

Validates documentation proposals before approval.

**Capabilities:**

- Checks required proposal fields.
- Verifies proposal status.
- Validates original content hashes.
- Checks UTF-8 encoding.
- Validates Markdown headings and code fences.
- Reports validation errors.

**Output:**

Validated proposals or validation errors.

### 3.6 Approval Service – approval_service.py

**Responsibility:**

Manages reviewer decisions.

**Capabilities:**

- Validates proposals before approval.
- Supports approval decisions.
- Supports rejection decisions.
- Requires reviewer information.
- Requires rejection reasons.
- Prevents duplicate decisions.
- Records approval and rejection audit entries.

**Output:**

Approved or rejected proposals.

### 3.7 Safe File Operations – file_operations.py

**Responsibility:**

Safely applies approved documentation changes.

**Capabilities:**

- Accepts approved proposals only.
- Verifies proposal identifiers and original content hashes.
- Checks file paths and symbolic links.
- Validates UTF-8 content.
- Checks file writability.
- Uses atomic file replacement.
- Supports controlled batch processing.
- Records application audit results.

**Output:**

Application results indicating success or failure.

### 3.8 Audit Service

**Responsibility:**

Maintains audit records for proposal validation, reviewer decisions, cancellation, and documentation application results.

**Capabilities:**

- Records proposal identifiers.
- Records validation results.
- Records approval and rejection decisions.
- Records cancellation events.
- Records application success and failure.
- Prevents source-code contents and secrets from being stored in audit records.
- Uses locking to coordinate audit access.

**Output:**

Audit records stored in a shared JSON Lines file.

### 3.9 Configuration Management

**Responsibility:**

Manages application configuration and source-to-documentation mapping settings.

**Capabilities:**

- Loads JSON mapping configuration.
- Validates configured source and target paths.
- Supports configurable text-file extensions.
- Manages supported file exclusions.
- Rejects duplicate or conflicting mappings.

**Output:**

Validated application configuration.

### 3.10 Data Models

**Responsibility:**

Defines the structured data used across the application workflow.

**Capabilities:**

- Represents detected source-code changes.
- Represents documentation mappings.
- Represents documentation proposals.
- Maintains proposal identifiers and lifecycle states.
- Represents validation, approval, and application results.

**Output:**

Consistent structured data shared between application components.

## 4. End-to-End Data Flow

The application follows this sequence:

1. The user provides a Git project directory.
2. The change detector identifies supported source-code changes.
3. The documentation mapper identifies related documentation files.
4. The suggestion generator creates deterministic documentation proposals.
5. The content validator checks the proposals.
6. The user can preview and download proposed Markdown content.
7. The reviewer approves or rejects each proposal individually.
8. Approved proposals are passed to safe file operations.
9. The documentation file is updated after safety and stale-content checks.
10. Application results and audit records are generated.

Rejected proposals are not applied.

The application does not automatically commit or push documentation changes to Git.

## 5. Proposal Lifecycle

Each documentation proposal follows a controlled lifecycle.

```mermaid
flowchart TD
    A[PENDING] --> B[VALIDATED]
    A --> H[FAILED]
    B --> C[APPROVED]
    B --> D[REJECTED]
    B --> H
    A --> F[CANCELED]
    B --> F
    C --> E[SUCCEEDED]
    C --> G[STALE]
    C --> H
```

**Lifecycle states:**

| State | Meaning |
|---|---|
| PENDING | Proposal generated and waiting for validation or review. |
| VALIDATED | Proposal passed validation. |
| APPROVED | Human reviewer approved the proposal. |
| REJECTED | Human reviewer rejected the proposal. |
| STALE | Target documentation changed after proposal generation. |
| CANCELED | Review or application was canceled. |
| SUCCEEDED | Approved documentation update completed successfully. |
| FAILED | Validation or application operation failed. |

Only validated and explicitly approved proposals can be applied.

A successful file operation moves the proposal to `SUCCEEDED`.

A stale target or failed application prevents the proposal from being reported as successfully applied.

## 6. Audit Logging Architecture

The application maintains one shared local JSON Lines audit file.

**Location:**

```text
<selected-project>/.automated-doc-sync/audit.jsonl
```

**Audit records include:**

- Proposal ID.
- Source and target documentation paths.
- Validation result.
- Approval or rejection decision.
- Reviewer information.
- Cancellation information.
- Application result.
- Relevant error details.

**Security considerations:**

- Never store source-code contents in audit records.
- Never store secrets or environment variables.
- Retain audit records indefinitely by default.
- Do not automatically delete or rotate audit records in version one.
- Coordinate concurrent audit access using locking.

Approval and application events are recorded in the same audit file.

## 7. Error Handling and Safety

The architecture includes the following safeguards:

- Invalid project directory detection.
- Git command failure handling.
- Invalid mapping configuration handling.
- Documentation content validation.
- Stale proposal detection.
- Path traversal protection.
- Symbolic-link protection.
- File permission validation.
- Strict UTF-8 encoding checks.
- Atomic file replacement.
- Audit logging failure handling.
- Controlled batch processing and cancellation behavior.

These controls help prevent unintended documentation changes and provide clear failure reporting.

## 8. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.13 |
| User interface | Streamlit |
| Automated testing | Pytest |
| Version control | Git |
| Configuration | JSON |
| Audit storage | JSON Lines |
| Continuous integration | GitHub Actions |
| Development environment | PyCharm |

## 9. Testing Strategy

The project uses Pytest to validate individual modules and application functionality.

### 9.1 Latest Recorded Local Test Results

| Test result | Count |
|---|---:|
| Passed | 279 |
| Skipped | 12 |
| Failed | 0 |
| Total | 291 |

**Test execution command:**

```bash
python -m pytest -q
```

The recorded local test run completed with 279 passed, 12 skipped, and 0 failed.

### 9.2 Continuous Integration Verification

The project uses GitHub Actions to execute automated tests on Ubuntu Linux with Python 3.13.

The Python test workflow and Agentic SDLC framework validation workflow have completed successfully during Pull Request verification.

### 9.3 Agent Framework Validation

The Agent Contract Validator checks the structure and metadata of agent and skill definitions.

Latest recorded validation:

| Validation item | Result |
|---|---:|
| Agent definitions inspected | 10 |
| Skill definitions inspected | 7 |
| Errors | 0 |
| Warnings | 0 |

The validator also has six dedicated unit tests.

### 9.4 Manual Application Verification

The following Streamlit workflows were manually verified:

- Application launch.
- Git change detection.
- Documentation mapping.
- Proposal generation and validation.
- Individual proposal approval.
- Successful documentation application.
- Individual proposal rejection.
- Confirmation that rejected proposals do not modify documentation.
- Audit records for approval and rejection.

## 10. Conclusion

The Automated Documentation Sync architecture separates change detection, documentation mapping, proposal generation, validation, human approval, and file operations into independent modules.

This modular approach improves maintainability, testability, safety, and reliability while reducing manual documentation maintenance.

The implementation includes deterministic proposal generation, explicit human approval, safe file operations, stale-content protection, and shared audit logging.

The local automated test suite and GitHub Actions Linux workflow have passed successfully. Core Streamlit approval, rejection, application, and audit workflows have also been verified.

The project also includes a governed Agentic SDLC framework to support structured and traceable software development activities.

## 11. Governed Agentic SDLC Framework

The project includes a governed Agentic Software Development Life Cycle framework that organizes software development activities through specialist agent definitions, reusable skills, lifecycle approval gates, traceability, and verification evidence.

The framework complements the existing Automated Documentation Sync application. It does not replace the application's deterministic documentation generation and human approval workflow.

### 11.1 Framework Components

The framework consists of:

| Component | Count | Responsibility |
|---|---:|---|
| SDLC Orchestrator | 1 | Coordinates lifecycle activities and approval gates. |
| Lifecycle Specialist Agents | 8 | Own requirements, architecture, design review, planning, implementation, code review, verification, and PR preparation. |
| Documentation Sync Agent | 1 | Analyzes source-to-documentation impact and proposes safe documentation updates. |
| Reusable Skills | 7 | Provide shared governance, traceability, safety, review, testing, and documentation-quality guidance. |
| Agent Contract Validator | 1 | Validates agent and skill definitions. |
| GitHub Actions Workflows | 2 | Run application tests and agent-framework validation. |

### 11.2 Agent Architecture

The SDLC Orchestrator coordinates the lifecycle and routes work to the appropriate specialist.

The specialist agent definitions are:

- Requirements Agent
- Architecture Agent
- Design Review Agent
- Implementation Planning Agent
- Implementation Agent
- Code Review Agent
- Verification Agent
- PR Agent
- Documentation Sync Agent

The Orchestrator is responsible for lifecycle coordination, not specialist implementation or independent review.

Each specialist has a defined role and responsibility. Independent review responsibilities are preserved.

The agent definitions use user-invocable configuration and disable automatic model invocation. Therefore, the definitions are intended for explicit user-initiated use rather than unrestricted automatic execution.

The Orchestrator must not claim that a specialist was invoked unless the invocation actually occurred.

### 11.3 Agentic SDLC Workflow

The framework organizes software development into eight phases.

```mermaid
flowchart TD
    A[Requirements Analysis] --> B[Architecture Design]
    B --> C[Design Review]
    C --> D[Implementation Planning]
    D --> E[Implementation]
    E --> F[Code Review]
    F --> G[Verification]
    G --> H[Pull Request Preparation]

    C -->|Remediation| B
    F -->|Remediation| E
    G -->|Verification Failure| E

    I[Documentation Sync Agent] -.-> A
    I -.-> B
    I -.-> E
    I -.-> G

    J[Human Approval Gates] -.-> A
    J -.-> B
    J -.-> C
    J -.-> D
    J -.-> F
    J -.-> G
    J -.-> H
```

The phases are:

1. **Requirements Analysis** – identifies functional requirements, non-functional requirements, and acceptance criteria.
2. **Architecture Design** – defines components, integrations, data flows, security, and architectural decisions.
3. **Design Review** – independently evaluates architecture and design quality.
4. **Implementation Planning** – converts approved requirements and architecture into ordered, traceable tasks.
5. **Implementation** – implements approved tasks and executes relevant tests.
6. **Code Review** – independently reviews implementation changes.
7. **Verification** – checks requirements and implementation using actual test evidence.
8. **Pull Request Preparation** – prepares the change summary, traceability information, test evidence, and reviewer checklist.

The Documentation Sync Agent supports relevant phases by identifying documentation impact and proposing updates.

### 11.4 Reusable Skills Architecture

The framework contains seven reusable skills:

| Skill | Purpose |
|---|---|
| SDLC Governance | Defines lifecycle governance and approval principles. |
| SDLC Traceability | Maintains relationships between requirements, tasks, implementation, and evidence. |
| Git Baseline Safety | Protects existing repository work and establishes safe Git practices. |
| Review Findings | Structures review findings, remediation, and independent re-review. |
| Test Verification | Defines evidence-based testing and verification practices. |
| Document Quality | Defines documentation consistency and quality expectations. |
| Agent Contract Validator | Supports validation of agent and skill definitions. |

Skills provide reusable instructions to support consistency across specialist activities.

The presence of a skill definition does not, by itself, prove that the skill was dynamically invoked during a lifecycle execution.

### 11.5 Lifecycle Governance and Human Approval

The framework uses explicit approval gates to prevent uncontrolled progression between lifecycle phases.

Human approval is required at defined decision points, including:

- Requirements approval.
- Architecture approval.
- Design review approval.
- Implementation planning approval.
- Code review approval.
- Verification approval.
- Authorization for final GitHub delivery and merge.

Implementation must follow approved tasks.

Review findings must be addressed and independently re-reviewed where required.

Failed or incomplete verification must not be reported as successful.

The framework distinguishes lifecycle status from approval status.

Supported lifecycle states include:

- NOT_STARTED
- IN_PROGRESS
- BLOCKED
- NEEDS_HUMAN_APPROVAL
- APPROVED
- REJECTED
- COMPLETED
- NOT_VERIFIED

A phase cannot be considered complete solely because its document or artifact exists. Supporting evidence and required approvals must be checked.

### 11.6 Traceability and Evidence

The framework maintains traceability across the software development lifecycle:

```text
User Story
    |
Requirements
    |
Acceptance Criteria
    |
Architecture Decisions
    |
Design Review Findings
    |
Implementation Tasks
    |
Source Code and Tests
    |
Code Review Findings
    |
Verification Evidence
    |
Documentation Updates
    |
Pull Request
```

Stable identifiers should be preserved when they are introduced into project artifacts.

The framework requires evidence-based reporting and prohibits fabricated approvals, test results, agent execution, or workflow results.

### 11.7 Remediation and Independent Review

Findings are routed to the specialist responsible for the affected activity.

Examples:

- Design findings are routed to the Architecture Agent for remediation, followed by independent Design Review.
- Code review findings are routed to the Implementation Agent, followed by independent Code Review.
- Verification failures are routed to the Implementation Agent, followed by Verification Agent re-verification.
- Documentation inconsistencies are routed to the Documentation Sync Agent.

Previous findings and their resolution evidence must be preserved.

### 11.8 Agent Contract Validation and CI

The Agent Contract Validator is implemented at:

```text
.github/skills/agent-contract-validator/validate_agents.py
```

It performs read-only structural validation of agent and skill definitions.

The validator checks relevant metadata, duplicate names, required headings, and supported configuration values.

The dedicated GitHub Actions workflow is:

```text
.github/workflows/validate-agent-framework.yml
```

It executes the validator and its unit tests using Python 3.13.

The existing application test workflow remains separate:

```text
.github/workflows/python-tests.yml
```

This separation allows application regression tests and Agentic SDLC framework validation to be checked independently.

### 11.9 Governance and Safety Boundaries

The framework follows these principles:

- Preserve unrelated working-tree changes.
- Inspect Git status and branch information before Git operations.
- Establish a baseline before implementation changes.
- Do not commit or push without explicit user authorization.
- Do not force-push or rewrite Git history without authorization.
- Do not bypass lifecycle approval gates.
- Do not fabricate agent delegation or skill invocation.
- Do not report unexecuted tests as passed.
- Preserve independent review responsibilities.
- Require human approval before applying documentation changes.

The framework coordinates development activities but does not remove human ownership of implementation decisions, approvals, verification, or GitHub delivery.

## 12. Combined System Architecture

The project combines two related capabilities:

1. **Automated Documentation Sync application** – detects source changes and generates, validates, and applies approved documentation proposals.
2. **Governed Agentic SDLC framework** – organizes software development through specialist agent definitions, reusable skills, lifecycle governance, traceability, and evidence-based verification.

The overall design is:

```mermaid
flowchart TD
    U[Developer / Human Reviewer]

    subgraph SDLC[Governed Agentic SDLC Framework]
        O[SDLC Orchestrator]
        A[Requirements and Architecture Agents]
        D[Design Review Agent]
        P[Implementation Planning Agent]
        I[Implementation Agent]
        C[Code Review Agent]
        V[Verification Agent]
        R[PR Agent]
        S[Documentation Sync Agent]
        K[Seven Reusable Skills]
        T[Agent Contract Validator]
    end

    subgraph APP[Automated Documentation Sync Application]
        UI[Streamlit Interface]
        G[Git Change Detector]
        M[Documentation Mapper]
        SG[Suggestion Generator]
        CV[Content Validator]
        AP[Human Approval Service]
        FO[Safe File Operations]
        AU[Shared Audit File]
    end

    U --> O
    O --> A
    A --> D
    D --> P
    P --> I
    I --> C
    C --> V
    V --> R

    O -.-> S
    K -.-> O
    T -.-> SDLC

    U --> UI
    UI --> G
    G --> M
    M --> SG
    SG --> CV
    CV --> AP
    AP --> FO
    AP --> AU
    FO --> AU

    S -.-> APP
```

The two capabilities are complementary. The Agentic SDLC framework supports governed software development, while the original application provides a concrete documentation synchronization workflow.

## 13. Conclusion

The combined architecture provides a modular documentation synchronization application and a governed Agentic SDLC framework.

The application emphasizes deterministic proposal generation, explicit human approval, safe file operations, stale-content protection, and audit logging.

The Agentic SDLC framework provides specialist agent definitions, reusable skills, lifecycle governance, traceability, independent review, and evidence-based verification.

Together, these capabilities demonstrate how AI-assisted software development can be structured around controlled responsibilities, human decision-making, and verifiable engineering practices.