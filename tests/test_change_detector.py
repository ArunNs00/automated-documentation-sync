"""Beginner-friendly tests for the Git change detector."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Iterable

import pytest

from src.change_detector import (
    GitCommandError,
    detect_changes,
    detect_git_changes,
    get_file_diff,
)


def run_git(repo: Path, *arguments: str, check: bool = True) -> subprocess.CompletedProcess:
    """Run a Git command inside an isolated test repository."""
    return subprocess.run(
        ["git", *arguments],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=check,
    )


def init_repo(repo: Path) -> None:
    """Create a small Git repository with one initial commit."""
    repo.mkdir()
    run_git(repo, "init", "-b", "main")
    run_git(repo, "config", "user.email", "test@example.com")
    run_git(repo, "config", "user.name", "Test User")


def commit_all(repo: Path, message: str = "initial commit") -> None:
    """Stage and commit the current files."""
    run_git(repo, "add", ".")
    run_git(repo, "commit", "--allow-empty", "-m", message)


def write_text(repo: Path, relative_path: str, content: str = "value = 1\n") -> Path:
    """Write a UTF-8 text file and create parent directories."""
    file_path = repo / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")
    return file_path


def status_result(repo: Path, porcelain: bytes) -> list:
    """Create fake subprocess results for repository-status tests."""
    root = subprocess.CompletedProcess(
        args=["git", "rev-parse", "--show-toplevel"],
        returncode=0,
        stdout=(str(repo) + "\n").encode("utf-8"),
        stderr=b"",
    )
    status = subprocess.CompletedProcess(
        args=["git", "status", "--porcelain=v1", "-z"],
        returncode=0,
        stdout=porcelain,
        stderr=b"",
    )
    return [root, status]


def test_no_changes_returns_empty_list(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    write_text(repo, "tracked.py")
    commit_all(repo)

    assert detect_changes(repo) == []


def test_untracked_supported_python_file_is_detected(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)
    write_text(repo, "new_module.py")

    assert detect_changes(repo) == [
        {
            "file_path": "new_module.py",
            "change_type": "added",
            "staged": False,
            "unstaged": True,
        }
    ]


def test_staged_added_file_is_detected(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)
    write_text(repo, "staged.py")
    run_git(repo, "add", "staged.py")

    assert detect_changes(repo) == [
        {
            "file_path": "staged.py",
            "change_type": "added",
            "staged": True,
            "unstaged": False,
        }
    ]


def test_unstaged_modified_file_is_detected(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    write_text(repo, "module.py", "old = True\n")
    commit_all(repo)
    write_text(repo, "module.py", "new = True\n")

    assert detect_changes(repo) == [
        {
            "file_path": "module.py",
            "change_type": "modified",
            "staged": False,
            "unstaged": True,
        }
    ]


def test_staged_and_unstaged_changes_are_merged(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    write_text(repo, "module.py", "old = 1\n")
    commit_all(repo)

    write_text(repo, "module.py", "staged = 1\n")
    run_git(repo, "add", "module.py")
    write_text(repo, "module.py", "unstaged = 1\n")

    assert detect_changes(repo) == [
        {
            "file_path": "module.py",
            "change_type": "modified",
            "staged": True,
            "unstaged": True,
        }
    ]


def test_deleted_file_is_excluded(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    deleted = write_text(repo, "deleted.py")
    commit_all(repo)
    deleted.unlink()

    assert detect_changes(repo) == []


def test_renamed_file_is_excluded(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    write_text(repo, "old name.py")
    commit_all(repo)
    run_git(repo, "add", "-A")
    run_git(repo, "mv", "old name.py", "new name.py")

    assert detect_changes(repo) == []


def test_copied_file_is_handled_as_a_detected_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    write_text(repo, "source.py")
    commit_all(repo)
    write_text(repo, "copied file.py")

    import src.change_detector as change_detector

    results = iter(status_result(repo, b"C  copied file.py\0source.py\0"))

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess:
        return next(results)

    monkeypatch.setattr(change_detector.subprocess, "run", fake_run)

    assert change_detector.detect_changes(repo) == [
        {
            "file_path": "copied file.py",
            "change_type": "modified",
            "staged": True,
            "unstaged": False,
        }
    ]


def test_binary_file_is_excluded(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)
    binary = repo / "binary.py"
    binary.write_bytes(b"print('test')\x00not-text")

    assert detect_changes(repo) == []


def test_invalid_utf8_file_is_excluded(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)
    invalid = repo / "invalid.py"
    invalid.write_bytes(b"\xff")

    assert detect_changes(repo) == []


def test_filename_with_spaces_is_supported(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)
    write_text(repo, "folder/my module.py")

    assert detect_changes(repo) == [
        {
            "file_path": "folder/my module.py",
            "change_type": "added",
            "staged": False,
            "unstaged": True,
        }
    ]


def test_unsupported_extensions_are_excluded(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)
    write_text(repo, "notes.txt")
    write_text(repo, "page.md")

    assert detect_changes(repo) == []


def test_custom_extensions_replace_default_allowlist(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)
    write_text(repo, "default.py")
    write_text(repo, "custom.md")

    assert detect_changes(repo, [".md"]) == [
        {
            "file_path": "custom.md",
            "change_type": "added",
            "staged": False,
            "unstaged": True,
        }
    ]


@pytest.mark.parametrize(
    "directory",
    [".venv", "__pycache__", ".git", ".pytest_cache", "node_modules"],
)
def test_excluded_directories_are_filtered(tmp_path: Path, directory: str) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)
    write_text(repo, f"{directory}/module.py")

    assert detect_changes(repo) == []


@pytest.mark.parametrize(
    "status",
    ["UU", "AA", "AU", "UA", "DD", "DU", "UD"],
)
def test_merge_conflict_statuses_are_excluded(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status: str,
) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    conflict_file = write_text(repo, "conflict.py")
    commit_all(repo)

    import src.change_detector as change_detector

    results = iter(status_result(repo, f"{status} conflict.py\0".encode("utf-8")))

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess:
        return next(results)

    monkeypatch.setattr(change_detector.subprocess, "run", fake_run)

    assert conflict_file.is_file()
    assert change_detector.detect_changes(repo) == []


def test_path_outside_repository_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    write_text(repo, "tracked.py")
    commit_all(repo)

    outside = tmp_path / "outside.py"
    outside.write_text("outside = True\n", encoding="utf-8")

    import src.change_detector as change_detector

    results = iter(status_result(repo, b" M ../outside.py\0"))

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess:
        return next(results)

    monkeypatch.setattr(change_detector.subprocess, "run", fake_run)

    assert change_detector.detect_changes(repo) == []


def test_invalid_git_directory_raises_git_command_error(tmp_path: Path) -> None:
    directory = tmp_path / "not-a-repository"
    directory.mkdir()

    with pytest.raises(GitCommandError, match="repository"):
        detect_changes(directory)


def test_git_status_command_failure_raises_git_command_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)

    import src.change_detector as change_detector

    root = subprocess.CompletedProcess(
        args=["git", "rev-parse", "--show-toplevel"],
        returncode=0,
        stdout=(str(repo) + "\n").encode("utf-8"),
        stderr=b"",
    )
    failed_status = subprocess.CompletedProcess(
        args=["git", "status"],
        returncode=128,
        stdout=b"",
        stderr=b"fatal: test Git failure",
    )
    results = iter([root, failed_status])

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess:
        return next(results)

    monkeypatch.setattr(change_detector.subprocess, "run", fake_run)

    with pytest.raises(GitCommandError, match="test Git failure"):
        change_detector.detect_changes(repo)


def test_permission_read_failure_warns_and_scan_continues(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)

    write_text(repo, "readable.py")
    write_text(repo, "blocked.py")

    import src.change_detector as change_detector

    original_open = Path.open

    def fake_open(path: Path, *args: object, **kwargs: object):
        if path.name == "blocked.py":
            raise PermissionError("test permission denied")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fake_open)

    with pytest.warns(RuntimeWarning, match="Permission denied"):
        records = detect_changes(repo)

    assert records == [
        {
            "file_path": "readable.py",
            "change_type": "added",
            "staged": False,
            "unstaged": True,
        }
    ]


def test_duplicate_records_are_merged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    write_text(repo, "duplicate.py")
    commit_all(repo)

    import src.change_detector as change_detector

    results = iter(
        status_result(
            repo,
            b"M  duplicate.py\0 M duplicate.py\0",
        )
    )

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess:
        return next(results)

    monkeypatch.setattr(change_detector.subprocess, "run", fake_run)

    assert change_detector.detect_changes(repo) == [
        {
            "file_path": "duplicate.py",
            "change_type": "modified",
            "staged": True,
            "unstaged": True,
        }
    ]

def test_custom_extension_file_diff_is_supported(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    commit_all(repo)

    write_text(repo, "custom.md", "custom = True\n")

    diff = get_file_diff(
        repo,
        "custom.md",
        text_extensions=[".md"],
    )

    assert "custom.md" in diff
    assert "+custom = True" in diff