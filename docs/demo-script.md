# Automated Documentation Sync – Capstone Demo Script

## 1. Introduction (1 minute)

Good morning everyone.

Today, I am presenting my capstone project, **Automated Documentation Sync**.

In software development, source code changes frequently. However, the related technical documentation is not always updated at the same time.

This creates a gap between the actual implementation and its documentation. Developers and testers may spend additional time identifying which documents need updates and checking whether the documentation is still accurate.

To address this problem, I developed an application that detects source-code changes, identifies related documentation, generates documentation update proposals, validates the proposed content, and allows users to approve or reject changes before applying them.

The main objective is to reduce manual documentation maintenance while keeping developers in control of the final updates.

## 2. Business Problem and Solution (1 minute)

The project addresses four main challenges:

1. Developers must manually identify changes in source code.
2. Related documentation can become outdated.
3. Preparing documentation updates takes additional effort.
4. Applying documentation changes without proper review can introduce errors.

My solution provides a structured workflow:

- Detect source-code changes.
- Map changed files to related documentation.
- Generate documentation update proposals.
- Validate the proposed content.
- Request human approval.
- Apply approved updates.
- Maintain an audit history.

The application does not automatically modify documentation without approval.

## 3. Technology Stack (1 minute)

The project uses the following technologies:

- **Python 3.13:** Main programming language.
- **Streamlit:** User interface.
- **Git:** Source-code change detection.
- **Pytest:** Automated testing.
- **GitHub:** Source-code repository and version control.
- **GitHub Actions:** Continuous integration.
- **Markdown:** Project documentation and update proposals.

I developed and tested the project using PyCharm.

The application follows a modular Python architecture, where each major responsibility is implemented separately.

## 4. Architecture and Modules (1.5 minutes)

The application is divided into the following modules:

### Change Detector

Detects staged, unstaged, and untracked Git changes by comparing the working tree against the current HEAD.

### Documentation Mapper

Maps changed source files to their corresponding documentation files.

### Suggestion Generator

Creates documentation update proposals based on the detected changes and mapping rules.

### Content Validator

Checks whether the proposed documentation content satisfies the validation rules.

### Approval Service

Manages approval and rejection decisions and records approval events in the audit log.

### File Operations

Safely applies approved documentation proposals and records application results.

### Streamlit Application

Provides the user interface to interact with the complete workflow.

Each module has a separate responsibility, making the application easier to maintain and test.

## 5. GitHub Copilot Customizations (1.5 minutes)

An important part of this capstone is preparing the project for GitHub Copilot-assisted development.

I created project-level Copilot customization files under the `.github` directory.

These include:

- `copilot-instructions.md` – Provides project-wide instructions.
- A custom Documentation Sync Agent.
- Python-specific coding instructions.
- Testing-specific instructions.
- Requirements analysis prompt.
- Architecture review prompt.
- Implementation planning prompt.
- Code review prompt.
- Test verification prompt.

The purpose of these customizations is to provide consistent project context and reusable instructions for development activities.

I verified that the custom agent and prompt files were recognized in the PyCharm Copilot interface.

**Important:** Actual execution of the custom agent and prompts is still pending because my GitHub Copilot monthly usage quota was exhausted during this development period. I have documented this limitation rather than claiming that Copilot executed reviews or generated results.

## 6. Live Application Demonstration (3 minutes)

Now I will demonstrate the application workflow.

### Step 1 – Launch the application

Open the project in PyCharm.

Open the PyCharm Terminal and run:

```powershell
streamlit run app.py
```

The Streamlit application opens in the browser.

### Step 2 – Detect source-code changes

The application checks the selected Git project and identifies source-code changes.

It can detect staged changes, unstaged changes, and untracked files.

The purpose is to identify which source files have changed since the current HEAD.

### Step 3 – Map documentation

After detecting changes, the application identifies related Markdown documentation.

For example:

- `app.py` maps to `docs/app.md`.
- `src/change_detector.py` maps to `docs/change_detector.md`.
- `src/documentation_mapper.py` maps to `docs/documentation_mapper.md`.

This mapping helps identify which documentation may require an update.

