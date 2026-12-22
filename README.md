# Automated Documentation Sync – Governed Agentic SDLC Framework

## 1. Project Overview

Automated Documentation Sync is a Python-based application that detects source-code changes in a Git repository and generates corresponding documentation update proposals.

The application uses a human approval workflow to ensure that documentation changes are reviewed and validated before being applied.

The project has also been extended with a governed Agentic Software Development Life Cycle (SDLC) framework. This framework provides specialist agent definitions, reusable skills, lifecycle governance, traceability, validation rules, and human approval gates to support structured software development activities.

The project combines:

- Automated documentation synchronization.
- Agent-assisted software development lifecycle governance.
- Human-controlled approval and review.
- Automated testing and GitHub Actions validation.
- Traceability and evidence-based verification.

## 2. Key Features

### Automated Documentation Sync

- **Git Change Detection:** Detects staged, unstaged, and untracked source-code changes.
- **Documentation Mapping:** Maps changed source files to corresponding documentation files.
- **Suggestion Generation:** Generates deterministic, rule-based documentation update proposals.
- **Content Validation:** Validates proposed documentation before approval.
- **Human Approval:** Allows reviewers to approve or reject documentation proposals.
- **Safe File Operations:** Applies approved changes using controlled file-writing operations.
- **Audit Logging:** Records approval decisions and documentation application events in a shared JSONL audit file.
- **Error Handling:** Handles invalid files, stale proposals, unsafe paths, and application failures.

### Governed Agentic SDLC

- Eight structured SDLC phases.
- Ten agent definitions.
- Seven reusable skills.
- Central SDLC orchestration.
- Requirements and review traceability.
- Human approval gates.
- Git baseline and change-isolation safeguards.
- Automated agent and skill contract validation.

## 3. Eight SDLC Phases

| Phase | Activity |
|---|---|
| 1. Requirements Analysis | Analyze user stories, requirements, and acceptance criteria. |
| 2. Architecture Design | Design system components, integrations, and data flows. |
| 3. Design Review | Independently review architecture and design decisions. |
| 4. Implementation Planning | Prepare tasks, dependencies, and implementation plans. |
| 5. Implementation | Implement approved tasks with controlled changes. |
| 6. Code Review | Review implementation changes and record findings. |
| 7. Verification | Execute tests and verify implementation evidence. |
| 8. Pull Request Preparation | Prepare PR summaries, traceability information, and reviewer checklists. |

Human approval gates control important lifecycle transitions.

## 4. Specialist Agents

The framework contains ten agent definitions:

| Agent | Responsibility |
|---|---|
| Requirements Agent | Requirements analysis and documentation. |
| Architecture Agent | Architecture design and documentation. |
| Design Review Agent | Independent design evaluation. |
| Implementation Planning Agent | Task breakdown and planning. |
| Implementation Agent | Controlled implementation of approved tasks. |
| Code Review Agent | Independent code quality review. |
| Verification Agent | Test execution and evidence-based verification. |
| PR Agent | Pull request documentation and readiness assessment. |
| SDLC Orchestrator | Coordinates lifecycle activities and specialist responsibilities. |
| Documentation Sync Agent | Analyzes source changes and proposes documentation updates. |

Agent definitions are maintained in `.github/agents/`.

The agent definitions are configured for explicit user invocation and disable automatic model invocation. Their presence does not mean that agents execute automatically or that delegation has occurred.

## 5. Reusable Skills

The framework includes seven reusable skills:

| Skill | Purpose |
|---|---|
| SDLC Governance | Defines lifecycle gates, approvals, and governance rules. |
| SDLC Traceability | Maintains relationships between requirements, implementation, and verification evidence. |
| Git Baseline Safety | Defines safe Git inspection, baseline capture, and change isolation. |
| Review Findings | Structures review findings, remediation, and re-review. |
| Test Verification | Defines evidence-based testing and verification practices. |
| Document Quality | Defines documentation consistency and quality expectations. |
| Agent Contract Validator | Supports validation of agent and skill definitions. |

Skills are maintained in `.github/skills/`.

## 6. Agent Contract Validation

The project includes a Python-based validator that checks agent and skill definitions.

It verifies:

- Required metadata.
- Agent frontmatter fields.
- Boolean configuration values.
- Skill naming conventions.
- Required headings.
- Duplicate agent and skill names.

Run the validator:

```bash
python .github/skills/agent-contract-validator/validate_agents.py
```

Run the dedicated validator unit tests:

```bash
python -m pytest tests/test_agent_contract_validator.py -v
```

The validator performs read-only structural checks. A successful validation confirms that the checked definitions meet the implemented contract rules; it does not prove that agents or skills were executed.

## 7. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.13 | Application and validation scripts |
| Streamlit | Web application interface |
| Pytest | Automated testing |
| Git | Version control and source-change detection |
| GitHub Actions | Continuous integration |
| Markdown | Agent definitions, skills, and documentation |
| JSON | Configuration and structured data |
| JSON Lines | Audit logging |

## 8. Application Architecture

The original application contains six backend modules:

1. `change_detector.py` – Detects Git changes.
2. `documentation_mapper.py` – Maps changed source files to documentation.
3. `suggestion_generator.py` – Generates documentation proposals.
4. `content_validator.py` – Validates proposed documentation content.
5. `approval_service.py` – Manages human approval decisions and audit records.
6. `file_operations.py` – Safely applies approved documentation changes.

