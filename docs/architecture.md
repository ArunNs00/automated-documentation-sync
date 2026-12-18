
# Automated Documentation Sync - Architecture

## 1. Architecture Overview

The application follows a modular Python architecture.
Streamlit provides the user interface, while individual
Python modules handle Git access, change detection, mapping,
generation, validation, file safety, approval, configuration,
shared data models, and audit recording.

## 2. Components

### 2.1 User Interface - app.py
- Display the application dashboard.
- Allow users to select and validate a project directory.
- Display detected source changes.
- Report missing documentation mappings.
- Show original and proposed documentation.
- Display validation results and errors.
- Collect explicit individual approval or rejection for each document.
- Allow approved content to be downloaded.

### 2.2 Git Adapter
File: `src/git_adapter.py`

Responsibilities:
- Read repository status and differences using Git status porcelain
  output.
- Detect staged, unstaged, and untracked changes consistently.
- Compare the working tree against HEAD.
- Use porcelain classification to exclude deleted and renamed files.
- Return structured file-change information to the change detector.
- Report invalid repositories and Git errors safely.

### 2.3 Change Detector
File: `src/change_detector.py`

Responsibilities:
- Identify staged, unstaged, and untracked text source files.
- Explicitly skip deleted, renamed, and binary files.
- Apply the default allowlist: `.py`, `.json`, `.yaml`, `.yml`, and
  `.toml`.
- Read additional text extensions from `config.py`.
- Ignore `.venv`, `__pycache__`, `.git`, `.pytest_cache`, and
  `node_modules`.
- Return structured change records using shared models.

### 2.4 Documentation Mapper
File: `src/documentation_mapper.py`

Responsibilities:
- Map each source file to exactly one Markdown file.
- Use exact source-path-to-document-path mappings supplied by `config.py`.
- Reject duplicate source mappings and conflicting target mappings.
- Report missing or unreadable documentation.
- Never create missing documentation files.

### 2.5 Suggestion Generator
File: `src/suggestion_generator.py`

Responsibilities:
- Generate proposed Markdown updates.
- Use deterministic Python rules in version one.
- Preserve existing content where possible.
- Treat original files as read-only and never modify them during generation.

### 2.6 Content Validator
File: `src/content_validator.py`

Responsibilities:
- Validate Markdown content.
- Check that proposed content is not empty.
- Check required sections where applicable.
- Return structured validation results and errors.
- Reject every invalid suggestion before approval or application.

### 2.7 Approval Service
File: `src/approval_service.py`

Responsibilities:
- Accept approval or rejection for an individual proposal.
- Reject unvalidated proposals and stale proposals.
- Coordinate safe target validation and file application.
- Apply only validated, approved, and non-stale changes.
- Leave rejected proposals unchanged.
- Never automatically commit or push to GitHub.

### 2.8 File Operations
File: `src/file_operations.py`

Responsibilities:
- Resolve project and target paths and reject invalid locations.
- Canonically resolve project and target paths and reject locations
  outside the selected project directory.
- Validate the target file and every parent directory.
- Reject absolute, parent-relative, and unsafe symlink paths.
- Reject symlinks anywhere in the target path chain.
- Read text files safely and report encoding or permission errors.
- Store the original target content hash when generating a proposal.
- Compare the current target content hash immediately before writing.
- Reject updates when the target content changed.
- Perform safe UTF-8 atomic file replacement for approved updates.
- Check target writability before replacement.
- Preserve the original file if a write fails.

### 2.9 Configuration
File: `src/config.py`

Responsibilities:
- Store exact source-to-Markdown mappings.
- Reject duplicate or conflicting mappings.
- Store excluded folders and the configurable text-file allowlist.
- Provide `.py`, `.json`, `.yaml`, `.yml`, and `.toml` defaults.
- Provide configuration defaults for the beginner-friendly version one.
- Keep mapping and exclusion data out of individual service logic.

### 2.10 Shared Models
File: `src/models.py`

Responsibilities:
- Define structured objects for source changes, documentation mappings,
  proposals, validation results, approval decisions, audit entries,
  and application outcomes.
- Include proposal lifecycle states: `PENDING`, `VALIDATED`, `APPROVED`,
  `REJECTED`, `STALE`, `CANCELED`, `SUCCEEDED`, and `FAILED`.
- Store the original target content hash with each proposal.
- Use consistent types across Streamlit and service modules.

### 2.11 Audit Service
File: `src/audit_service.py`

Responsibilities:
- Record proposal ID, target document, validation result,
  approval or rejection, and application result.
- Record failures and cancellation details when they occur.
- Append records to one local JSON Lines audit file.
- Store records at
  `<selected-project>/.automated-doc-sync/audit.jsonl`.
- Retain records indefinitely by default. Version one does not rotate,
  purge, or truncate audit records automatically.
