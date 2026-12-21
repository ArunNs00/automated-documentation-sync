
"""Safely apply approved documentation proposals and record application audits."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Iterator


class FileOperationError(RuntimeError):
    """Raised when project or batch input prevents file-operation processing."""


REQUIRED_PROPOSAL_FIELDS = frozenset(
    {
        "proposal_id",
        "source_path",
        "documentation_path",
        "original_content",
        "proposed_content",
        "original_content_hash",
        "status",
    }
)


def _project_path(project_directory: object) -> Path:
    """Validate and resolve an existing project directory."""
    if not isinstance(project_directory, (str, os.PathLike)):
        raise FileOperationError(
            "project_directory must be a string or path-like object"
        )

    try:
        project_path = Path(project_directory).expanduser().resolve(strict=True)
    except (TypeError, OSError, RuntimeError) as error:
        raise FileOperationError(
            f"Could not resolve project_directory: {error}"
        ) from error

    if not project_path.is_dir():
        raise FileOperationError(
            "project_directory must be an existing directory"
        )
    return project_path


def _normalize_relative_path(value: object, description: str) -> str:
    """Normalize and validate a project-relative path."""
    if not isinstance(value, str):
        raise ValueError(f"{description} must be a string")

    value = value.strip().replace("\\", "/")
    if not value:
        raise ValueError(f"{description} cannot be empty")

    posix_path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)

    if (
        posix_path.is_absolute()
        or windows_path.is_absolute()
        or windows_path.drive
    ):
        raise ValueError(
            f"{description} must be project-relative, not absolute or "
            "drive-relative"
        )

    if ".." in posix_path.parts:
        raise ValueError(
            f"{description} cannot contain parent traversal"
        )

    normalized = posix_path.as_posix().strip("/")
    if not normalized:
        raise ValueError(f"{description} cannot be empty")

    return normalized


def _application_audit_path(
    project_path: Path,
    audit_path: str | os.PathLike[str] | None,
) -> Path:
    """Resolve and validate the separate application audit file."""
    if audit_path is None:
        audit_file = (
            project_path / ".automated-doc-sync" / "application_audit.jsonl"
        )
        lexical_audit = audit_file
    else:
        if not isinstance(audit_path, (str, os.PathLike)):
            raise ValueError("audit_path must be a string or path-like object")

        try:
            supplied = Path(audit_path).expanduser()
            lexical_audit = (
                supplied
                if supplied.is_absolute()
                else project_path / supplied
            )
        except (TypeError, OSError, RuntimeError) as error:
            raise ValueError(f"Invalid audit_path: {error}") from error

    try:
        relative = lexical_audit.relative_to(project_path)
    except ValueError as error:
        try:
            lexical_audit.resolve(strict=False).relative_to(project_path)
        except (OSError, RuntimeError, ValueError):
            pass

        raise ValueError(
            "audit_path must remain inside project_directory"
        ) from error

    current = project_path
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(
                f"Audit path or parent directory cannot be a symlink: {current}"
            )

    try:
        audit_file = lexical_audit.resolve(strict=False)
        audit_file.relative_to(project_path)
    except (OSError, RuntimeError, ValueError) as error:
        raise ValueError(
            "audit_path must remain inside project_directory"
        ) from error

    current = project_path
    for part in audit_file.relative_to(project_path).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(
                f"Audit path or parent directory cannot be a symlink: {current}"
            )

    if audit_file.exists():
        if audit_file.is_symlink():
            raise ValueError("Application audit file cannot be a symlink")

        if audit_file.is_dir():
            raise ValueError(
                f"Application audit path is a directory: {audit_file}"
            )

        try:
            audit_stat = audit_file.stat()
        except OSError as error:
            raise ValueError(
                f"Could not inspect application audit file: {error}"
            ) from error

        if not stat.S_ISREG(audit_stat.st_mode):
            raise ValueError(
                f"Application audit target is not a regular file: {audit_file}"
            )

    return audit_file


def _safe_open_flags(base_flags: int) -> int:
    """Add no-follow and close-on-exec flags when supported."""
    flags = base_flags

    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW

    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC

    return flags


@contextmanager
def _application_audit_lock(audit_file: Path) -> Iterator[None]:
    """Lock the application audit file across read-check-append operations."""
    try:
        audit_file.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise OSError(
            f"Could not create application audit directory: {error}"
        ) from error

    lock_file = audit_file.with_name(audit_file.name + ".lock")

    if lock_file.is_symlink():
        raise OSError("Application audit lock file cannot be a symlink")

    try:
        lock_fd = os.open(
            lock_file,
            _safe_open_flags(os.O_RDWR | os.O_CREAT),
            0o600,
        )
    except OSError as error:
        raise OSError(
            f"Could not open application audit lock file: {error}"
        ) from error

    locked = False

    try:
        lock_stat = os.fstat(lock_fd)

        if not stat.S_ISREG(lock_stat.st_mode):
            raise OSError("Application audit lock is not a regular file")

        if os.name == "nt":
            try:
                import msvcrt

                if lock_stat.st_size == 0:
                    try:
                        written = os.write(lock_fd, b"\0")
                        if written != 1:
                            raise OSError(
                                "Could not initialize application audit lock"
                            )
                        os.lseek(lock_fd, 0, os.SEEK_SET)
                    except OSError as error:
                        raise OSError(
                            f"Could not initialize application audit lock: "
                            f"{lock_file}"
                        ) from error

                lock_error: OSError | None = None

                for _attempt in range(100):
                    try:
                        msvcrt.locking(lock_fd, msvcrt.LK_NBLCK, 1)
                        locked = True
                        break
                    except OSError as error:
                        lock_error = error
                        time.sleep(0.05)

                if not locked:
                    if lock_error is not None:
                        raise OSError(
                            f"Could not acquire application audit lock: "
                            f"{lock_file}"
                        ) from lock_error

                    raise OSError(
                        f"Could not acquire application audit lock: {lock_file}"
                    )

            except ImportError as error:
                raise OSError(
                    "Windows application audit locking is unavailable"
                ) from error

        else:
            try:
                import fcntl

                for _attempt in range(100):
                    try:
                        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        locked = True
                        break
                    except (BlockingIOError, InterruptedError):
                        time.sleep(0.05)
                    except OSError as error:
                        raise OSError(
                            f"Could not acquire application audit lock: "
                            f"{lock_file}"
                        ) from error

            except ImportError as error:
                raise OSError(
                    "Unix application audit locking is unavailable"
                ) from error

        if not locked:
            raise OSError("Could not acquire application audit lock")

        yield

    finally:
        primary_exception = sys.exc_info()[0]
        cleanup_errors: list[str] = []

        if locked:
            try:
                if os.name == "nt":
                    import msvcrt

                    os.lseek(lock_fd, 0, os.SEEK_SET)
                    msvcrt.locking(lock_fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock_fd, fcntl.LOCK_UN)

            except (OSError, ImportError) as error:
                cleanup_errors.append(f"unlock failed: {error}")

        try:
            os.close(lock_fd)
        except OSError as error:
            cleanup_errors.append(f"lock descriptor close failed: {error}")

        if primary_exception is None and cleanup_errors:
            detail = "; ".join(cleanup_errors)
            raise OSError(
                f"Application audit lock cleanup failed: {detail}"
            )

        if primary_exception is not None and cleanup_errors:
            detail = "; ".join(cleanup_errors)

            try:
                active_exception = sys.exc_info()[1]

                if active_exception is not None:
                    setattr(
                        active_exception,
                        "audit_cleanup_errors",
                        detail,
                    )
            except (AttributeError, RuntimeError):
                pass


def _safe_documentation_target(
    project_path: Path,
    documentation_path: object,
) -> Path:
    """Resolve a documentation target and reject unsafe paths or files."""
    relative_path = _normalize_relative_path(
        documentation_path,
        "documentation_path",
    )

    if not relative_path.lower().endswith(".md"):
        raise ValueError("documentation_path must point to a Markdown file")

    current = project_path

    for part in PurePosixPath(relative_path).parts:
        current = current / part

        if current.is_symlink():
            raise ValueError(
                f"Symlinks are not allowed for documentation path: "
                f"{relative_path}"
            )

    try:
        target = (project_path / relative_path).resolve(strict=False)
    except (OSError, RuntimeError) as error:
        raise ValueError(
            f"Could not resolve documentation path: {relative_path}"
        ) from error

    try:
        target.relative_to(project_path)
    except ValueError as error:
        raise ValueError(
            f"Documentation path is outside the project directory: "
            f"{relative_path}"
        ) from error

    if target.is_symlink():
        raise ValueError(
            f"Symlinks are not allowed for documentation path: {relative_path}"
        )

    if not target.exists():
        raise ValueError(
            f"Documentation file does not exist: {relative_path}"
        )

    if target.is_dir():
        raise ValueError(
            f"Documentation target is a directory: {relative_path}"
        )

    try:
        target_stat = target.stat()
    except (PermissionError, OSError) as error:
        raise ValueError(
            f"Could not inspect documentation file {relative_path}: {error}"
        ) from error

    if not stat.S_ISREG(target_stat.st_mode):
        raise ValueError(
            f"Documentation target is not a regular file: {relative_path}"
        )

    return target


def _read_documentation_target(
    target: Path,
) -> tuple[bytes, str, str]:
    """Read raw bytes, strict UTF-8 text, and the exact raw-file SHA-256."""
    try:
        raw_content = target.read_bytes()
    except PermissionError as error:
        raise PermissionError(
            f"Documentation file is unreadable: {target}"
        ) from error
    except OSError as error:
        raise OSError(
            f"Could not read documentation file: {target}"
        ) from error

    if b"\x00" in raw_content:
        raise ValueError(
            f"Documentation file appears to be binary: {target}"
        )

    try:
        text_content = raw_content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise UnicodeDecodeError(
            error.encoding,
            error.object,
            error.start,
            error.end,
            f"Documentation file is not valid UTF-8: {target}",
        ) from error

    content_hash = hashlib.sha256(raw_content).hexdigest()

    return raw_content, text_content, content_hash


def _writable_target(target: Path) -> bool:
    """Return True when the target is writable by the current process."""
    try:
        return target.is_file() and os.access(target, os.W_OK)
    except OSError:
        return False


def _detected_newline(raw_content: bytes) -> str:
    """Use CRLF when present, otherwise LF."""
    return "\r\n" if b"\r\n" in raw_content else "\n"


def _convert_proposed_newlines(
    proposed_content: str,
    newline: str,
) -> str:
    """Convert proposed text to the target file's newline style."""
    normalized = proposed_content.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.replace("\n", newline)


