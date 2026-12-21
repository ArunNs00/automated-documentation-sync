
"""Safely apply approved documentation proposals and record application audits."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from src.approval_service import (
    ApprovalError,
    AuditError,
    _audit_file_path,
    _audit_lock,
    _proposal_id,
    _read_audit_decisions,
)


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

_SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")

_APPLICATION_STATUSES = {"SUCCEEDED", "FAILED", "CANCELED"}


def _project_path(project_directory: object) -> Path:
    """Validate and resolve an existing project directory."""
    if not isinstance(project_directory, (str, os.PathLike)):
        raise FileOperationError(
            "project_directory must be a string or path-like object"
        )

    try:
        project_path = Path(project_directory).expanduser().resolve(
            strict=True
        )
    except (TypeError, OSError, RuntimeError) as error:
        raise FileOperationError(
            f"Could not resolve project_directory: {error}"
        ) from error

    if not project_path.is_dir():
        raise FileOperationError(
            "project_directory must be an existing directory"
        )

    return project_path


def _normalize_relative_path(
    value: object,
    description: str,
) -> str:
    """Normalize and validate a project-relative path."""
    if not isinstance(value, str):
        raise ValueError(f"{description} must be a string")

    value = value.strip().replace("\\", "/")

    if not value or "\x00" in value:
        raise ValueError(
            f"{description} must be a non-empty path without null characters"
        )

    posix_path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)

    if (
        posix_path.is_absolute()
        or windows_path.is_absolute()
        or windows_path.drive
    ):
        raise ValueError(
            f"{description} must be project-relative, not absolute "
            "or drive-relative"
        )

    if ".." in posix_path.parts:
        raise ValueError(
            f"{description} cannot contain parent traversal"
        )

    normalized = posix_path.as_posix().strip("/")

    if not normalized or normalized == ".":
        raise ValueError(f"{description} cannot be empty")

    return normalized


def _application_audit_path(
    project_path: Path,
    audit_path: str | os.PathLike[str] | None,
) -> Path:
    """Resolve the shared project audit file."""
    try:
        return _audit_file_path(project_path, audit_path)
    except (AuditError, ApprovalError, OSError, ValueError) as error:
        raise ValueError(str(error)) from error


def _application_audit_lock(audit_file: Path):
    """Use the same lock as approval_service for the shared audit file."""
    return _audit_lock(audit_file)


def _safe_documentation_target(
    project_path: Path,
    documentation_path: object,
) -> Path:
    """Resolve a Markdown target and reject unsafe paths and symlinks."""
    relative_path = _normalize_relative_path(
        documentation_path,
        "documentation_path",
    )

    if not relative_path.lower().endswith(".md"):
        raise ValueError(
            "documentation_path must point to a Markdown file"
        )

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
        target.relative_to(project_path)
    except (OSError, RuntimeError, ValueError) as error:
        raise ValueError(
            f"Documentation path is outside the project or cannot "
            f"be resolved: {relative_path}"
        ) from error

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
    except OSError as error:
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
    """Read raw bytes, strict UTF-8 text, and SHA-256."""
    try:
        raw_content = target.read_bytes()
    except PermissionError as error:
        raise PermissionError(
            f"Documentation file is unreadable: {target}"
        ) from error
    except OSError as error:
        raise OSError(
            f"Could not read documentation file: {target}: {error}"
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
    """Return whether the current process can write to the target."""
    try:
        return target.is_file() and os.access(target, os.W_OK)
    except OSError:
        return False


def _detected_newline(raw_content: bytes) -> str:
    """Detect the existing file's newline convention."""
    return "\r\n" if b"\r\n" in raw_content else "\n"


def _convert_proposed_newlines(
    proposed_content: str,
    newline: str,
) -> str:
    """Convert proposed content to the target's newline convention."""
    normalized = (
        proposed_content
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )

    return normalized.replace("\n", newline)