- Never write source-code content or secrets to audit records.
- Keep audit records independent from original documentation updates.

## 3. Application Workflow

1. User selects a project directory.
2. Git adapter reads status porcelain and compares staged, unstaged,
   and untracked paths with HEAD.
3. Change detector applies the text allowlist and exclusion rules.
4. The detector explicitly ignores deleted, renamed, and binary files.
5. Documentation mapper finds exactly one configured document per source.
6. Duplicate or conflicting mappings are rejected.
7. Missing documentation is reported and no file is created.
8. Suggestion generator creates proposals without modifying originals.
9. Content validator validates every suggestion.
10. A valid proposal becomes `VALIDATED`; an invalid proposal cannot be
    approved.
11. UI displays original content, proposed content, validation results,
    and individual approval controls.
12. Approved proposals become `APPROVED`; rejected proposals become
    `REJECTED`.
13. File operations recheck canonical paths, symlinks, writability,
    UTF-8 encoding, and the original content hash.
14. Approved documents are applied individually using atomic replacement.
15. Successful proposals become `SUCCEEDED`; stale proposals become
    `STALE`; write failures become `FAILED`.
16. The audit service records every lifecycle change and application
    result.
17. If a write fails, keep earlier successes and cancel or leave pending
    the remaining unapplied proposals. Never report whole-operation success.
18. User cancellation records `CANCELED` for unapplied proposals and does
    not roll back successful updates.

## 4. Data Flow

Git Working Tree + HEAD
    -> Git Adapter
    -> Change Detector
    -> Models
    -> Documentation Mapper
    -> Suggestion Generator
    -> Content Validator
    -> Human Approval (individual proposal decision)
    -> Approval Service
    -> File Operations
    -> Atomic Update of Approved Markdown Files
    -> Audit Service

## 5. Safety and Security

- No original documentation changes before approval.
- File operations must resolve project and target paths before use.
- Reject target paths outside the selected project directory.
- Reject symlinks and parent-relative paths that can escape the project.
- Reject invalid, missing, unreadable, or stale target files.
- Revalidate every suggestion immediately before application.
- Apply updates only through atomic file replacement.
- Rejected, invalid, stale, and canceled proposals must not change originals.
- Validate canonical target and parent paths and reject every symlink.
- Store and compare the original target content hash before writing.
- Check writability before applying a proposal.
- Reject invalid UTF-8 or unsupported text encoding without replacement.
- Do not execute source-code files.
- Do not expose environment variables or secrets.
- Do not automatically commit or push changes.

## 6. Technology Stack

- Python 3.13
- Streamlit
- Pytest
- Git
- GitHub Actions

Pandas is not required because the version-one design has no dashboard or
tabular data-processing responsibility that needs it.

## 7. Testing Strategy

- Unit-test each service and the file-operation boundary with Pytest.
- Use temporary project directories and isolated test Markdown files.
- Test Git adapter behavior for staged, unstaged, and untracked text files.
- Test explicit skipping of deleted, renamed, binary, and excluded files.
- Test status porcelain handling for mixed staged and unstaged states.
- Test the default text allowlist and configurable allowlist additions.
- Test configurable exact mappings, duplicate mappings, conflicts,
  and missing documentation reporting.
- Test deterministic generation and verify originals are unchanged.
- Test invalid, empty, and malformed suggestions.
- Test approval and rejection for individual documents.
- Test every proposal lifecycle state and invalid state transitions.
- Test attempts to apply unvalidated, stale, canceled, or unsafe proposals.
- Test original-content hash changes and stale proposal rejection.
- Test absolute paths, parent-relative paths, symlinks, parent-directory
  symlinks, and project roots.
- Test permission errors, UTF-8 encoding failures, missing files,
  failed writes, cancellation, and atomic-write fallback behavior.
- Test partial-write failures and verify earlier successes remain applied.
- Test JSON Lines audit persistence without source-code content or secrets.
- Test audit entries for proposal ID, target, validation, decision,
  and application result.

## 8. Error Handling

- **Permission error:** Report the failure and leave the original file
  unchanged. Mark the proposal `FAILED`.
- **Encoding error:** Report the unreadable text and do not guess or
  rewrite the file. Mark the proposal `FAILED` if generation or application
  cannot complete safely.
- **Missing file:** Report the source or target file and stop its proposal.
- **Cancellation:** Mark unapplied proposals `CANCELED`, record cancellation,
  and leave unapplied original files unchanged.
- **Failed write:** Preserve the original target and report a failed
  application result as `FAILED`. Keep earlier successful updates.
- **Stale file:** Refuse application and require proposal regeneration.
- **Invalid suggestion:** Block approval and application in the validator
  and approval service.

## 9. Future Enhancements

- AI-assisted documentation suggestions.
- GitHub pull request integration.
- Support for multiple documentation formats.
- Support for deleted, renamed, and binary files.