def _atomic_replace(
    project_path: Path,
    target: Path,
    proposed_content: str,
    original_hash: str,
    relative_path: str,
) -> None:
    """Atomically replace a target after a final set of safety checks."""
    temporary_path: Path | None = None

    try:
        target_stat = target.stat()

        if not stat.S_ISREG(target_stat.st_mode):
            raise ValueError(
                f"Documentation target is not a regular file: {relative_path}"
            )

        if not _writable_target(target):
            raise PermissionError(
                f"Documentation file is not writable: {relative_path}"
            )

        raw_content = target.read_bytes()

        try:
            text_content = raw_content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise UnicodeDecodeError(
                error.encoding,
                error.object,
                error.start,
                error.end,
                f"Documentation file is not valid UTF-8: {relative_path}",
            ) from error

        if b"\x00" in raw_content:
            raise ValueError(
                f"Documentation file appears to be binary: {relative_path}"
            )

        final_hash = hashlib.sha256(raw_content).hexdigest()

        if final_hash.lower() != original_hash.lower():
            raise RuntimeError("STALE")

        _ = text_content

        newline = _detected_newline(raw_content)
        replacement_text = _convert_proposed_newlines(
            proposed_content,
            newline,
        )
        replacement_bytes = replacement_text.encode("utf-8")

        file_descriptor: int | None = None
        temporary_path = None

        try:
            file_descriptor, temporary_name = tempfile.mkstemp(
                prefix=".automated-doc-sync-",
                suffix=".tmp",
                dir=target.parent,
            )
            temporary_path = Path(temporary_name)

        except OSError as error:
            raise OSError(
                f"Could not create temporary file: {error}"
            ) from error

        try:
            temporary_file = os.fdopen(file_descriptor, "wb")
            file_descriptor = None

        except (OSError, ValueError) as error:
            if file_descriptor is not None:
                try:
                    os.close(file_descriptor)
                except OSError:
                    raise OSError(
                        f"Could not open temporary file and could not close "
                        f"its descriptor: {error}"
                    ) from error

                file_descriptor = None

            raise OSError(
                f"Could not open temporary file for writing: {error}"
            ) from error

        try:
            with temporary_file:
                temporary_file.write(replacement_bytes)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())

        except (OSError, ValueError) as error:
            raise OSError(
                f"Could not write temporary replacement file: {error}"
            ) from error

        os.chmod(temporary_path, stat.S_IMODE(target_stat.st_mode))

        final_target = _safe_documentation_target(
            project_path,
            relative_path,
        )

        if final_target != target:
            raise ValueError(
                f"Documentation path changed before replacement: {relative_path}"
            )

        final_raw = final_target.read_bytes()

        if (
            hashlib.sha256(final_raw).hexdigest().lower()
            != original_hash.lower()
        ):
            raise RuntimeError("STALE")

        if not stat.S_ISREG(final_target.stat().st_mode):
            raise ValueError(
                f"Documentation target is not a regular file: {relative_path}"
            )

        os.replace(temporary_path, final_target)
        temporary_path = None

    finally:
        cleanup_errors: list[str] = []

        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError as error:
                cleanup_errors.append(
                    f"temporary file cleanup failed: "
                    f"{temporary_path}: {error}"
                )

        if cleanup_errors:
            detail = "; ".join(cleanup_errors)
            primary_exception = sys.exc_info()[1]

            if primary_exception is not None:
                try:
                    existing = getattr(
                        primary_exception,
                        "cleanup_errors",
                        None,
                    )

                    if isinstance(existing, list):
                        existing.append(detail)
                    else:
                        setattr(
                            primary_exception,
                            "cleanup_errors",
                            [detail],
                        )

                except (AttributeError, RuntimeError):
                    pass

            else:
                raise OSError(detail)