The Streamlit user interface is implemented in `app.py`.

The project also contains `main.py` at the repository root.

The Agentic SDLC framework is maintained separately under `.github/agents/` and `.github/skills/`.

## 9. Application Workflow

The documentation synchronization workflow follows these steps:

1. Configure the target Git project directory.
2. Detect staged, unstaged, and untracked source-code changes.
3. Map changed source files to documentation files.
4. Generate documentation update proposals.
5. Validate proposed documentation content.
6. Obtain human approval or rejection.
7. Apply approved documentation changes.
8. Record approval and application events in the audit log.

The suggestion generator uses deterministic, rule-based logic. It does not use an LLM to generate semantic documentation proposals.

The application does not automatically commit or push changes to Git.

## 10. GitHub Actions

Two GitHub Actions workflows are included:

- `.github/workflows/python-tests.yml` – Executes the Python application test suite.
- `.github/workflows/validate-agent-framework.yml` – Validates agent and skill contracts and runs validator unit tests.

These workflows provide automated checks during repository updates and pull requests.

## 11. Project Structure

```text
automated-documentation-sync/
│
├── app.py
├── main.py
├── README.md
├── requirements.txt
├── .gitignore
│
├── .github/
│   ├── agents/
│   │   ├── requirements.agent.md
│   │   ├── architecture.agent.md
│   │   ├── design-review.agent.md
│   │   ├── implementation-planning.agent.md
│   │   ├── implementation.agent.md
│   │   ├── code-review.agent.md
│   │   ├── verification.agent.md
│   │   ├── pr.agent.md
│   │   ├── sdlc-orchestrator.agent.md
│   │   └── documentation-sync-agent.agent.md
│   │
│   ├── skills/
│   │   ├── sdlc-governance/
│   │   ├── sdlc-traceability/
│   │   ├── git-baseline-safety/
│   │   ├── review-findings/
│   │   ├── test-verification/
│   │   ├── document-quality/
│   │   └── agent-contract-validator/
│   │       ├── SKILL.md
│   │       └── validate_agents.py
│   │
│   └── workflows/
│       ├── python-tests.yml
│       └── validate-agent-framework.yml
│
├── src/
│   ├── __init__.py
│   ├── change_detector.py
│   ├── documentation_mapper.py
│   ├── suggestion_generator.py
│   ├── content_validator.py
│   ├── approval_service.py
│   └── file_operations.py
│
├── tests/
│   ├── __init__.py
│   ├── test_agent_contract_validator.py
│   ├── test_approval_service.py
│   ├── test_change_detector.py
│   ├── test_content_validator.py
│   ├── test_documentation_mapper.py
│   ├── test_file_operations.py
│   └── test_suggestion_generator.py
│
├── docs/
│   └── architecture.md
│
└── .automated-doc-sync/
    └── audit.jsonl (generated at runtime)
```

The `.automated-doc-sync/` directory is generated at runtime inside the target project. Its audit file records approval decisions and documentation application events in a shared JSONL log.

## 12. Installation and Setup

Clone the repository:

```bash
git clone https://github.com/ArunNs00/automated-documentation-sync.git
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

## 13. Run the Application

Start the Streamlit application:

```bash
streamlit run app.py
```

Open the application in your browser:

```text
http://localhost:8501
```

Enter the target Git project directory and follow the documentation synchronization workflow.

## 14. Run Automated Tests

Execute the complete test suite:

```bash
python -m pytest -q
```

Latest verified local test results:

| Test Result | Count |
|---|---:|
| Passed | 279 |
| Skipped | 12 |
| Failed | 0 |
| Total | 291 |

Run the agent framework validator:

```bash
python .github/skills/agent-contract-validator/validate_agents.py
```

Latest recorded validator result:

- Agent files inspected: 10
- Skill files inspected: 7
- Errors: 0
- Warnings: 0
- Final outcome: PASS

The dedicated agent contract validator unit tests also passed: 6 passed.

## 15. Audit and Safety

The application maintains a shared audit file:

```text
.automated-doc-sync/audit.jsonl
```

It records:

- Human approval and rejection decisions.
- Documentation application events.
- Relevant application outcomes.

The application includes safety mechanisms such as:

- Path validation.
- Content hash verification.
- Symlink protection.
- UTF-8 validation.
- Atomic file replacement.
- Stale proposal protection.
- Audit logging and controlled error handling.

The Agentic SDLC framework adds governance safeguards:

- Human approval before important lifecycle transitions.
- Requirements and implementation traceability.
- Independent design and code reviews.
- Evidence-based verification.
- Git baseline protection.
- Controlled remediation and re-review.
- No unauthorized Git commits or pushes.
- No fabricated agent invocation or test evidence.

## 16. Future Enhancements

- Integration with external project-management tools.
- Support for additional documentation formats.
- Extended reporting and traceability dashboards.
- Further automation of lifecycle evidence collection.
- Additional integration testing for external tools and services.
- Optional AI-assisted documentation suggestions with appropriate validation and human approval.

## 17. Conclusion

Automated Documentation Sync demonstrates how a Python application can be extended with a governed Agentic SDLC framework.

By combining Git-based change detection, deterministic documentation proposals, content validation, human approval, safe file operations, specialist agent definitions, reusable skills, lifecycle governance, traceability, and automated validation, the project provides a foundation for safer and more consistent software development.

The project emphasizes controlled responsibilities, human decision-making, independent review, and verifiable engineering practices.