def _atomic_replace(
    project_path: Path,
    target: Path,
    proposed_content: str,
    original_hash: str,
    relative_path: str,
) -> None:
    """Safely replace a Markdown file using a temporary file."""
    temporary_path: Path | None = None
    operation_error: Exception | None = None

    try:
        target = _safe_documentation_target(
            project_path,
            relative_path,
        )

        target_stat = target.stat()

        if not stat.S_ISREG(target_stat.st_mode):
            raise ValueError(
                f"Documentation target is not a regular file: {relative_path}"
            )

        if not _writable_target(target):
            raise PermissionError(
                f"Documentation file is not writable: {relative_path}"
            )

        raw_content, _, current_hash = _read_documentation_target(target)

        if current_hash.lower() != original_hash.lower():
            raise RuntimeError("STALE")

        newline = _detected_newline(raw_content)

        replacement_text = _convert_proposed_newlines(
            proposed_content,
            newline,
        )

        replacement_bytes = replacement_text.encode("utf-8")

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

        temporary_file = None

        try:
            temporary_file = os.fdopen(file_descriptor, "wb")
            temporary_file.write(replacement_bytes)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())

        except (OSError, ValueError, TypeError) as error:
            raise OSError(
                f"Could not write temporary replacement file: {error}"
            ) from error

        finally:
            if temporary_file is not None:
                temporary_file.close()
            else:
                try:
                    os.close(file_descriptor)
                except OSError:
                    pass

        os.chmod(
            temporary_path,
            stat.S_IMODE(target_stat.st_mode),
        )

        final_target = _safe_documentation_target(
            project_path,
            relative_path,
        )

        if final_target != target:
            raise ValueError(
                f"Documentation path changed before replacement: "
                f"{relative_path}"
            )

        _, _, final_hash = _read_documentation_target(final_target)

        if final_hash.lower() != original_hash.lower():
            raise RuntimeError("STALE")

        if not stat.S_ISREG(final_target.stat().st_mode):
            raise ValueError(
                f"Documentation target is not a regular file: {relative_path}"
            )

        os.replace(temporary_path, final_target)
        temporary_path = None

    except Exception as error:
        operation_error = error

    cleanup_error: OSError | None = None

    if temporary_path is not None:
        try:
            temporary_path.unlink(missing_ok=True)
        except OSError as error:
            cleanup_error = error

    if operation_error is not None:
        if cleanup_error is not None:
            raise OSError(
                f"{operation_error}; temporary file cleanup also failed: "
                f"{cleanup_error}"
            ) from operation_error

        raise operation_error

    if cleanup_error is not None:
        raise OSError(
            f"Temporary file cleanup failed: {cleanup_error}"
        ) from cleanup_error


def _result(
    proposal: dict[str, object],
    status: str,
    error_code: str | None,
    message: str,
    audit_status: str = "NOT_RUN",
    audit_error: str | None = None,
) -> dict[str, object]:
    """Create a consistently structured application result."""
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
            documentation_path
            if isinstance(documentation_path, str)
            else ""
        ),
        "status": status,
        "error_code": error_code,
        "message": message,
        "audit_status": audit_status,
        "audit_error": audit_error,
    }


def _validate_application_record(
    record: object,
    line_number: int,
) -> None:
    """Validate the schema and consistency of one application audit event."""
    if type(record) is not dict:
        raise ValueError(
            f"Invalid application audit record on line {line_number}"
        )

    required_fields = {
        "event_type",
        "proposal_id",
        "source_path",
        "documentation_path",
        "timestamp",
        "status",
        "error_code",
        "message",
        "audit_status",
    }

    missing = required_fields.difference(record.keys())

    if missing:
        raise ValueError(
            f"Application audit record on line {line_number} "
            f"is missing fields: {', '.join(sorted(missing))}"
        )

    if record["event_type"] != "APPLICATION":
        raise ValueError(
            f"Invalid application event type on line {line_number}"
        )

    proposal_id = record["proposal_id"]

    if (
        not isinstance(proposal_id, str)
        or not _SHA256_PATTERN.fullmatch(proposal_id)
    ):
        raise ValueError(
            f"Invalid application proposal_id on line {line_number}"
        )

    for field in ("source_path", "documentation_path"):
        value = record[field]

        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Application audit {field} must be non-empty "
                f"on line {line_number}"
            )

    try:
        datetime.fromisoformat(record["timestamp"])
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Invalid application timestamp on line {line_number}"
        ) from error

    status = record["status"]
    error_code = record["error_code"]
    message = record["message"]

    if status not in _APPLICATION_STATUSES:
        raise ValueError(
            f"Invalid application status on line {line_number}"
        )

    if not isinstance(error_code, str):
        raise ValueError(
            f"Application error_code must be a string on line {line_number}"
        )

    if not isinstance(message, str) or not message.strip():
        raise ValueError(
            f"Application audit message must be non-empty "
            f"on line {line_number}"
        )

    if record["audit_status"] != "SUCCEEDED":
        raise ValueError(
            f"Application audit_status must be SUCCEEDED "
            f"on line {line_number}"
        )

    if status == "SUCCEEDED" and error_code:
        raise ValueError(
            f"Successful application cannot contain an error_code "
            f"on line {line_number}"
        )

    if status in ("FAILED", "CANCELED") and not error_code.strip():
        raise ValueError(
            f"Failed or canceled application must contain an error_code "
            f"on line {line_number}"
        )