def _result(
    proposal: dict[str, object],
    status: str,
    error_code: str | None,
    message: str,
    audit_status: str = "NOT_RUN",
    audit_error: str | None = None,
) -> dict[str, object]:
    """Create a new, consistently shaped application result."""
    proposal_id = proposal.get("proposal_id")
    source_path = proposal.get("source_path")
    documentation_path = proposal.get("documentation_path")

    return {
        "proposal_id": (
            proposal_id if isinstance(proposal_id, str) else ""
        ),
        "source_path": (
            source_path if isinstance(source_path, str) else ""
        ),
        "documentation_path": (
            documentation_path if isinstance(documentation_path, str) else ""
        ),
        "status": status,
        "error_code": error_code,
        "message": message,
        "audit_status": audit_status,
        "audit_error": audit_error,
    }


def _cleanup_error_detail(error: BaseException) -> str:
    """Return attached temporary cleanup diagnostics, if present."""
    cleanup_errors = getattr(error, "cleanup_errors", None)

    if isinstance(cleanup_errors, list):
        return "; ".join(str(item) for item in cleanup_errors)

    return ""


def _with_cleanup_detail(message: str, cleanup_detail: str) -> str:
    """Append temporary cleanup details without replacing the primary message."""
    if cleanup_detail:
        return f"{message}; {cleanup_detail}"

    return message


