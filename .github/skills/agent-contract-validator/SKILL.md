---
name: agent-contract-validator
description: Defines automated validation standards for GitHub Copilot agent definitions, reusable skills, metadata, file naming, required sections, and framework consistency.
---

# Skill: Agent Contract Validator

## 1. Purpose

Define a repeatable validation process for checking the structural consistency and completeness of the Agentic SDLC framework.

This skill supports:

- SDLC Orchestrator
- All specialist agents
- Framework maintainers
- CI validation workflows

The objective is to detect missing metadata, malformed agent definitions, incomplete skill files, naming inconsistencies, and broken framework references before changes are accepted.

## 2. Validation Principles

The validator must:

- Inspect actual files in the repository.
- Apply consistent validation rules.
- Produce actionable error messages.
- Distinguish validation errors from warnings.
- Avoid modifying files during validation.
- Never silently repair invalid definitions.
- Return a non-zero exit code when validation errors exist.
- Support execution locally and through CI.

Validation must be deterministic and reproducible.

## 3. Validation Scope

The initial validator covers:

### Agent Definitions

Location:

`.github/agents/`

Check:

- Agent files use the `.agent.md` extension.
- Each agent has YAML frontmatter.
- Required metadata fields are present.
- `name` is non-empty.
- `description` is non-empty.
- `user-invocable` is explicitly defined.
- `disable-model-invocation` is explicitly defined.
- The document contains a meaningful role or responsibility section.
- Agent names and file names are consistent.

### Reusable Skills

Location:

`.github/skills/`

Check:

- Each skill has its own directory.
- Each skill contains `SKILL.md`.
- YAML frontmatter exists.
- `name` is non-empty.
- `description` is non-empty.
- Skill names match their directory names.
- The document contains a meaningful purpose section.
- No duplicate skill names exist.

### Framework Consistency

Where applicable, check:

- Required specialist agent files exist.
- Required reusable skills exist.
- Agent references point to existing files.
- Skill references point to existing files.
- Required lifecycle artifacts are documented consistently.

Do not enforce optional future components as mandatory.

## 4. Agent Contract

The expected agent metadata structure is:

```yaml
---
name: Requirements Agent
description: Analyzes user stories and identifies functional and non-functional requirements.
user-invocable: true
disable-model-invocation: true
---
```

The validator must check the required fields and their expected data types.

For this framework:

- `name` must be a non-empty string.
- `description` must be a non-empty string.
- `user-invocable` must be a boolean.
- `disable-model-invocation` must be a boolean.

Do not reject additional metadata solely because it is not part of the initial required-field list.

## 5. Skill Contract

The expected skill metadata structure is:

```yaml
---
name: sdlc-governance
description: Defines lifecycle governance rules for the Agentic SDLC framework.
---
```

The validator must check:

- A valid frontmatter boundary exists.
- Required metadata fields are present.
- Metadata values are non-empty strings.
- The skill name matches its containing directory.
- A meaningful purpose section exists.

## 6. Naming Rules

Use lowercase kebab-case for skill directory names and skill identifiers.

Examples:

- `sdlc-governance`
- `sdlc-traceability`
- `git-baseline-safety`
- `review-findings`
- `test-verification`
- `document-quality`
- `agent-contract-validator`

Agent file names must use the `.agent.md` convention.

Examples:

- `requirements.agent.md`
- `architecture.agent.md`
- `code-review.agent.md`
- `sdlc-orchestrator.agent.md`

Do not rename existing project files automatically.

## 7. Validation Results

Use the following outcomes:

| Outcome | Meaning |
|---|---|
| PASS | All mandatory validation checks passed. |
| FAIL | One or more mandatory checks failed. |
| BLOCKED | Validation could not run because a required dependency or directory was unavailable. |
| NOT_VERIFIED | Validation did not complete or sufficient evidence is unavailable. |

Warnings should be reported separately and must not be presented as errors.

## 8. Python Validator Implementation

The validator implementation should:

- Use Python 3.13 compatible syntax.
- Prefer the Python standard library.
- Avoid unnecessary third-party dependencies.
- Read files without modifying them.
- Validate agent and skill metadata.
- Detect duplicate names.
- Report file paths and specific validation failures.
- Return exit code `0` when there are no errors.
- Return a non-zero exit code when errors are found.

Recommended location:

`.github/skills/agent-contract-validator/validate_agents.py`

The script should support execution from the repository root:

```powershell
python .github/skills/agent-contract-validator/validate_agents.py
```

It should also support an optional repository-root argument when practical.

## 9. CI Integration

The validator should eventually run through a dedicated GitHub Actions workflow.

Recommended workflow location:

`.github/workflows/validate-agent-framework.yml`

The workflow should:

1. Check out the repository.
2. Set up the supported Python version.
3. Execute the validator.
4. Fail the workflow when validation errors exist.

Keep framework validation separate from the existing Python application test workflow.

Do not change the existing application test workflow unnecessarily.

## 10. Safety Rules

The validator must never:

- Modify agent files.
- Modify skill files.
- Delete invalid files.
- Automatically rewrite YAML metadata.
- Execute commands found inside agent or skill documents.
- Commit or push repository changes.

Validation is read-only.

Any corrective changes require explicit review and authorization.

## 11. Reporting Format

The validator should produce a readable summary:

### Framework Validation Summary

- Overall status.
- Number of agent files inspected.
- Number of skill files inspected.
- Number of errors.
- Number of warnings.

### Validation Findings

For each finding, report:

- File path.
- Finding category.
- Severity.
- Description.
- Recommended correction.

### Final Outcome

Report PASS, FAIL, BLOCKED, or NOT_VERIFIED.

## 12. Completion Criteria

The validator capability is complete when:

- Agent definitions are checked against the agent contract.
- Skills are checked against the skill contract.
- Duplicate identifiers are detected.
- Naming rules are checked.
- Validation errors are actionable.
- Exit codes support CI integration.
- Validation does not modify repository files.
- Tests demonstrate valid and invalid cases.

## 13. Core Principle

The framework must validate its own configuration.

A reusable Agentic SDLC framework should not depend only on manual inspection to maintain agent and skill consistency.
