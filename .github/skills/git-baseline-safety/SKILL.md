---
name: git-baseline-safety
description: Defines safe Git inspection, baseline capture, change isolation, diff review, and authorization rules to protect existing repository work during agent-driven SDLC activities.
---

# Skill: Git Baseline Safety

## 1. Purpose

Protect the user's repository, existing source code, uncommitted changes, and Git history during Agentic SDLC activities.

All agents must follow these rules before implementation, review, verification, or Git delivery operations.

## 2. Core Safety Principles

- Preserve all existing user changes.
- Never assume the working tree is clean.
- Never overwrite unrelated modifications.
- Never discard uncommitted work.
- Never rewrite Git history without explicit authorization.
- Never commit or push without explicit authorization.
- Treat Git output as evidence, not as permission to modify files.

## 3. Repository Inspection

Before starting implementation or Git-related work, inspect:

```powershell
git status --short --branch
git branch --show-current
git log -1 --oneline
```

When relevant, also inspect:

```powershell
git remote -v
git diff --stat
git diff --cached --stat
```

Understand the current branch, latest commit, and working-tree state.

Do not assume that the current branch is `main`.

## 4. Baseline Capture

Before making implementation changes:

1. Record the current branch.
2. Record the latest commit identifier.
3. Inspect tracked modifications.
4. Inspect staged modifications.
5. Identify untracked files.
6. Identify unrelated user work.
7. Record the relevant baseline evidence.

A baseline is the reference point used to distinguish pre-existing changes from changes introduced during the current task.

Never classify existing user changes as agent-generated changes.

## 5. Change Isolation

When implementing an approved task:

- Modify only files required by the approved task.
- Preserve unrelated working-tree changes.
- Avoid broad replacement of existing files.
- Avoid changing project configuration without justification.
- Do not remove tests or documentation to make checks pass.
- Keep implementation changes focused and reviewable.

If an unrelated change blocks safe implementation, stop and report the issue.

## 6. Safe Git Inspection

Use read-only commands when inspecting repository state.

Examples:

```powershell
git status
git diff
git diff --cached
git diff --name-only
git diff --stat
git log --oneline -5
```

Inspect the full relevant diff before accepting implementation changes.

Do not assume a successful command means the changes are correct.

## 7. Destructive Operation Restrictions

Never execute the following without explicit user authorization:

```powershell
git reset --hard
git clean -fd
git checkout -- .
git restore .
git push --force
git rebase
```

Also avoid:

- Deleting branches.
- Rewriting published history.
- Removing user-created files.
- Overwriting existing changes.
- Force-updating remote branches.

If cleanup is necessary, explain the affected files and obtain authorization first.

## 8. Staging and Commit Safety

Before staging:

1. Inspect `git status`.
2. Identify the exact files to include.
3. Explain why each file belongs to the task.
4. Preserve unrelated staged changes.

Before committing:

- Obtain explicit user approval.
- Review the staged diff.
- Confirm tests and required checks.
- Use a clear and accurate commit message.

Never stage every file automatically with `git add .` when unrelated changes may exist.

## 9. Push and Pull Request Safety

Before pushing:

- Confirm the target branch.
- Confirm the intended remote.
- Confirm the commit being pushed.
- Obtain explicit user authorization.

Before creating or merging a Pull Request:

- Confirm the correct source and target branches.
- Review the change summary.
- Include actual verification evidence.
- Include known limitations.
- Obtain the required authorization.

Never force push or merge without explicit permission.

## 10. Implementation Failure Handling

If an implementation or test operation fails:

1. Capture the actual error.
2. Inspect the current Git status.
3. Identify files changed by the attempted operation.
4. Preserve the user's original work.
5. Report the failure and its impact.
6. Recommend a safe corrective action.

Do not automatically reset or restore files after failure.

## 11. Final Change Review

Before reporting implementation completion, inspect:

```powershell
git status --short --branch
git diff --stat
git diff
```

When staged changes exist, inspect:

```powershell
git diff --cached
```

Report:

- Files modified.
- Files added.
- Files deleted.
- Pre-existing changes preserved.
- Relevant test results.
- Remaining risks.
- Whether changes are committed or uncommitted.

Do not claim that changes are committed or pushed unless the operation was actually performed and verified.

## 12. Safety Completion Criteria

Git safety requirements are satisfied only when:

- The original baseline is understood.
- Existing user changes are preserved.
- Task-related changes are identifiable.
- Relevant diffs have been inspected.
- Destructive operations were avoided or explicitly authorized.
- Commit and push authorization requirements were respected.

The objective is to allow safe agent-assisted development without sacrificing user control or repository integrity.