def _validate_application_audit_log(audit_file: Path) -> None:
    """Fail closed if an existing application audit log is malformed."""
    if not audit_file.exists():
        return

    if audit_file.is_symlink():
        raise OSError("Application audit file cannot be a symlink")

    if audit_file.is_dir():
        raise OSError("Application audit target is a directory")

    try:
        raw = audit_file.read_bytes()
    except OSError as error:
        raise OSError(
            f"Could not read application audit file: {error}"
        ) from error

    if b"\x00" in raw:
        raise OSError("Application audit file is binary")

    if raw and not raw.endswith(b"\n"):
        raise OSError(
            "Application audit log has an incomplete final JSONL record"
        )

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise OSError(
            "Application audit file is not valid UTF-8"
        ) from error

    allowed_fields = {
        "proposal_id",
        "source_path",
        "documentation_path",
        "timestamp",
        "status",
        "error_code",
        "message",
        "audit_status",
    }

    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            raise OSError(
                f"Blank line in application audit log at line {line_number}"
            )

        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise OSError(
                f"Malformed application audit JSON at line {line_number}: "
                f"{error}"
            ) from error

        if type(record) is not dict:
            raise OSError(
                f"Application audit record at line {line_number} "
                "must be a JSON object"
            )

        if set(record) != allowed_fields:
            raise OSError(
                f"Incomplete or unknown fields in application audit "
                f"record at line {line_number}"
            )

        proposal_id = record["proposal_id"]

        if not isinstance(proposal_id, str) or not re.fullmatch(
            r"[0-9A-Fa-f]{64}",
            proposal_id,
        ):
            raise OSError(
                f"Invalid proposal_id in application audit "
                f"record at line {line_number}"
            )

        for field_name in (
            "source_path",
            "documentation_path",
            "timestamp",
            "message",
        ):
            if not isinstance(record[field_name], str):
                raise OSError(
                    f"Invalid {field_name} in application audit "
                    f"record at line {line_number}"
                )

        if not record["source_path"].strip():
            raise OSError(
                f"Empty source_path in application audit "
                f"record at line {line_number}"
            )

        if not record["documentation_path"].strip():
            raise OSError(
                f"Empty documentation_path in application audit "
                f"record at line {line_number}"
            )

        if record["status"] not in ("SUCCEEDED", "FAILED"):
            raise OSError(
                f"Invalid status in application audit "
                f"record at line {line_number}"
            )

        if record["audit_status"] not in ("SUCCEEDED", "FAILED"):
            raise OSError(
                f"Invalid audit_status in application audit "
                f"record at line {line_number}"
            )

        if record["error_code"] is not None and not isinstance(
            record["error_code"],
            str,
        ):
            raise OSError(
                f"Invalid error_code in application audit "
                f"record at line {line_number}"
            )

        if not record["message"].strip():
            raise OSError(
                f"Empty message in application audit "
                f"record at line {line_number}"
            )

        if record["audit_status"] != "SUCCEEDED":
            raise OSError(
                f"Persisted audit record must have audit_status SUCCEEDED "
                f"at line {line_number}"
            )

        if record["status"] == "SUCCEEDED":
            if record["error_code"] is not None:
                raise OSError(
                    f"SUCCEEDED audit record has non-null error_code "
                    f"at line {line_number}"
                )

            if record["audit_status"] != "SUCCEEDED":
                raise OSError(
                    f"SUCCEEDED audit record has inconsistent audit_status "
                    f"at line {line_number}"
                )

        else:
            if (
                record["error_code"] is None
                or not record["error_code"].strip()
            ):
                raise OSError(
                    f"FAILED audit record has null or empty error_code "
                    f"at line {line_number}"
                )

        try:
            datetime.fromisoformat(
                record["timestamp"].replace("Z", "+00:00")
            )
        except ValueError as error:
            raise OSError(
                f"Invalid timestamp in application audit "
                f"record at line {line_number}"
            ) from error


