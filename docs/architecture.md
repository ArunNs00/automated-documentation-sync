# Automated Documentation Sync – System Architecture

## 1. Introduction

Automated Documentation Sync is a Python-based application designed to automate documentation updates based on source-code changes in a Git repository.

The application follows a modular architecture with backend components and a Streamlit user interface.

The workflow ensures that documentation updates are generated, validated, reviewed, approved, and safely applied.

## 2. High-Level Architecture

```mermaid
flowchart TD
    A[User] --> B[Streamlit UI - app.py]
    B --> C[Git Change Detector]
    C --> D[Documentation Mapper]
    D --> E[Suggestion Generator]
    E --> F[Content Validator]
    F --> G[Human Approval Service]
    G --> H{Decision}
    H -->|Approved| I[Safe File Operations]
    H -->|Rejected| J[Rejection Audit]
    I --> K[Updated Documentation]
    G --> L[Approval Audit Log]
    I --> M[Application Audit Log]
```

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

**Output:**

Documentation mapping results.

### 3.4 Suggestion Generator – suggestion_generator.py

**Responsibility:**

Generates documentation update proposals.

**Capabilities:**

- Reads source-code changes.
- Reads existing documentation.
- Generates proposed Markdown content.
- Creates proposal identifiers.
- Calculates original documentation hashes.
- Maintains proposal lifecycle information.

**Output:**

A collection of pending documentation proposals.

### 3.5 Content Validator – content_validator.py

**Responsibility:**

Validates documentation proposals before approval.

**Capabilities:**

- Checks required proposal fields.
- Verifies proposal status.
- Validates original content hashes.
- Checks UTF-8 encoding.
- Validates Markdown headings and code fences.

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
- Checks file paths and symlinks.
- Validates UTF-8 content.
- Checks file writability.
- Uses atomic file replacement.
- Supports independent batch processing.
- Records application audit results.

**Output:**

Application results indicating success or failure.

### 3.8 Audit Service

**Responsibility:**

Maintains audit records for proposal validation, reviewer decisions, cancellation and documentation application results.

**Capabilities:**

- Records proposal identifiers.
- Records validation results.
- Records approval and rejection decisions.
- Records cancellation events.
- Records application success and failure.
- Prevents source-code contents and secrets from being stored in audit records.

**Output:**

Audit records stored in JSON Lines format.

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
- Represents validation, approval and application results.

**Output:**

Consistent structured data shared between application components.

## 4. End-to-End Data Flow

The application follows this sequence:

1. The user provides a Git project directory.
2. The change detector identifies supported source-code changes.
3. The documentation mapper identifies related documentation files.
4. The suggestion generator creates documentation proposals.
5. The content validator checks the proposals.

The user can preview and download proposed Markdown content before or after approval.

6. The reviewer approves or rejects each proposal.
7. Approved proposals are passed to safe file operations.
8. The documentation file is updated.
9. Application results and audit records are generated.

Rejected proposals are not applied.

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

## 6. Audit Logging Architecture

The application maintains a local JSON Lines audit file.

**Location:**

```text
<selected-project>/.automated-doc-sync/audit.jsonl
```

**Audit records include:**

- Proposal ID.
- Target documentation file.
- Validation result.
- Approval or rejection decision.
- Cancellation information.
- Application result.
- Relevant error details.

**Security considerations:**

- Never store source-code contents in audit records.
- Never store secrets or environment variables.
- Retain audit records indefinitely by default.
- Do not automatically delete or rotate audit records in version one.

Audit operations are handled independently from the documentation update process.

## 7. Error Handling and Safety

The architecture includes the following safeguards:

- Invalid project directory detection.
- Git command failure handling.
- Invalid mapping configuration handling.
- Documentation content validation.
- Stale proposal detection.
- Path traversal protection.
- Symlink protection.
- File permission validation.
- Atomic file replacement.
- Audit logging failure handling.
- Independent proposal processing during batch operations.

## 8. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| User interface | Streamlit |
| Automated testing | Pytest |
| Version control | Git |
| Configuration | JSON |
| Audit storage | JSON Lines |
| Development environment | PyCharm |

## 9. Testing Strategy

The project uses Pytest to validate individual modules and application functionality.

The latest verified test execution:

- 254 passed
- 12 skipped
- 0 failed

Test execution command:

```bash
python -m pytest -q
```

## 10. Conclusion

The Automated Documentation Sync architecture separates change detection, documentation mapping, proposal generation, validation, human approval, and file operations into independent modules.

This modular approach improves maintainability, testability, safety, and reliability while reducing manual documentation maintenance.