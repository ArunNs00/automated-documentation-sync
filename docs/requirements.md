
# Automated Documentation Sync

## 1. Objective
Build a Python web application that detects source-code
changes in a selected Git project and proposes corresponding
Markdown documentation updates.

## 2. Functional Requirements

- FR-01: Compare the selected project working tree against HEAD and
  detect staged changes, unstaged changes, and untracked text source
  files using Git status porcelain output.
- FR-02: Use Git status porcelain classification to skip deleted,
  renamed, and binary files in version one.
- FR-03: Support source files with these default text-file extensions:
  `.py`, `.json`, `.yaml`, `.yml`, and `.toml`. Support additional
  extensions through a configurable text-file allowlist.
- FR-04: Exclude `.venv`, `__pycache__`, `.git`, `.pytest_cache`, and
  `node_modules`. Skip binary files even if their extension appears in
  the text-file allowlist.
- FR-05: Map source files to exactly one Markdown document using
  configurable exact source-path-to-document-path mappings.
- FR-06: Reject duplicate or conflicting mappings. Report missing
  documentation without creating the missing file automatically.
- FR-07: Generate proposed Markdown updates using deterministic Python
  rules. Generation must not modify original documentation.
- FR-08: Preserve existing Markdown content where possible and clearly
  present the original and proposed content.
- FR-09: Validate every proposed update before it can be approved or
  applied. An invalid proposal must be displayed as invalid and must
  not be available for approval or application.
- FR-10: Require explicit individual approval for each target document.
- FR-11: Rejected suggestions must leave the original target document
  unchanged.
- FR-12: Apply only proposals that have passed validation and have
  received explicit individual approval.
- FR-13: Allow users to download proposed document content before or
  after approval.
- FR-14: Record an audit entry for every proposal containing the
  proposal ID, target document, validation result, approval or rejection
  decision, and application result.
- FR-15: Store audit entries in a local JSON Lines file at
  `<selected-project>/.automated-doc-sync/audit.jsonl`. Retain audit
  records indefinitely by default and do not automatically delete or
  rotate them in version one. Never store source-code contents or
  secrets in audit records.
- FR-16: Canceling a review must record cancellation in the audit log
  and must not roll back updates that were already applied successfully.
- FR-17: Track each proposal with one lifecycle state: `PENDING`,
  `VALIDATED`, `APPROVED`, `REJECTED`, `STALE`, `CANCELED`, `SUCCEEDED`,
  or `FAILED`.
- FR-18: Never execute source-code files or expose environment variables
  or secrets.

## 3. Non-Functional Requirements

- NFR-01: Use a modular Python architecture with separate Git,
  mapping, generation, validation, file-operation, approval, audit,
  configuration, and data-model responsibilities.
- NFR-02: Provide a simple Streamlit interface compatible with Python
  3.13.
- NFR-03: Maintain automated unit and integration test coverage using
  Pytest.
- NFR-04: Never overwrite documentation without an approved,
  validated proposal.
- NFR-05: Resolve and validate every target path before reading or
  writing. Reject absolute and parent-relative paths. Validate the target
  and every parent directory, resolve canonical paths, and reject
  symlinks or any location outside the selected project directory.
- NFR-06: Store the original target document content hash when a proposal
  is generated. Compare the current hash immediately before writing.
  A stale proposal must not be applied and must become `STALE`.
- NFR-07: Use safe atomic file replacement with UTF-8 text encoding when
  applying an approved
  update.
- NFR-08: Handle missing files, invalid input, permission errors,
  encoding errors, canceled reviews, and failed writes safely and
  clearly.
- NFR-09: The application must not automatically create Git commits or
  push changes to GitHub.
- NFR-10: Check target writability before applying an update. Report
  permission errors clearly and leave the original file unchanged.
- NFR-11: Reject unsupported encodings safely. Read and write UTF-8
  text without silently replacing invalid characters.
- NFR-12: Apply approved documents individually. If one write fails,
  keep previous successful updates, mark that proposal `FAILED`, and
  record remaining work as `CANCELED` or leave it `PENDING`. Never report
  the whole operation as successful.

## 4. Technology Stack

- Python 3.13
- Streamlit
- Pytest
- Git
- GitHub Actions

## 5. Scope Limitations

- No automatic Git commit or push.
- No automatic documentation updates without approval.
- No paid external AI API dependency in version one.
- No support for deleted, renamed, or binary source files in version one.
- No automatic creation of missing Markdown documents.
- No pull request integration in version one.

## 6. Error Handling

- **Missing files:** Report the missing source or target file and stop
  the affected proposal. Do not create or overwrite files.
- **Permission errors:** Report that the project or target is not
  writable, mark the proposal `FAILED`, and leave the original file
  unchanged.
- **Encoding errors:** Report the file encoding failure and do not
  attempt to guess or silently replace invalid characters.
- **Invalid project directory:** Reject directories that do not exist,
  are not readable, or are not Git repositories with a readable HEAD.
- **Canceled review:** Record cancellation in the audit log and mark
  unapplied proposals `CANCELED`. Do not roll back successful individual
  updates.
- **Failed write:** Preserve the original file, report the failure, and
  mark the proposal `FAILED`.
- **Stale file:** Refuse the application attempt, mark the proposal
  `STALE`, and require the proposal to be regenerated or the target file
  reviewed again.
- **Duplicate or conflicting mappings:** Reject configuration loading
  and report the conflicting source and target paths. Do not generate
  documentation updates until mappings are corrected.
- ## 7. User Story

As a software developer or QA engineer,
I want to detect changes in source-code files and receive
corresponding Markdown documentation update proposals,
so that technical documentation remains synchronized
with the source code while retaining human approval.
## 8. Acceptance Criteria

- Detect staged, unstaged, and supported untracked source files.
- Ignore deleted, renamed, and binary files in version one.
- Map each supported source file to exactly one Markdown document.
- Generate deterministic documentation proposals.
- Preserve existing documentation content where possible.
- Validate proposals before approval.
- Allow individual approval and rejection.
- Never apply rejected or unapproved proposals.
- Detect stale documentation before writing.
- Apply approved changes safely.
- Maintain audit records for proposal decisions and operations.
- Handle missing files, invalid paths, encoding errors,
  permission errors, and failed writes safely.
- Pass the automated Pytest suite.