def _append_application_audit(
    audit_file: Path,
    proposal: dict[str, object],
    status: str,
    error_code: str | None,
    message: str,
) -> None:
    """Append one application audit JSON Lines record."""
    proposal_id = proposal.get("proposal_id")
    source_path = proposal.get("source_path")
    documentation_path = proposal.get("documentation_path")

    if (
        not isinstance(proposal_id, str)
        or re.fullmatch(r"[0-9A-Fa-f]{64}", proposal_id) is None
    ):
        raise OSError(
            "Application audit proposal_id must be 64 hexadecimal characters"
        )

    if not isinstance(source_path, str) or not source_path.strip():
        raise OSError(
            "Application audit source_path must be non-empty"
        )

    if (
        not isinstance(documentation_path, str)
        or not documentation_path.strip()
    ):
        raise OSError(
            "Application audit documentation_path must be non-empty"
        )

    if status not in ("SUCCEEDED", "FAILED"):
        raise OSError("Application audit status is invalid")

    if error_code is not None and (
        not isinstance(error_code, str) or not error_code.strip()
    ):
        raise OSError("Application audit error_code is invalid")

    if not isinstance(message, str):
        raise OSError("Application audit message must be a string")

    record = {
        "proposal_id": proposal_id,
        "source_path": source_path,
        "documentation_path": documentation_path,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "error_code": error_code,
        "message": message,
        "audit_status": "SUCCEEDED",
    }

    with _application_audit_lock(audit_file):
        _validate_application_audit_log(audit_file)

        if audit_file.exists():
            if audit_file.is_symlink() or audit_file.is_dir():
                raise OSError("Application audit target is unsafe")

            audit_stat = audit_file.stat()

            if not stat.S_ISREG(audit_stat.st_mode):
                raise OSError(
                    "Application audit target is not a regular file"
                )

        flags = _safe_open_flags(
            os.O_WRONLY | os.O_APPEND | os.O_CREAT
        )

        audit_fd = os.open(audit_file, flags, 0o600)
        original_size = os.fstat(audit_fd).st_size

        try:
            audit_stat = os.fstat(audit_fd)

            if not stat.S_ISREG(audit_stat.st_mode):
                raise OSError(
                    "Application audit target is not a regular file"
                )

            encoded = (
                json.dumps(
                    record,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                + "\n"
            ).encode("utf-8")

            written = 0

            try:
                while written < len(encoded):
                    count = os.write(audit_fd, encoded[written:])

                    if count <= 0:
                        raise OSError(
                            "Could not append application audit record"
                        )

                    written += count

                os.fsync(audit_fd)

            except OSError as error:
                rollback_errors: list[str] = []

                try:
                    os.lseek(audit_fd, 0, os.SEEK_SET)
                    os.ftruncate(audit_fd, original_size)
                    os.fsync(audit_fd)
                except OSError as rollback_error:
                    rollback_errors.append(str(rollback_error))

                if rollback_errors:
                    raise OSError(
                        f"{error}; rollback also failed: "
                        f"{'; '.join(rollback_errors)}"
                    ) from error

                raise

        finally:
            earlier_exception = sys.exc_info()[0]

            try:
                os.close(audit_fd)

            except OSError as error:
                if earlier_exception is None:
                    raise OSError(
                        f"Could not close application audit file: {error}"
                    ) from error

                active_exception = sys.exc_info()[1]

                if active_exception is not None:
                    existing = getattr(
                        active_exception,
                        "audit_close_errors",
                        None,
                    )

                    if isinstance(existing, list):
                        existing.append(str(error))
                    else:
                        setattr(
                            active_exception,
                            "audit_close_errors",
                            [str(error)],
                        )


def _record_application_result(
    project_path: Path,
    audit_path: str | os.PathLike[str] | None,
    proposal: dict[str, object],
    application_status: str,
    application_error_code: str | None,
    application_message: str,
) -> dict[str, object]:
    """Record one application outcome and convert audit failures safely."""
    try:
        audit_file = _application_audit_path(project_path, audit_path)

        _append_application_audit(
            audit_file,
            proposal,
            application_status,
            application_error_code,
            application_message,
        )

    except (OSError, ValueError, TypeError) as error:
        audit_error = str(error)

        cleanup_errors = getattr(error, "audit_cleanup_errors", None)
        close_errors = getattr(error, "audit_close_errors", None)

        diagnostics: list[str] = []

        if isinstance(cleanup_errors, list) and cleanup_errors:
            diagnostics.append(
                "lock cleanup: " + "; ".join(cleanup_errors)
            )

        if isinstance(close_errors, list) and close_errors:
            diagnostics.append(
                "audit close: " + "; ".join(close_errors)
            )

        if diagnostics:
            audit_error = f"{audit_error}; {'; '.join(diagnostics)}"

        if application_status == "SUCCEEDED":
            return _result(
                proposal,
                "FAILED",
                "AUDIT_ERROR",
                "Documentation file was replaced, but application audit "
                f"recording failed: {audit_error}",
                "FAILED",
                audit_error,
            )

        return _result(
            proposal,
            "FAILED",
            application_error_code,
            (
                f"{application_message} "
                f"Application audit recording also failed: {audit_error}"
            ),
            "FAILED",
            audit_error,
        )

    return _result(
        proposal,
        application_status,
        application_error_code,
        application_message,
        "SUCCEEDED",
        None,
    )


def _validate_proposal(proposal: object) -> dict[str, object]:
    """Validate an approved proposal before applying it."""
    if type(proposal) is not dict:
        raise ValueError(
            "proposal must be an exact built-in dictionary"
        )

    missing = sorted(
        REQUIRED_PROPOSAL_FIELDS.difference(proposal.keys())
    )

    if missing:
        raise ValueError(
            "proposal is missing required fields: " + ", ".join(missing)
        )

    proposal_id = proposal["proposal_id"]
    source_path = proposal["source_path"]
    documentation_path = proposal["documentation_path"]
    original_content = proposal["original_content"]
    proposed_content = proposal["proposed_content"]
    original_hash = proposal["original_content_hash"]

    if (
        not isinstance(proposal_id, str)
        or re.fullmatch(r"[0-9A-Fa-f]{64}", proposal_id) is None
    ):
        raise ValueError(
            "proposal_id must be exactly 64 hexadecimal characters"
        )

    if not isinstance(source_path, str) or not source_path.strip():
        raise ValueError("source_path must be a non-empty string")

    normalized_documentation = _normalize_relative_path(
        documentation_path,
        "documentation_path",
    )

    if not normalized_documentation.lower().endswith(".md"):
        raise ValueError(
            "documentation_path must point to a Markdown file"
        )

    if not isinstance(original_content, str):
        raise ValueError("original_content must be a string")

    if not isinstance(proposed_content, str):
        raise ValueError("proposed_content must be a string")

    if not proposed_content.strip():
        raise ValueError(
            "proposed_content cannot be empty or whitespace-only"
        )

    try:
        original_content.encode("utf-8")
        proposed_content.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(
            "proposal content cannot be encoded as UTF-8"
        ) from error

    if not isinstance(original_hash, str) or not original_hash.strip():
        raise ValueError(
            "original_content_hash must be a non-empty string"
        )

    if len(original_hash) != 64:
        raise ValueError(
            "original_content_hash must be 64 hexadecimal characters"
        )

    try:
        int(original_hash, 16)
    except ValueError as error:
        raise ValueError(
            "original_content_hash must be 64 hexadecimal characters"
        ) from error

    if proposal["status"] != "APPROVED":
        raise ValueError("proposal status must be APPROVED")

    return proposal


def apply_approved_proposal(
    project_directory: str | os.PathLike[str],
    proposal: object,
    audit_path: str | os.PathLike[str] | None = None,
) -> dict[str, object]:
    """Apply one approved proposal and append a separate application audit event."""
    project_path = _project_path(project_directory)

    if audit_path is not None:
        if not isinstance(audit_path, (str, os.PathLike)):
            return _result(
                proposal if type(proposal) is dict else {},
                "FAILED",
                "INVALID_AUDIT_PATH",
                "audit_path must be a string or path-like object",
                "FAILED",
                "No application audit event was written: invalid audit_path",
            )

    if type(proposal) is not dict:
        return _record_application_result(
            project_path,
            audit_path,
            {},
            "FAILED",
            "INVALID_PROPOSAL",
            "proposal must be an exact built-in dictionary",
        )

    try:
        _validate_proposal(proposal)

    except (ValueError, UnicodeEncodeError) as error:
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "INVALID_PROPOSAL",
            str(error),
        )

    try:
        target = _safe_documentation_target(
            project_path,
            proposal["documentation_path"],
        )

    except (ValueError, OSError, RuntimeError) as error:
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "INVALID_PATH",
            str(error),
        )

    try:
        _raw_content, _text_content, target_hash = (
            _read_documentation_target(target)
        )

    except PermissionError as error:
        cleanup_detail = _cleanup_error_detail(error)

        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "PERMISSION_ERROR",
            _with_cleanup_detail(str(error), cleanup_detail),
        )

    except UnicodeDecodeError as error:
        cleanup_detail = _cleanup_error_detail(error)

        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "ENCODING_ERROR",
            _with_cleanup_detail(str(error), cleanup_detail),
        )

    except ValueError as error:
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "ENCODING_ERROR",
            str(error),
        )

    except OSError as error:
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "READ_ERROR",
            str(error),
        )

    if target_hash.lower() != str(
        proposal["original_content_hash"]
    ).lower():
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "STALE",
            "Documentation file changed since the proposal was generated",
        )

    try:
        _atomic_replace(
            project_path,
            target,
            str(proposal["proposed_content"]),
            str(proposal["original_content_hash"]),
            _normalize_relative_path(
                proposal["documentation_path"],
                "documentation_path",
            ),
        )

    except RuntimeError as error:
        if str(error) == "STALE":
            return _record_application_result(
                project_path,
                audit_path,
                proposal,
                "FAILED",
                "STALE",
                "Documentation file changed before replacement",
            )

        cleanup_detail = _cleanup_error_detail(error)

        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "WRITE_ERROR",
            _with_cleanup_detail(str(error), cleanup_detail),
        )

    except PermissionError as error:
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "PERMISSION_ERROR",
            str(error),
        )

    except UnicodeDecodeError as error:
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "ENCODING_ERROR",
            str(error),
        )

    except (ValueError, OSError) as error:
        cleanup_detail = _cleanup_error_detail(error)

        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "WRITE_ERROR",
            _with_cleanup_detail(str(error), cleanup_detail),
        )

    return _record_application_result(
        project_path,
        audit_path,
        proposal,
        "SUCCEEDED",
        None,
        f"Proposal {proposal['proposal_id']} applied successfully",
    )


def apply_approved_proposals(
    project_directory: str | os.PathLike[str],
    proposals: object,
    audit_path: str | os.PathLike[str] | None = None,
) -> list[dict[str, object]]:
    """Apply approved proposals independently, preserving input order.

    Each proposal is validated and applied separately. Successful and failed
    application outcomes are recorded in the application audit log.
    Invalid batch input raises FileOperationError, while invalid individual
    proposals return FAILED result dictionaries.
    """
    _project_path(project_directory)

    if type(proposals) is not list:
        raise FileOperationError(
            "proposals must be an exact built-in list"
        )

    results: list[dict[str, object]] = []

    for proposal in proposals:
        results.append(
            apply_approved_proposal(
                project_directory,
                proposal,
                audit_path,
            )
        )

    return results
