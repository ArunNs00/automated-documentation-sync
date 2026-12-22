
"""Map changed source files to configured Markdown documentation files."""

from __future__ import annotations

import os
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Iterable, Mapping


class MappingConfigurationError(RuntimeError):
    """Raised when mapping configuration or a mapped path is invalid."""


def _project_path(project_directory: str | os.PathLike[str]) -> Path:
    """Resolve and validate the project directory."""
    try:
        path = Path(project_directory).resolve(strict=False)
    except (OSError, RuntimeError, ValueError) as error:
        raise MappingConfigurationError(
            f"Could not resolve project directory: {error}"
        ) from error

    try:
        if not path.is_dir():
            raise MappingConfigurationError(
                f"Project directory does not exist or is not a directory: {path}"
            )
    except OSError as error:
        raise MappingConfigurationError(
            f"Could not inspect project directory: {error}"
        ) from error

    return path


def _normalize_path(value: object, description: str) -> str:
    """Convert a mapping path to a normalized project-relative POSIX path."""
    if not isinstance(value, str):
        raise MappingConfigurationError(f"{description} must be a string")

    value = value.strip().replace("\\", "/")

    if not value:
        raise MappingConfigurationError(f"{description} cannot be empty")

    if "\x00" in value:
        raise MappingConfigurationError(
            f"{description} cannot contain a null character"
        )

    posix_path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)

    if (
        posix_path.is_absolute()
        or windows_path.is_absolute()
        or windows_path.drive
    ):
        raise MappingConfigurationError(
            f"{description} must be project-relative, not absolute or "
            f"drive-relative: {value}"
        )

    if ".." in posix_path.parts:
        raise MappingConfigurationError(
            f"{description} cannot contain parent traversal: {value}"
        )

    normalized = posix_path.as_posix().strip("/")

    if not normalized or normalized == ".":
        raise MappingConfigurationError(f"{description} cannot be empty")

    return normalized


def _path_key(relative_path: str) -> str:
    """Return a comparison key that is case-insensitive on Windows."""
    if os.name == "nt":
        return relative_path.casefold()

    return relative_path


def _resolved_safe_path(project_path: Path, relative_path: str) -> Path:
    """Resolve a path, reject symlinks, and require project containment."""
    current = project_path

    try:
        for part in PurePosixPath(relative_path).parts:
            current = current / part

            if current.is_symlink():
                raise MappingConfigurationError(
                    f"Symlinks are not allowed for mapped path: {relative_path}"
                )

        resolved = (project_path / relative_path).resolve(strict=False)

        resolved.relative_to(project_path)

    except MappingConfigurationError:
        raise
    except ValueError as error:
        raise MappingConfigurationError(
            f"Mapped path resolves outside the project directory: {relative_path}"
        ) from error
    except (OSError, RuntimeError) as error:
        raise MappingConfigurationError(
            f"Could not safely resolve mapped path {relative_path}: {error}"
        ) from error

    return resolved


def validate_mapping_config(
    project_directory: str | os.PathLike[str],
    mapping_config: object,
) -> dict[str, str]:
    """Validate an exact source-to-Markdown dictionary.

    Every source path maps to one documentation path. Each documentation
    target can be assigned to only one source. Duplicate or conflicting
    mappings are rejected.
    """
    if type(mapping_config) is not dict:
        raise MappingConfigurationError(
            "mapping_config must be an actual Python dict"
        )

    project_path = _project_path(project_directory)

    validated: dict[str, str] = {}
    source_keys: set[str] = set()
    documentation_keys: dict[str, str] = {}

    for raw_source, raw_documentation in mapping_config.items():
        source = _normalize_path(raw_source, "Source path")
        documentation = _normalize_path(
            raw_documentation,
            "Documentation path",
        )

        if not documentation.lower().endswith(".md"):
            raise MappingConfigurationError(
                f"Documentation target must be a Markdown file: {documentation}"
            )

        source_key = _path_key(source)
        documentation_key = _path_key(documentation)

        if source_key in source_keys:
            raise MappingConfigurationError(
                f"Duplicate source mapping: {source}"
            )

        if documentation_key in documentation_keys:
            first_source = documentation_keys[documentation_key]
            raise MappingConfigurationError(
                f"Conflicting mapping: '{first_source}' and '{source}' "
                f"both map to '{documentation}'"
            )

        _resolved_safe_path(project_path, source)
        _resolved_safe_path(project_path, documentation)

        validated[source] = documentation
        source_keys.add(source_key)
        documentation_keys[documentation_key] = source

    return validated