def _validate_application_audit_log(audit_file: Path) -> None:
    """Validate the complete shared approval and application audit history."""
    try:
        _read_audit_decisions(audit_file)
    except (AuditError, ApprovalError, OSError, ValueError) as error:
        raise OSError(
            f"Shared audit log is invalid: {error}"
        ) from error

    if not audit_file.exists():
        return

    try:
        with audit_file.open("r", encoding="utf-8") as audit:
            for line_number, line in enumerate(audit, start=1):
                if not line.strip():
                    raise ValueError(
                        f"Empty audit record on line {line_number}"
                    )

                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"Malformed audit JSON on line {line_number}"
                    ) from error

                if type(record) is not dict:
                    raise ValueError(
                        f"Invalid audit record on line {line_number}"
                    )

                if record.get("event_type") == "APPLICATION":
                    _validate_application_record(record, line_number)

    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise OSError(
            f"Shared audit log is invalid: {error}"
        ) from error


def _append_application_audit(
    audit_file: Path,
    proposal: dict[str, object],
    status: str,
    error_code: str | None,
    message: str,
) -> None:
    """Append an application event to the shared audit JSONL file."""
    proposal_id = proposal.get("proposal_id")
    source_path = proposal.get("source_path")
    documentation_path = proposal.get("documentation_path")

    if (
        not isinstance(proposal_id, str)
        or not _SHA256_PATTERN.fullmatch(proposal_id)
    ):
        raise OSError(
            "Application audit proposal_id must contain 64 hexadecimal characters"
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

    if status not in _APPLICATION_STATUSES:
        raise OSError("Application audit status is invalid")

    if status == "SUCCEEDED":
        if error_code not in (None, ""):
            raise OSError(
                "Successful application cannot contain an error_code"
            )
    elif not isinstance(error_code, str) or not error_code.strip():
        raise OSError(
            "Failed or canceled application must contain an error_code"
        )

    if not isinstance(message, str) or not message.strip():
        raise OSError("Application audit message must be non-empty")

    record = {
        "event_type": "APPLICATION",
        "proposal_id": proposal_id.lower(),
        "source_path": source_path,
        "documentation_path": documentation_path,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "error_code": error_code or "",
        "message": message,
        "audit_status": "SUCCEEDED",
    }

    with _application_audit_lock(audit_file):
        _validate_application_audit_log(audit_file)

        audit_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        if audit_file.is_symlink():
            raise OSError("Shared audit file cannot be a symlink")

        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT

        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW

        if hasattr(os, "O_CLOEXEC"):
            flags |= os.O_CLOEXEC

        try:
            audit_fd = os.open(
                audit_file,
                flags,
                0o600,
            )
        except OSError as error:
            raise OSError(
                f"Could not open shared audit file: {error}"
            ) from error

        try:
            file_stat = os.fstat(audit_fd)

            if not stat.S_ISREG(file_stat.st_mode):
                raise OSError(
                    "Shared audit target is not a regular file"
                )

            encoded = (
                json.dumps(
                    record,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ) + "\n"
            ).encode("utf-8")

            written = 0

            while written < len(encoded):
                count = os.write(
                    audit_fd,
                    encoded[written:],
                )

                if count <= 0:
                    raise OSError(
                        "Could not append application audit record"
                    )

                written += count

            os.fsync(audit_fd)

        except Exception as operation_error:
            try:
                os.close(audit_fd)
            except OSError as close_error:
                raise OSError(
                    f"{operation_error}; closing the audit file also failed: "
                    f"{close_error}"
                ) from operation_error

            raise

        else:
            os.close(audit_fd)


def _record_application_result(
    project_path: Path,
    audit_path: str | os.PathLike[str] | None,
    proposal: dict[str, object],
    application_status: str,
    application_error_code: str | None,
    application_message: str,
) -> dict[str, object]:
    """Record an application outcome and report audit failures."""
    try:
        audit_file = _application_audit_path(
            project_path,
            audit_path,
        )

        _append_application_audit(
            audit_file,
            proposal,
            application_status,
            application_error_code,
            application_message,
        )

    except (
        OSError,
        ValueError,
        TypeError,
        AuditError,
        ApprovalError,
    ) as error:
        audit_error = str(error)

        if application_status == "SUCCEEDED":
            return _result(
                proposal,
                "FAILED",
                "AUDIT_ERROR",
                "Documentation file was replaced, but its application "
                f"audit record could not be saved: {audit_error}",
                "FAILED",
                audit_error,
            )

        return _result(
            proposal,
            application_status,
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
    """Validate proposal structure, identity, content, and lifecycle state."""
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
        or not _SHA256_PATTERN.fullmatch(proposal_id)
    ):
        raise ValueError(
            "proposal_id must be exactly 64 hexadecimal characters"
        )

    if not isinstance(source_path, str) or not source_path.strip():
        raise ValueError("source_path must be a non-empty string")

    if "\x00" in source_path:
        raise ValueError("source_path cannot contain null characters")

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

    if "\x00" in original_content or "\x00" in proposed_content:
        raise ValueError("Proposal content cannot contain null characters")

    if not proposed_content.strip():
        raise ValueError(
            "proposed_content cannot be empty or whitespace-only"
        )

    try:
        original_bytes = original_content.encode("utf-8")
        proposed_content.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(
            "Proposal content cannot be encoded as UTF-8"
        ) from error

    if (
        not isinstance(original_hash, str)
        or not _SHA256_PATTERN.fullmatch(original_hash)
    ):
        raise ValueError(
            "original_content_hash must be 64 hexadecimal characters"
        )

    calculated_original_hash = hashlib.sha256(
        original_bytes
    ).hexdigest()

    if calculated_original_hash.lower() != original_hash.lower():
        raise ValueError(
            "original_content_hash does not match original_content"
        )

    if proposal["status"] != "APPROVED":
        raise ValueError("proposal status must be APPROVED")

    try:
        calculated_id = _proposal_id(proposal)
    except (ApprovalError, AuditError, TypeError, ValueError) as error:
        raise ValueError(
            f"Could not verify proposal identity: {error}"
        ) from error

    if proposal_id.lower() != calculated_id.lower():
        raise ValueError(
            "proposal_id does not match the proposal's actual contents"
        )

    return proposal


def _verify_approval_record(
    project_path: Path,
    proposal: dict[str, object],
    audit_path: str | os.PathLike[str] | None,
) -> None:
    """Verify a genuine APPROVED event before allowing a file replacement."""
    audit_file = _application_audit_path(
        project_path,
        audit_path,
    )

    expected_id = _proposal_id(proposal)
    expected_source = proposal["source_path"]
    expected_documentation = proposal["documentation_path"]

    matching_records: list[dict[str, Any]] = []

    with _application_audit_lock(audit_file):
        _validate_application_audit_log(audit_file)

        if not audit_file.exists():
            raise ValueError(
                "No approval audit record exists for this proposal"
            )

        try:
            with audit_file.open(
                "r",
                encoding="utf-8",
            ) as audit:
                for line_number, line in enumerate(audit, start=1):
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError as error:
                        raise ValueError(
                            f"Malformed audit JSON on line {line_number}"
                        ) from error

                    if type(record) is not dict:
                        raise ValueError(
                            f"Invalid audit record on line {line_number}"
                        )

                    if record.get("event_type") != "APPROVAL":
                        continue

                    record_proposal_id = record.get("proposal_id")

                    if (
                        isinstance(record_proposal_id, str)
                        and record_proposal_id.lower() == expected_id.lower()
                    ):
                        matching_records.append(record)

        except (OSError, UnicodeDecodeError) as error:
            raise ValueError(
                f"Could not read approval audit history: {error}"
            ) from error

    if not matching_records:
        raise ValueError(
            "Proposal has no recorded approval decision"
        )

    if len(matching_records) != 1:
        raise ValueError(
            "Proposal has multiple approval decisions; application is blocked"
        )

    approval_record = matching_records[0]

    if approval_record.get("decision") != "APPROVED":
        raise ValueError(
            "Proposal does not have an APPROVED audit decision"
        )

    if approval_record.get("source_path") != expected_source:
        raise ValueError(
            "Approval audit source_path does not match the proposal"
        )

    if (
        approval_record.get("documentation_path")
        != expected_documentation
    ):
        raise ValueError(
            "Approval audit documentation_path does not match the proposal"
        )

    validation = approval_record.get("validation_result")

    if (
        type(validation) is not dict
        or validation.get("performed") is not True
        or validation.get("valid") is not True
        or validation.get("status") != "VALID"
    ):
        raise ValueError(
            "Approval audit record does not contain successful validation"
        )


def apply_approved_proposal(
    project_directory: str | os.PathLike[str],
    proposal: object,
    audit_path: str | os.PathLike[str] | None = None,
) -> dict[str, object]:
    """Apply one proposal only after verifying its persistent approval."""
    project_path = _project_path(project_directory)

    if audit_path is not None and not isinstance(
        audit_path,
        (str, os.PathLike),
    ):
        return _result(
            proposal if type(proposal) is dict else {},
            "FAILED",
            "INVALID_AUDIT_PATH",
            "audit_path must be a string or path-like object",
            "FAILED",
            "No application audit event was written",
        )

    if type(proposal) is not dict:
        return _result(
            {},
            "FAILED",
            "INVALID_PROPOSAL",
            "proposal must be an exact built-in dictionary",
            "NOT_RUN",
        )

    try:
        _validate_proposal(proposal)

    except (
        ValueError,
        TypeError,
        UnicodeEncodeError,
        ApprovalError,
        AuditError,
    ) as error:
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "INVALID_PROPOSAL",
            str(error),
        )

    try:
        _verify_approval_record(
            project_path,
            proposal,
            audit_path,
        )

    except (ValueError, OSError, AuditError, ApprovalError) as error:
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "APPROVAL_VERIFICATION_FAILED",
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
        _, _, target_hash = _read_documentation_target(target)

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

    if target_hash.lower() != proposal["original_content_hash"].lower():
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "STALE",
            "Documentation file changed since the proposal was generated",
        )

    try:
        relative_path = _normalize_relative_path(
            proposal["documentation_path"],
            "documentation_path",
        )

        _atomic_replace(
            project_path,
            target,
            proposal["proposed_content"],
            proposal["original_content_hash"],
            relative_path,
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

        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "WRITE_ERROR",
            str(error),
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
        return _record_application_result(
            project_path,
            audit_path,
            proposal,
            "FAILED",
            "WRITE_ERROR",
            str(error),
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
    """Apply proposals in order and stop after the first failure.

    Earlier successful applications are preserved. After the first failure,
    remaining proposals are not applied and are recorded as CANCELED when
    their audit information is valid.
    """
    project_path = _project_path(project_directory)

    if type(proposals) is not list:
        raise FileOperationError(
            "proposals must be an exact built-in list"
        )

    results: list[dict[str, object]] = []
    stop_processing = False

    for proposal in proposals:
        if stop_processing:
            proposal_dict = (
                proposal if type(proposal) is dict else {}
            )

            result = _record_application_result(
                project_path,
                audit_path,
                proposal_dict,
                "CANCELED",
                "BATCH_STOPPED",
                "Proposal was not applied because an earlier proposal failed",
            )

            results.append(result)
            continue

        result = apply_approved_proposal(
            project_path,
            proposal,
            audit_path,
        )

        results.append(result)

        if result["status"] != "SUCCEEDED":
            stop_processing = True

    return results