### Step 4 – Generate suggestions

The application generates documentation update proposals.

The interface displays the original documentation and the proposed documentation separately.

Users can review the differences and download the original and proposed Markdown files.

The suggestions are generated using deterministic project rules and templates. This is not an autonomous AI code-understanding engine.

### Step 5 – Validate the proposal

The content validator checks the proposed documentation against the configured validation rules.

A proposal must pass validation before it can proceed through the approval workflow.

### Step 6 – Approve or reject

The user can review the proposal and choose to approve or reject it.

The approval service records the decision and reviewer information.

A rejected proposal is not applied.

### Step 7 – Apply approved documentation

Only approved proposals can be applied.

The file operations module performs the update using safety checks and records the application result.

The application also maintains an audit log so that approval and application events can be reviewed.

This completes the documentation synchronization workflow.

## 7. Testing and Verification (1.5 minutes)

Testing is an important part of this project.

I implemented automated tests using Pytest for the application modules.

The test coverage includes:

- Git change detection.
- Documentation mapping.
- Suggestion generation.
- Content validation.
- Approval and rejection.
- Audit logging.
- Safe file operations.
- Error handling and failure scenarios.

The latest recorded local Windows test result was:

**273 passed, 0 failed, 12 skipped.**

The latest inspected GitHub Actions Linux run reported:

**284 passed, 0 failed, 1 skipped.**

The different results reflect platform-specific test behavior and test execution environments.

The verification results are documented in `docs/verification-report.md`.

The project also uses GitHub Actions to run automated tests when changes are pushed to the repository.

## 8. Security and Reliability (1 minute)

The project includes several safety measures.

- Path validation helps prevent unsafe file access.
- Symlink checks help protect files outside the intended project area.
- Stale proposal checks help prevent applying outdated suggestions.
- Atomic file replacement helps reduce the risk of incomplete updates.
- File locking helps coordinate audit operations.
- Approval is required before applying documentation changes.
- Audit records preserve approval and application history.

These controls help make the documentation update process safer and more traceable.

## 9. Business Benefits and Limitations (1 minute)

### Business Benefits

The project provides several benefits:

1. Reduces manual effort in identifying related documentation.
2. Provides a repeatable documentation update workflow.
3. Encourages documentation maintenance alongside source-code changes.
4. Keeps human reviewers involved in update decisions.
5. Provides auditability for approval and application activities.
6. Supports automated testing through CI.

### Current Limitations

There are also some limitations:

- Documentation mapping currently depends on configured rules.
- Suggestions are deterministic and template-based.
- Complex semantic changes may require manual interpretation.
- GitHub Copilot customizations have been prepared and discovery-checked, but actual execution remains pending due to the usage quota.

## 10. Future Enhancements (45 seconds)

Possible future enhancements include:

- More advanced semantic analysis of source-code changes.
- Configurable documentation mapping rules.
- Integration with pull request workflows.
- Additional validation rules.
- Improved reporting and audit-log visualization.
- Executing and evaluating the custom Copilot agent and prompts when usage is available.

## 11. Conclusion (30 seconds)

To conclude, Automated Documentation Sync provides a structured approach to keeping technical documentation aligned with source-code changes.

It combines Git-based change detection, documentation mapping, proposal generation, content validation, human approval, safe file operations, automated testing, and audit logging.

The key principle is that documentation updates should be easier to prepare, but final control should remain with the human reviewer.

Thank you for your time. I am happy to answer any questions.

---

## Presentation Checklist

Before the final demonstration:

- [ ] Confirm the latest GitHub repository changes are pushed.
- [ ] Run the application using `streamlit run app.py`.
- [ ] Demonstrate source-code change detection.
- [ ] Demonstrate documentation mapping.
- [ ] Generate and review a proposal.
- [ ] Demonstrate content validation.
- [ ] Demonstrate approval and rejection.
- [ ] Demonstrate applying an approved proposal.
- [ ] Show the audit log.
- [ ] Show the Pytest results.
- [ ] Show the successful GitHub Actions run.
- [ ] Show the `.github` Copilot customization files.
- [ ] Explain honestly that Copilot prompt and agent execution is pending.