def _changed_source_path(change: object) -> str:
    """Get file_path from a change record or accept a path string."""
    if isinstance(change, str):
        return _normalize_path(change, "Changed source path")

    if isinstance(change, Mapping) and "file_path" in change:
        return _normalize_path(
            change["file_path"],
            "Changed source path",
        )

    raise MappingConfigurationError(
        "Changed source entries must be path strings or dictionaries "
        "containing file_path"
    )


def _result(
    source: str,
    documentation: str | None,
    status: str,
    mapped: bool,
    exists: bool,
    readable: bool,
    message: str,
) -> dict[str, object]:
    """Create a structured mapping result."""
    return {
        "source_path": source,
        "documentation_path": documentation,
        "status": status,
        "mapped": mapped,
        "exists": exists,
        "readable": readable,
        "message": message,
    }


def map_changed_files(
    project_directory: str | os.PathLike[str],
    changed_files: Iterable[object] | object,
    mapping_config: object,
) -> list[dict[str, object]]:
    """Map changed source files to documentation and report file status.

    Results use status values mapped, missing, unreadable, or unmapped.
    Missing documentation files are reported and never automatically created.

    Source files do not need to exist. Mapping is based on the changed
    source paths and configured mapping entries.
    """
    project_path = _project_path(project_directory)
    mappings = validate_mapping_config(project_path, mapping_config)

    if isinstance(changed_files, (str, Mapping)):
        changes: Iterable[object] = [changed_files]
    else:
        try:
            changes = iter(changed_files)
        except TypeError as error:
            raise MappingConfigurationError(
                "changed_files must be a path or iterable of changed files"
            ) from error

    mapping_lookup = {
        _path_key(source): documentation
        for source, documentation in mappings.items()
    }

    results: list[dict[str, object]] = []
    seen_sources: set[str] = set()

    for change in changes:
        source = _changed_source_path(change)
        source_key = _path_key(source)

        if source_key in seen_sources:
            continue

        seen_sources.add(source_key)

        documentation = mapping_lookup.get(source_key)

        if documentation is None:
            results.append(
                _result(
                    source,
                    None,
                    "unmapped",
                    False,
                    False,
                    False,
                    f"No documentation mapping configured for {source}",
                )
            )
            continue

        documentation_full_path = _resolved_safe_path(
            project_path,
            documentation,
        )

        try:
            documentation_stat = documentation_full_path.stat()

        except FileNotFoundError:
            results.append(
                _result(
                    source,
                    documentation,
                    "missing",
                    False,
                    False,
                    False,
                    f"Missing documentation file: {documentation}",
                )
            )
            continue

        except PermissionError as error:
            results.append(
                _result(
                    source,
                    documentation,
                    "unreadable",
                    False,
                    True,
                    False,
                    f"Permission denied inspecting documentation file "
                    f"{documentation}: {error}",
                )
            )
            continue

        except OSError as error:
            results.append(
                _result(
                    source,
                    documentation,
                    "unreadable",
                    False,
                    True,
                    False,
                    f"Could not inspect documentation file "
                    f"{documentation}: {error}",
                )
            )
            continue

        if not stat.S_ISREG(documentation_stat.st_mode):
            results.append(
                _result(
                    source,
                    documentation,
                    "unreadable",
                    False,
                    True,
                    False,
                    f"Documentation target is not a regular file: {documentation}",
                )
            )
            continue

        try:
            documentation_full_path.read_text(encoding="utf-8")

        except FileNotFoundError:
            results.append(
                _result(
                    source,
                    documentation,
                    "missing",
                    False,
                    False,
                    False,
                    f"Documentation file disappeared while being read: "
                    f"{documentation}",
                )
            )

        except UnicodeDecodeError:
            results.append(
                _result(
                    source,
                    documentation,
                    "unreadable",
                    False,
                    True,
                    False,
                    f"Documentation file is not valid UTF-8: {documentation}",
                )
            )

        except PermissionError as error:
            results.append(
                _result(
                    source,
                    documentation,
                    "unreadable",
                    False,
                    True,
                    False,
                    f"Permission denied reading documentation file "
                    f"{documentation}: {error}",
                )
            )

        except OSError as error:
            results.append(
                _result(
                    source,
                    documentation,
                    "unreadable",
                    False,
                    True,
                    False,
                    f"Could not read documentation file "
                    f"{documentation}: {error}",
                )
            )

        else:
            results.append(
                _result(
                    source,
                    documentation,
                    "mapped",
                    True,
                    True,
                    True,
                    f"Mapped {source} to {documentation}",
                )
            )

    return results
