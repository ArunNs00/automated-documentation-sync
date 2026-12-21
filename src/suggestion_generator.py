"""Create deterministic documentation proposals from source and Markdown files."""

from __future__ import annotations

import hashlib
import os
import stat
import subprocess
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Iterable, Mapping


class SuggestionGenerationError(RuntimeError):
    """Raised when proposal input or project paths are invalid."""


def _project_path(project_directory: str | os.PathLike[str]) -> Path:
    """Return a validated project directory."""
    try:
        project_path = Path(project_directory).resolve(strict=False)

        if not project_path.is_dir():
            raise SuggestionGenerationError(
                f"Project directory does not exist or is not a directory: "
                f"{project_path}"
            )

        return project_path

    except SuggestionGenerationError:
        raise
    except (OSError, RuntimeError, TypeError, ValueError) as error:
        raise SuggestionGenerationError(
            f"Could not resolve project directory: {error}"
        ) from error


def _normalize_relative_path(value: object, description: str) -> str:
    """Normalize a project-relative path and reject unsafe paths."""
    if not isinstance(value, str):
        raise SuggestionGenerationError(f"{description} must be a string")

    if "\x00" in value:
        raise SuggestionGenerationError(
            f"{description} cannot contain a null character"
        )

    value = value.strip().replace("\\", "/")

    if not value:
        raise SuggestionGenerationError(f"{description} cannot be empty")

    posix_path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)

    if (
        posix_path.is_absolute()
        or windows_path.is_absolute()
        or windows_path.drive
    ):
        raise SuggestionGenerationError(
            f"{description} must be project-relative, not absolute or "
            f"drive-relative: {value}"
        )

    if ".." in posix_path.parts:
        raise SuggestionGenerationError(
            f"{description} cannot contain parent traversal: {value}"
        )

    normalized = posix_path.as_posix().strip("/")

    if not normalized or normalized == ".":
        raise SuggestionGenerationError(
            f"{description} cannot be empty"
        )

    return normalized


def _safe_path(project_path: Path, relative_path: str) -> Path:
    """Reject symlinks and paths outside the project directory."""
    current = project_path

    try:
        for part in PurePosixPath(relative_path).parts:
            current = current / part

            if current.is_symlink():
                raise SuggestionGenerationError(
                    f"Symlinks are not allowed for path: {relative_path}"
                )

        resolved = (project_path / relative_path).resolve(strict=False)
        resolved.relative_to(project_path)

        return resolved

    except SuggestionGenerationError:
        raise
    except ValueError as error:
        raise SuggestionGenerationError(
            f"Path resolves outside the project directory: {relative_path}"
        ) from error
    except (OSError, RuntimeError) as error:
        raise SuggestionGenerationError(
            f"Could not safely resolve path {relative_path}: {error}"
        ) from error


def _read_utf8_file(
    full_path: Path,
    relative_path: str,
    description: str,
) -> tuple[str, bytes]:
    """Read a regular UTF-8 text file without guessing invalid encodings."""
    try:
        file_stat = full_path.stat()

    except FileNotFoundError as error:
        raise FileNotFoundError(
            f"{description} file is missing: {relative_path}"
        ) from error

    except PermissionError as error:
        raise PermissionError(
            f"Permission denied reading {description.lower()} file "
            f"{relative_path}: {error}"
        ) from error

    except OSError as error:
        raise OSError(
            f"Could not inspect {description.lower()} file "
            f"{relative_path}: {error}"
        ) from error

    if not stat.S_ISREG(file_stat.st_mode):
        raise ValueError(
            f"{description} path is not a regular file: {relative_path}"
        )

    try:
        raw_content = full_path.read_bytes()

    except FileNotFoundError as error:
        raise FileNotFoundError(
            f"{description} file disappeared while reading: {relative_path}"
        ) from error

    except PermissionError as error:
        raise PermissionError(
            f"Permission denied reading {description.lower()} file "
            f"{relative_path}: {error}"
        ) from error

    except OSError as error:
        raise OSError(
            f"Could not read {description.lower()} file "
            f"{relative_path}: {error}"
        ) from error

    if b"\x00" in raw_content:
        raise ValueError(
            f"{description} file appears to be binary: {relative_path}"
        )

    try:
        text = raw_content.decode("utf-8")

    except UnicodeDecodeError as error:
        raise UnicodeDecodeError(
            error.encoding,
            error.object,
            error.start,
            error.end,
            f"{description} file is not valid UTF-8: {relative_path}",
        ) from error

    return text, raw_content


