
"""Detect text source files changed in a Git working tree."""

from __future__ import annotations

import codecs
import difflib
import os
import stat
import subprocess
import warnings
from pathlib import Path
from typing import Iterable


SUPPORTED_EXTENSIONS = {".py", ".json", ".yaml", ".yml", ".toml"}

EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
}


class GitCommandError(RuntimeError):
    """Raised when a Git command cannot be completed."""


UNMERGED_STATUSES = {
    "DD",
    "AU",
    "UD",
    "UA",
    "DU",
    "AA",
    "UU",
}


def _normalize_extensions(
    text_extensions: Iterable[str] | None,
) -> set[str]:
    """Return a normalized extension allowlist."""

    if text_extensions is None:
        return set(SUPPORTED_EXTENSIONS)

    normalized = set()

    for extension in text_extensions:
        extension = str(extension).strip().lower()

        if not extension:
            continue

        if not extension.startswith("."):
            extension = "." + extension

        normalized.add(extension)

    return normalized


def _is_excluded(file_path: str) -> bool:
    """Return True if a path belongs to an excluded directory."""

    path_parts = file_path.replace("\\", "/").split("/")

    return any(part in EXCLUDED_DIRECTORIES for part in path_parts)


def _is_supported_text_file(
    project_path: Path,
    file_path: str,
    extensions: set[str],
) -> bool:
    """Return True for an allowed, readable, non-binary text file.

    Permission and file-read errors emit a warning and do not stop the
    complete scan. Binary and invalid UTF-8 files are skipped quietly.
    """

    if _is_excluded(file_path):
        return False

    path = Path(file_path)

    if path.suffix.lower() not in extensions:
        return False

    original_path = project_path / path

    # Reject a symlink in the target or in any of its parent directories.
    current_path = project_path

    for part in path.parts:
        current_path = current_path / part

        if current_path.is_symlink():
            return False

    try:
        full_path = original_path.resolve(strict=False)
        full_path.relative_to(project_path)
    except (ValueError, OSError, RuntimeError):
        return False

    try:
        file_stat = full_path.stat()
    except PermissionError as error:
        warnings.warn(
            f"Permission denied while checking changed file "
            f"'{file_path}': {error}",
            RuntimeWarning,
            stacklevel=2,
        )
        return False
    except OSError as error:
        warnings.warn(
            f"Could not access changed file '{file_path}': {error}",
            RuntimeWarning,
            stacklevel=2,
        )
        return False

    if not stat.S_ISREG(file_stat.st_mode):
        return False

    try:
        with full_path.open("rb") as file:
            decoder = codecs.getincrementaldecoder("utf-8")(
                errors="strict"
            )

            while True:
                sample = file.read(8192)

                if not sample:
                    break

                if b"\x00" in sample:
                    return False

                try:
                    decoder.decode(sample)
                except UnicodeDecodeError:
                    return False

            try:
                decoder.decode(b"", final=True)
            except UnicodeDecodeError:
                return False

    except PermissionError as error:
        warnings.warn(
            f"Permission denied while reading changed file "
            f"'{file_path}': {error}",
            RuntimeWarning,
            stacklevel=2,
        )
        return False
    except OSError as error:
        warnings.warn(
            f"Could not read changed file '{file_path}': {error}",
            RuntimeWarning,
            stacklevel=2,
        )
        return False

    return True


def _change_type(status: str, untracked: bool) -> str:
    """Convert a porcelain status into a simple change type."""

    if untracked or "A" in status:
        return "added"

    return "modified"


def _decode_path(raw_path: bytes) -> str:
    """Decode a porcelain path using the operating system's file encoding."""

    return os.fsdecode(raw_path).replace("\\", "/")


def _parse_porcelain_records(
    output: bytes,
) -> list[tuple[str, str, str, bool, bool]]:
    """Parse Git porcelain v1 output and return status path records."""

    records: list[tuple[str, str, str, bool, bool]] = []

    if b"\0" in output:
        fields = output.split(b"\0")
        index = 0

        while index < len(fields):
            raw_record = fields[index]
            index += 1

            if not raw_record or len(raw_record) < 4:
                continue

            status = raw_record[:2].decode(
                "ascii",
                errors="replace",
            )

            raw_path = raw_record[3:]
            file_path = _decode_path(raw_path)

            staged = status[0] not in (" ", "?")
            unstaged = status[1] not in (" ", "?")
            untracked = status == "??"

            if untracked:
                staged = False
                unstaged = True

            records.append(
                (file_path, status, status, staged, unstaged)
            )

            # With -z, renamed/copied entries have a second source path.
            if "R" in status or "C" in status:
                if index < len(fields):
                    index += 1

        return records

    # Fallback parser for non-NUL-delimited porcelain output.
    for raw_record in output.decode(
        "utf-8",
        errors="surrogateescape",
    ).splitlines():

        if len(raw_record) < 4:
            continue

        status = raw_record[:2]
        file_path = raw_record[3:]

        staged = status[0] not in (" ", "?")
        unstaged = status[1] not in (" ", "?")

        if status == "??":
            staged = False
            unstaged = True

        records.append(
            (file_path, status, status, staged, unstaged)
        )

    return records


