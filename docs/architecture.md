# Automated Documentation Sync – System Architecture

## 1. Introduction

Automated Documentation Sync is a Python-based application designed to generate documentation update proposals based on source-code changes in a Git repository.

The application follows a modular architecture with backend components and a Streamlit user interface.

The workflow ensures that documentation updates are generated, validated, reviewed, approved, and safely applied.

The application uses deterministic, rule-based proposal generation. It does not automatically execute source code or apply documentation changes without human approval.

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

### 9.1 Latest Local Test Results

| Test result | Count |
|---|---:|
| Passed | 273 |
| Skipped | 12 |
| Failed | 0 |
| Total | 285 |

**Latest local execution time:** 63.25 seconds seconds.

**Test execution command:**

```bash
python -m pytest -q
```

### 9.2 Continuous Integration Verification

The project uses GitHub Actions to execute automated tests on Ubuntu Linux with Python 3.13.

The latest verified workflow completed successfully, with all checks passing.

**Latest verified commit:** `8e0cb46`.

A cross-platform audit-locking issue identified during CI execution was corrected and subsequently verified by the successful workflow.

### 9.3 Manual Application Verification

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

Final demonstration evidence and project submission preparation remain as the next activities.