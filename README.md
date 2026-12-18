# Automated Documentation Sync

## 1. Project Overview

Automated Documentation Sync is a Python-based application that detects source-code changes in a Git repository and generates corresponding documentation updates.

The application uses a human approval workflow to ensure documentation changes are reviewed and validated before being applied.

It provides a Streamlit web interface for managing the complete documentation synchronization process.

## 2. Key Features

- **Git Change Detection:** Detects staged, unstaged, and untracked source-code changes.
- **Documentation Mapping:** Maps source files to their corresponding documentation files.
- **Suggestion Generation:** Generates documentation update proposals.
- **Content Validation:** Validates proposed documentation before approval.
- **Human Approval:** Allows reviewers to approve or reject documentation proposals.
- **Safe File Operations:** Applies approved changes using safe file-writing operations.
- **Audit Logging:** Maintains records of approval decisions and documentation application activities.
- **Error Handling:** Handles invalid files, stale proposals, unsafe paths, and application failures.

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.13 | Backend development |
| Streamlit | Web application interface |
| Pytest | Automated testing |
| Git | Source-code change detection and version control |
| JSON | Documentation mapping configuration |
| JSON Lines | Audit logging |

## 4. Project Architecture

The application consists of six backend modules:

1. `change_detector.py` – Detects Git changes.
2. `documentation_mapper.py` – Maps changed source files to documentation.
3. `suggestion_generator.py` – Generates documentation proposals.
4. `content_validator.py` – Validates proposed documentation content.
5. `approval_service.py` – Manages human approval and audit records.
6. `file_operations.py` – Safely applies approved documentation changes.

The `app.py` file provides the Streamlit user interface.

## 5. Application Workflow

1. Configure the project directory.
2. Detect source-code changes.
3. Configure source-to-documentation mappings.
4. Generate documentation suggestions.
5. Validate proposed documentation.
6. Obtain reviewer approval or rejection.
7. Apply approved documentation changes.
8. Record application results in audit logs.

## 6. Project Structure

```text
automated-documentation-sync/
│
├── app.py
├── README.md
├── .gitignore
├── requirements.txt
│
├── src/
│   ├── change_detector.py
│   ├── documentation_mapper.py
│   ├── suggestion_generator.py
│   ├── content_validator.py
│   ├── approval_service.py
│   └── file_operations.py
│
├── tests/
│   └── test_*.py
│
├── docs/
│   └── app.md
│
└── .automated-doc-sync/
    ├── audit.jsonl
    └── application_audit.jsonl
```

The `.automated-doc-sync/` directory is generated at runtime and excluded from Git.

## 7. Installation

Clone the repository:

```bash
git clone <repository-url>
cd automated-documentation-sync
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 8. Run the Application

Start the Streamlit application:

```bash
streamlit run app.py
```

Open the application in your browser:

```text
http://localhost:8501
```

Enter the target Git project directory and follow the application workflow.

## 9. Run Automated Tests

Execute the complete test suite:

```bash
python -m pytest -q
```

Latest verified test results:

- Passed: 254
- Skipped: 12
- Failed: 0

## 10. Audit and Safety

The application maintains two audit logs:

- `audit.jsonl` – Records human approval and rejection decisions.
- `application_audit.jsonl` – Records documentation application results.

The application includes path validation, content hash verification, symlink protection, UTF-8 validation, and atomic file replacement.

## 11. Future Enhancements

- Integrate with GitHub pull requests.
- Support additional documentation formats.
- Add role-based reviewer access.
- Integrate AI-powered documentation suggestions.
- Add application history and reporting dashboards.

## 12. Conclusion

Automated Documentation Sync simplifies documentation maintenance by connecting Git change detection, documentation generation, content validation, human approval, and safe file operations into one workflow.

The project demonstrates Python development, test automation, Git integration, error handling, and workflow automation.