def _run_git(
    command: list[str],
    project_path: Path,
    operation: str,
) -> subprocess.CompletedProcess:
    """Run Git safely and convert startup and command failures."""

    try:
        result = subprocess.run(
            command,
            cwd=project_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError as error:
        raise GitCommandError(
            f"Could not start Git during {operation}: {error}"
        ) from error

    if result.returncode != 0:
        error_text = result.stderr.decode(
            "utf-8",
            errors="replace",
        ).strip()

        if not error_text:
            error_text = f"Git exited with status {result.returncode}"

        raise GitCommandError(
            f"Git {operation} failed: {error_text}"
        )

    return result


def _get_repository_root(project_path: Path) -> Path:
    """Return the canonical Git repository root or raise a clear error."""

    result = _run_git(
        ["git", "rev-parse", "--show-toplevel"],
        project_path,
        "repository lookup",
    )

    try:
        root_text = result.stdout.decode(
            "utf-8",
            errors="strict",
        ).strip()
    except UnicodeDecodeError as error:
        raise GitCommandError(
            "Git returned a repository path that is not valid UTF-8"
        ) from error

    if not root_text:
        raise GitCommandError(
            "Git returned an empty repository root"
        )

    try:
        return Path(root_text).resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise GitCommandError(
            f"Could not resolve the Git repository root: {error}"
        ) from error


def detect_changes(
    project_directory: str | os.PathLike[str],
    text_extensions: Iterable[str] | None = None,
) -> list[dict[str, str | bool]]:
    """
    Return text source files changed from HEAD in a Git working tree.

    text_extensions replaces the default allowlist. Pass None to use
    .py, .json, .yaml, .yml and .toml.

    Each record contains:
    - file_path: repository-relative POSIX path
    - change_type: "added" or "modified"
    - staged: whether the change is staged
    - unstaged: whether the change is unstaged
    """

    project_path = Path(project_directory).resolve()

    if not project_path.is_dir():
        raise GitCommandError(
            f"Project directory does not exist or is not a directory: "
            f"{project_path}"
        )

    project_path = _get_repository_root(project_path)

    result = _run_git(
        [
            "git",
            "status",
            "--porcelain=v1",
            "--untracked-files=all",
            "-z",
        ],
        project_path,
        "status",
    )

    extensions = _normalize_extensions(text_extensions)

    detected: dict[str, dict[str, str | bool]] = {}

    for file_path, status, _status_text, staged, unstaged in (
        _parse_porcelain_records(result.stdout)
    ):
        if not file_path:
            continue

        # Deleted, renamed and merge-conflict entries are outside
        # version-one scope. Copied files are handled normally.
        if "D" in status or "R" in status:
            continue

        if status in UNMERGED_STATUSES:
            continue

        file_path = file_path.replace("\\", "/").strip("/")

        if not file_path:
            continue

        if not _is_supported_text_file(
            project_path,
            file_path,
            extensions,
        ):
            continue

        untracked = status == "??"

        existing = detected.get(file_path)

        if existing is None:
            detected[file_path] = {
                "file_path": file_path,
                "change_type": _change_type(status, untracked),
                "staged": staged,
                "unstaged": unstaged,
            }
            continue

        existing["staged"] = bool(existing["staged"]) or staged
        existing["unstaged"] = bool(existing["unstaged"]) or unstaged

        if "A" in status or untracked:
            existing["change_type"] = "added"

    return list(detected.values())


def detect_git_changes(
    project_directory: str | os.PathLike[str],
    text_extensions: Iterable[str] | None = None,
) -> list[dict[str, str | bool]]:
    """Compatibility name for callers using a more explicit function name."""

    return detect_changes(project_directory, text_extensions)


def get_file_diff(
    project_directory: str | os.PathLike[str],
    file_path: str,
    text_extensions: Iterable[str] | None = None,
) -> str:
    """
    Return the actual Git diff for a changed text file.

    Includes staged and unstaged changes relative to HEAD.
    Also displays untracked files as newly added content.

    text_extensions uses the same allowlist rules as detect_changes().
    """

    project_path = Path(project_directory).resolve()

    if not project_path.is_dir():
        raise GitCommandError(
            f"Project directory does not exist or is not a directory: "
            f"{project_path}"
        )

    project_path = _get_repository_root(project_path)

    normalized_path = file_path.replace("\\", "/")
    relative_path = Path(normalized_path)

    # Reject absolute paths, parent traversal and empty paths.
    if (
        relative_path.is_absolute()
        or ".." in relative_path.parts
        or not normalized_path.strip()
    ):
        raise GitCommandError("Invalid file path")

    normalized_path = relative_path.as_posix()

    extensions = _normalize_extensions(text_extensions)

    if not _is_supported_text_file(
        project_path,
        normalized_path,
        extensions,
    ):
        raise GitCommandError(
            f"Unsupported or unsafe file: {normalized_path}"
        )

    # Get staged and unstaged differences against HEAD.
    result = _run_git(
        [
            "git",
            "diff",
            "--no-ext-diff",
            "--no-color",
            "--unified=3",
            "HEAD",
            "--",
            normalized_path,
        ],
        project_path,
        "diff retrieval",
    )

    if result.stdout:
        return result.stdout.decode(
            "utf-8",
            errors="replace",
        )

    # Git diff does not display untracked files.
    # A nonzero return code is expected for an untracked file.
    try:
        tracked = subprocess.run(
            [
                "git",
                "ls-files",
                "--error-unmatch",
                "--",
                normalized_path,
            ],
            cwd=project_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as error:
        raise GitCommandError(
            f"Could not start Git during tracked-file lookup: {error}"
        ) from error

    if tracked.returncode == 0:
        return ""

    # Represent an untracked file as newly added content.
    current_file = project_path / relative_path

    try:
        new_content = current_file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise GitCommandError(
            f"Could not read changed file: {error}"
        ) from error

    return "".join(
        difflib.unified_diff(
            [],
            new_content.splitlines(keepends=True),
            fromfile="/dev/null",
            tofile=f"b/{normalized_path}",
            n=3,
        )
    )