def _run_git(
    project_path: Path,
    arguments: list[str],
) -> subprocess.CompletedProcess[str]:
    """Run Git without invoking a shell."""
    try:
        return subprocess.run(
            ["git", *arguments],
            cwd=project_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    except (OSError, subprocess.SubprocessError) as error:
        raise SuggestionGenerationError(
            f"Could not execute Git command: {error}"
        ) from error


def _is_untracked_status(status_output: str) -> bool:
    """Return whether Git reports an untracked file."""
    return any(
        line[:2] == "??"
        for line in status_output.splitlines()
        if line
    )


def _build_untracked_diff(
    project_path: Path,
    source_path: str,
) -> str:
    """Build a new-file diff for an untracked source file."""
    source_full_path = _safe_path(project_path, source_path)

    source_content, _ = _read_utf8_file(
        source_full_path,
        source_path,
        "Source",
    )

    diff_lines = [
        "--- /dev/null",
        f"+++ b/{source_path}",
        "@@ New file @@",
    ]

    diff_lines.extend(
        f"+{line}"
        for line in source_content.splitlines()
    )

    return "\n".join(diff_lines)


def _get_source_diff(
    project_path: Path,
    source_path: str,
) -> str:
    """Retrieve tracked and untracked source-code differences from Git."""
    # Confirm that the selected directory belongs to a Git repository.
    repository_result = _run_git(
        project_path,
        ["rev-parse", "--is-inside-work-tree"],
    )

    if repository_result.returncode != 0:
        raise SuggestionGenerationError(
            "The selected project is not inside a valid Git repository."
        )

    # Check whether the repository has an initial commit.
    head_result = _run_git(
        project_path,
        ["rev-parse", "--verify", "HEAD"],
    )

    if head_result.returncode != 0:
        status_result = _run_git(
            project_path,
            [
                "status",
                "--porcelain",
                "--untracked-files=all",
                "--",
                source_path,
            ],
        )

        if status_result.returncode != 0:
            raise SuggestionGenerationError(
                "Git status could not be retrieved."
            )

        if status_result.stdout.strip():
            return _build_untracked_diff(project_path, source_path)

        return "No source-code differences found."

    # Retrieve staged and unstaged differences against HEAD.
    diff_result = _run_git(
        project_path,
        [
            "diff",
            "--no-ext-diff",
            "--no-color",
            "--no-renames",
            "HEAD",
            "--",
            source_path,
        ],
    )

    if diff_result.returncode != 0:
        raise SuggestionGenerationError(
            "Git diff could not be retrieved reliably."
        )

    if diff_result.stdout.strip():
        return diff_result.stdout.rstrip("\r\n")

    # Git diff does not display untracked file contents.
    status_result = _run_git(
        project_path,
        [
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            source_path,
        ],
    )

    if status_result.returncode != 0:
        raise SuggestionGenerationError(
            "Git status could not be retrieved."
        )

    if _is_untracked_status(status_result.stdout):
        return _build_untracked_diff(project_path, source_path)

    return "No source-code differences found."


def _replace_source_section(
    original_content: str,
    source_block: str,
) -> str:
    """Preserve existing Markdown and replace or append a source block."""
    heading = "## Automated Source Changes"
    lines = original_content.splitlines(keepends=True)

    newline = "\r\n" if "\r\n" in original_content else "\n"
    source_block = source_block.replace("\n", newline)

    start = None
    end = len(lines)

    for index, line in enumerate(lines):
        if line.rstrip("\r\n") == heading:
            start = index
            break

    if start is not None:
        for index in range(start + 1, len(lines)):
            if lines[index].startswith("## "):
                end = index
                break

        return (
            "".join(lines[:start])
            + source_block
            + "".join(lines[end:])
        )

    if not original_content:
        return source_block

    if original_content.endswith(newline + newline):
        separator = ""
    elif original_content.endswith(newline):
        separator = newline
    else:
        separator = newline + newline

    return original_content + separator + source_block


def _build_source_block(
    source_path: str,
    source_content_hash: str,
    source_diff: str,
) -> str:
    """Build a deterministic Markdown section with actual source changes."""
    # Choose a fence longer than any backtick sequence in the diff.
    longest_backtick_sequence = max(
        (
            len(sequence)
            for sequence in __import__("re").findall(r"`+", source_diff)
        ),
        default=0,
    )
    fence = "`" * max(3, longest_backtick_sequence + 1)

    return (
        "## Automated Source Changes\n\n"
        f"- Source file: `{source_path}`\n"
        "- The following code differences were detected:\n\n"
        "### Code Changes\n\n"
        f"{fence}diff\n"
        f"{source_diff}\n"
        f"{fence}\n\n"
        f"- Source content SHA-256: `{source_content_hash}`\n"
    )


def _failed_proposal(
    source_path: str,
    documentation_path: str,
    message: str,
) -> dict[str, object]:
    """Build a clear failed proposal without documentation content."""
    return {
        "source_path": source_path,
        "documentation_path": documentation_path,
        "original_content": "",
        "proposed_content": "",
        "original_content_hash": "",
        "status": "FAILED",
        "message": message,
    }


def generate_suggestion(
    project_directory: str | os.PathLike[str],
    source_path: str,
    documentation_path: str,
) -> dict[str, object]:
    """
    Generate one deterministic proposal for an existing mapping.

    A successful proposal has status PENDING. Read or encoding failures
    return status FAILED instead of modifying a documentation file.
    """
    project_path = _project_path(project_directory)

    source = _normalize_relative_path(source_path, "Source path")
    documentation = _normalize_relative_path(
        documentation_path,
        "Documentation path",
    )

    if not documentation.lower().endswith(".md"):
        raise SuggestionGenerationError(
            f"Documentation target must be a Markdown file: {documentation}"
        )

    try:
        source_full_path = _safe_path(project_path, source)

        _, source_raw = _read_utf8_file(
            source_full_path,
            source,
            "Source",
        )

    except (
        FileNotFoundError,
        PermissionError,
        OSError,
        ValueError,
        UnicodeDecodeError,
    ) as error:
        return _failed_proposal(source, documentation, str(error))

    try:
        documentation_full_path = _safe_path(
            project_path,
            documentation,
        )

        original_content, original_raw = _read_utf8_file(
            documentation_full_path,
            documentation,
            "Documentation",
        )

    except (
        FileNotFoundError,
        PermissionError,
        OSError,
        ValueError,
        UnicodeDecodeError,
    ) as error:
        return _failed_proposal(source, documentation, str(error))

    try:
        source_diff = _get_source_diff(project_path, source)

    except SuggestionGenerationError as error:
        return _failed_proposal(source, documentation, str(error))

    source_hash = hashlib.sha256(source_raw).hexdigest()

    source_block = _build_source_block(
        source,
        source_hash,
        source_diff,
    )

    proposed_content = _replace_source_section(
        original_content,
        source_block,
    )

    original_hash = hashlib.sha256(original_raw).hexdigest()

    return {
        "source_path": source,
        "documentation_path": documentation,
        "original_content": original_content,
        "proposed_content": proposed_content,
        "original_content_hash": original_hash,
        "status": "PENDING",
        "message": f"Generated proposal for {documentation}",
    }


def generate_suggestions(
    project_directory: str | os.PathLike[str],
    mapping_results: Iterable[object] | Mapping[str, object] | object,
) -> list[dict[str, object]]:
    """Generate proposals only from mapped documentation results."""
    if isinstance(mapping_results, Mapping):
        results: Iterable[object] = [mapping_results]
    else:
        try:
            results = iter(mapping_results)
        except TypeError as error:
            raise SuggestionGenerationError(
                "mapping_results must be a dictionary or iterable of dictionaries"
            ) from error

    proposals: list[dict[str, object]] = []

    for mapping_result in results:
        if not isinstance(mapping_result, Mapping):
            raise SuggestionGenerationError(
                "Each mapping result must be a dictionary"
            )

        if not (
            mapping_result.get("status") == "mapped"
            and mapping_result.get("mapped") is True
            and mapping_result.get("exists") is True
            and mapping_result.get("readable") is True
        ):
            continue

        source_path = mapping_result.get("source_path")
        documentation_path = mapping_result.get("documentation_path")

        if not isinstance(source_path, str) or not isinstance(
            documentation_path,
            str,
        ):
            raise SuggestionGenerationError(
                "Mapped results require source_path and documentation_path strings"
            )

        proposals.append(
            generate_suggestion(
                project_directory,
                source_path,
                documentation_path,
            )
        )

    return proposals