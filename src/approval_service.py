
"""Validate, approve, reject, and audit documentation proposals."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import stat
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from src.content_validator import ContentValidationError, validate_content


class ApprovalError(RuntimeError):
    """Raised when approval or rejection input or lifecycle state is invalid."""


class AuditError(RuntimeError):
    """Raised when an audit record cannot be safely read or written."""


_SHA256_ID = re.compile(r"^[0-9A-Fa-f]{64}$")


def _copy_proposal(proposal: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy so decisions do not mutate caller data."""
    return copy.deepcopy(proposal)


def _require_exact_proposal(proposal: object) -> dict[str, Any]:
    """Require an exact built-in proposal dictionary."""
    if type(proposal) is not dict:
        raise ApprovalError("proposal must be an exact built-in dictionary")
    return proposal


def _require_reviewer(reviewer: object) -> str:
    """Require a non-empty reviewer name."""
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ApprovalError("reviewer must be a non-empty string")
    return reviewer.strip()


def _require_reason(reason: object, required: bool) -> str:
    """Validate a rejection or optional approval reason."""
    if not isinstance(reason, str):
        if required:
            raise ApprovalError("reason must be a non-empty string")
        raise ApprovalError("reason must be a string")

    reason = reason.strip()

    if required and not reason:
        raise ApprovalError("reason must be a non-empty string")

    return reason


def _require_audit_paths(proposal: dict[str, Any]) -> None:
    """Require source and documentation paths before creating an audit record."""
    for field_name in ("source_path", "documentation_path"):
        value = proposal.get(field_name)

        if not isinstance(value, str) or not value.strip():
            raise ApprovalError(
                f"{field_name} must be a non-empty string"
            )


def _resolve_project_directory(project_directory: object) -> Path:
    """Resolve an existing project directory or raise ApprovalError."""
    if not isinstance(project_directory, (str, os.PathLike)):
        raise ApprovalError(
            "project_directory must be a string or path-like object"
        )

    try:
        project_path = Path(project_directory).expanduser().resolve(
            strict=True
        )
    except (TypeError, OSError, RuntimeError) as error:
        raise ApprovalError(
            f"Could not resolve project_directory: {error}"
        ) from error

    if not project_path.is_dir():
        raise ApprovalError(
            "project_directory must be an existing directory"
        )

    return project_path


def _proposal_id(proposal: dict[str, Any]) -> str:
    """Generate a stable SHA-256 ID from the proposal's actual contents."""
    source_path = proposal.get("source_path")
    documentation_path = proposal.get("documentation_path")
    original_hash = proposal.get("original_content_hash")
    proposed_content = proposal.get("proposed_content")

    identity = {
        "source_path": (
            source_path if isinstance(source_path, str) else ""
        ),
        "documentation_path": (
            documentation_path
            if isinstance(documentation_path, str)
            else ""
        ),
        "original_content_hash": (
            original_hash if isinstance(original_hash, str) else ""
        ),
        "proposed_content": (
            proposed_content
            if isinstance(proposed_content, str)
            else ""
        ),
    }

    encoded = json.dumps(
        identity,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def _validate_proposal_id(proposal_id: object) -> str:
    """Return a normalized proposal ID or raise an audit error."""
    if (
        not isinstance(proposal_id, str)
        or not _SHA256_ID.fullmatch(proposal_id)
    ):
        raise AuditError("Audit record has an invalid proposal_id")

    return proposal_id.lower()


def _audit_file_path(
    project_directory: object,
    audit_path: object,
) -> Path:
    """Resolve and validate the JSON Lines audit file path."""
    project_path = _resolve_project_directory(project_directory)

    if audit_path is None:
        lexical_audit = (
            project_path / ".automated-doc-sync" / "audit.jsonl"
        )
    else:
        if not isinstance(audit_path, (str, os.PathLike)):
            raise AuditError(
                "audit_path must be a string or path-like object"
            )

        try:
            supplied = Path(audit_path).expanduser()

            if supplied.is_absolute():
                lexical_audit = supplied
            else:
                lexical_audit = project_path / supplied

        except (TypeError, OSError, RuntimeError) as error:
            raise AuditError(
                f"Invalid audit_path: {error}"
            ) from error

    try:
        if lexical_audit.is_symlink():
            raise AuditError("Audit file cannot be a symlink")

        current = lexical_audit.parent

        while current != project_path and project_path in current.parents:
            if current.is_symlink():
                raise AuditError(
                    "Audit path or parent directory cannot be a symlink: "
                    f"{current}"
                )
            current = current.parent

        audit_file = lexical_audit.resolve(strict=False)
        audit_file.relative_to(project_path)

    except AuditError:
        raise
    except (OSError, RuntimeError, ValueError) as error:
        raise AuditError(
            "Audit path must remain inside project_directory"
        ) from error

    current = project_path

    for part in audit_file.relative_to(project_path).parts:
        current = current / part

        if current.is_symlink():
            raise AuditError(
                f"Audit path or parent directory cannot be a symlink: {current}"
            )

    if audit_file.exists():
        if audit_file.is_symlink():
            raise AuditError("Audit file cannot be a symlink")

        if audit_file.is_dir():
            raise AuditError(
                f"Audit path points to a directory: {audit_file}"
            )

        try:
            file_stat = audit_file.stat()
        except OSError as error:
            raise AuditError(
                f"Could not inspect audit file {audit_file}: {error}"
            ) from error

        if not stat.S_ISREG(file_stat.st_mode):
            raise AuditError(
                f"Audit path is not a regular file: {audit_file}"
            )

    return audit_file


def _safe_open_flags(base_flags: int) -> int:
    """Add platform no-follow and close-on-exec flags where available."""
    flags = base_flags

    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW

    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC

    return flags


@contextmanager
def _audit_lock(audit_file: Path) -> Iterator[None]:
    """Lock the audit file across the read-check-append sequence."""
    try:
        audit_file.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise AuditError(
            f"Could not create audit directory {audit_file.parent}: {error}"
        ) from error

    if audit_file.parent.is_symlink():
        raise AuditError(
            f"Audit directory cannot be a symlink: {audit_file.parent}"
        )

    lock_file = audit_file.with_name(audit_file.name + ".lock")

    if lock_file.is_symlink():
        raise AuditError(
            f"Audit lock file cannot be a symlink: {lock_file}"
        )

    try:
        lock_fd = os.open(
            lock_file,
            _safe_open_flags(os.O_RDWR | os.O_CREAT),
            0o600,
        )
    except OSError as error:
        raise AuditError(
            f"Could not open audit lock file {lock_file}: {error}"
        ) from error

    locked = False

    try:
        lock_stat = os.fstat(lock_fd)

        if not stat.S_ISREG(lock_stat.st_mode):
            raise AuditError(
                f"Audit lock path is not a regular file: {lock_file}"
            )

        if os.name == "nt":
            try:
                import msvcrt

                if lock_stat.st_size == 0:
                    try:
                        written = os.write(lock_fd, b"\0")

                        if written != 1:
                            raise OSError(
                                "Could not initialize audit lock file"
                            )

                        os.lseek(lock_fd, 0, os.SEEK_SET)

                    except OSError as error:
                        raise AuditError(
                            f"Could not initialize audit lock file: {lock_file}"
                        ) from error

                lock_error: OSError | None = None

                for _attempt in range(100):
                    try:
                        msvcrt.locking(
                            lock_fd,
                            msvcrt.LK_NBLCK,
                            1,
                        )
                        locked = True
                        break

                    except OSError as error:
                        lock_error = error

                        if getattr(error, "winerror", None) not in (32, 33):
                            raise AuditError(
                                f"Could not acquire audit lock: {lock_file}"
                            ) from error

                        time.sleep(0.05)

                if not locked:
                    raise AuditError(
                        f"Could not acquire audit lock: {lock_file}"
                    ) from lock_error

            except ImportError as error:
                raise AuditError(
                    "Windows audit locking is unavailable"
                ) from error

        else:
            try:
                import fcntl

                for _attempt in range(100):
                    try:
                        fcntl.flock(
                            lock_fd,
                            fcntl.LOCK_EX | fcntl.LOCK_NB,
                        )
                        locked = True
                        break

                    except (BlockingIOError, InterruptedError):
                        time.sleep(0.05)

                    except OSError as error:
                        raise AuditError(
                            f"Could not acquire audit lock: "
                            f"{lock_file}: {error}"
                        ) from error

                if not locked:
                    raise AuditError(
                        f"Could not acquire audit lock: {lock_file}"
                    )

            except ImportError as error:
                raise AuditError(
                    "Unix audit locking is unavailable"
                ) from error

        yield

    finally:
        earlier_exception = sys.exc_info()[1]
        unlock_error: BaseException | None = None

        if locked:
            try:
                if os.name == "nt":
                    import msvcrt

                    os.lseek(lock_fd, 0, os.SEEK_SET)
                    msvcrt.locking(
                        lock_fd,
                        msvcrt.LK_UNLCK,
                        1,
                    )
                else:
                    import fcntl

                    fcntl.flock(lock_fd, fcntl.LOCK_UN)

            except (OSError, ImportError) as error:
                unlock_error = error

        try:
            os.close(lock_fd)
        except OSError as error:
            if unlock_error is None:
                unlock_error = error

        if unlock_error is not None:
            if earlier_exception is not None:
                raise AuditError(
                    "Could not release audit lock; "
                    f"previous error: {earlier_exception}"
                ) from unlock_error

            raise AuditError(
                "Could not release audit lock"
            ) from unlock_error


def _validate_validation_result(
    value: object,
    line_number: int,
) -> dict[str, Any]:
    """Strictly validate a validation_result audit structure."""
    if type(value) is not dict:
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "validation_result must be an object"
        )

    required = (
        "performed",
        "valid",
        "status",
        "errors",
        "warnings",
    )

    if set(value) != set(required):
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "validation_result contains missing or unexpected fields"
        )

    if type(value["performed"]) is not bool:
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "validation_result.performed must be boolean"
        )

    if value["valid"] is not None and type(value["valid"]) is not bool:
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "validation_result.valid must be boolean or null"
        )

    if not isinstance(value["status"], str):
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "validation_result.status must be a string"
        )

    if value["status"] not in ("VALID", "INVALID", "NOT_PERFORMED"):
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "invalid validation_result.status"
        )

    if type(value["errors"]) is not list or any(
        not isinstance(error, str) for error in value["errors"]
    ):
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "validation_result.errors must contain strings"
        )

    if type(value["warnings"]) is not list or any(
        not isinstance(warning, str) for warning in value["warnings"]
    ):
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "validation_result.warnings must contain strings"
        )

    if value["performed"]:
        if value["status"] == "NOT_PERFORMED" or value["valid"] is None:
            raise AuditError(
                f"Malformed audit record on line {line_number}: "
                "performed validation has inconsistent fields"
            )

        if value["status"] == "VALID" and value["valid"] is not True:
            raise AuditError(
                f"Malformed audit record on line {line_number}: "
                "performed valid validation has inconsistent fields"
            )

        if value["status"] == "INVALID" and value["valid"] is not False:
            raise AuditError(
                f"Malformed audit record on line {line_number}: "
                "performed invalid validation has inconsistent fields"
            )

    elif (
        value["valid"] is not None
        or value["status"] != "NOT_PERFORMED"
    ):
        raise AuditError(
            f"Malformed audit record on line {line_number}: "
            "not-performed validation has inconsistent fields"
        )

    return value


def _check_audit_target(
    project_directory: Path,
    audit_file: Path,
) -> None:
    """Recheck containment and file type while an audit lock is held."""
    try:
        resolved = audit_file.resolve(strict=False)
        resolved.relative_to(project_directory)

    except (OSError, RuntimeError, ValueError) as error:
        raise AuditError(
            "Audit path escaped project_directory while locking"
        ) from error

    current = project_directory

    for part in audit_file.relative_to(project_directory).parts:
        current = current / part

        if current.is_symlink():
            raise AuditError(
                f"Audit path or parent directory cannot be a symlink: {current}"
            )

    if audit_file.exists():
        if audit_file.is_symlink() or audit_file.is_dir():
            raise AuditError(
                f"Audit file is unsafe or is a directory: {audit_file}"
            )

        try:
            file_stat = audit_file.stat()
        except OSError as error:
            raise AuditError(
                f"Could not inspect audit file {audit_file}: {error}"
            ) from error

        if not stat.S_ISREG(file_stat.st_mode):
            raise AuditError(
                f"Audit path is not a regular file: {audit_file}"
            )


def _timestamp_is_valid(value: object) -> bool:
    """Return True if the audit timestamp is a parseable string."""
    if not isinstance(value, str) or not value.strip():
        return False

    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _validate_application_record(
    record: dict[str, Any],
    line_number: int,
) -> None:
    """Validate an application event stored in the shared audit file."""
    allowed_fields = {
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

    if set(record) != allowed_fields:
        raise AuditError(
            f"Malformed application audit record on line {line_number}"
        )

    _validate_proposal_id(record["proposal_id"])

    for field_name in ("source_path", "documentation_path"):
        if not isinstance(record[field_name], str):
            raise AuditError(
                f"Malformed {field_name} on line {line_number}"
            )

    if not _timestamp_is_valid(record["timestamp"]):
        raise AuditError(
            f"Malformed application timestamp on line {line_number}"
        )

    if record["status"] not in (
        "SUCCEEDED",
        "FAILED",
        "CANCELED",
    ):
        raise AuditError(
            f"Invalid application status on line {line_number}"
        )

    for field_name in ("error_code", "message", "audit_status"):
        if not isinstance(record[field_name], str):
            raise AuditError(
                f"Malformed application {field_name} on line {line_number}"
            )


def _read_audit_decisions(audit_file: Path) -> set[str]:
    """Read shared audit records and return terminal approval decision IDs."""
    if not audit_file.exists():
        return set()

    if audit_file.is_symlink():
        raise AuditError(
            f"Audit file cannot be a symlink: {audit_file}"
        )

    if audit_file.is_dir():
        raise AuditError(
            f"Audit path points to a directory: {audit_file}"
        )

    flags = _safe_open_flags(os.O_RDONLY)

    try:
        audit_fd = os.open(audit_file, flags)
    except OSError as error:
        raise AuditError(
            f"Could not open audit file {audit_file}: {error}"
        ) from error

    terminal_ids: set[str] = set()

    try:
        file_stat = os.fstat(audit_fd)

        if not stat.S_ISREG(file_stat.st_mode):
            raise AuditError(
                f"Audit path is not a regular file: {audit_file}"
            )

        with os.fdopen(
            audit_fd,
            "r",
            encoding="utf-8",
            newline="",
        ) as audit:
            audit_fd = -1

            for line_number, line in enumerate(audit, start=1):
                if line == "":
                    continue

                if not line.strip():
                    raise AuditError(
                        f"Blank line in audit record on line {line_number}"
                    )

                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    raise AuditError(
                        f"Malformed audit record on line {line_number}: "
                        f"{error}"
                    ) from error

                if type(record) is not dict:
                    raise AuditError(
                        f"Malformed audit record on line {line_number}: "
                        "record must be a JSON object"
                    )

                event_type = record.get("event_type", "APPROVAL")

                if event_type == "APPLICATION":
                    _validate_application_record(
                        record,
                        line_number,
                    )
                    continue

                if event_type != "APPROVAL":
                    raise AuditError(
                        f"Unknown audit event type on line {line_number}"
                    )

                allowed_fields = {
                    "event_type",
                    "proposal_id",
                    "source_path",
                    "documentation_path",
                    "timestamp",
                    "reviewer",
                    "decision",
                    "reason",
                    "validation_result",
                }

                # Older approval records did not contain event_type.
                legacy_fields = allowed_fields - {"event_type"}

                if set(record) not in (allowed_fields, legacy_fields):
                    raise AuditError(
                        f"Malformed audit record on line {line_number}: "
                        "required fields are missing or unknown fields are present"
                    )

                proposal_id = _validate_proposal_id(
                    record["proposal_id"]
                )

                if not isinstance(record["source_path"], str):
                    raise AuditError(
                        f"Malformed source_path on line {line_number}"
                    )

                if not isinstance(record["documentation_path"], str):
                    raise AuditError(
                        f"Malformed documentation_path on line {line_number}"
                    )

                if not _timestamp_is_valid(record["timestamp"]):
                    raise AuditError(
                        f"Malformed timestamp on line {line_number}"
                    )

                if (
                    not isinstance(record["reviewer"], str)
                    or not record["reviewer"].strip()
                ):
                    raise AuditError(
                        f"Malformed reviewer on line {line_number}"
                    )

                if record["decision"] not in (
                    "APPROVED",
                    "REJECTED",
                ):
                    raise AuditError(
                        f"Unknown decision on line {line_number}: "
                        f"{record['decision']}"
                    )

                if not isinstance(record["reason"], str):
                    raise AuditError(
                        f"Malformed reason on line {line_number}"
                    )

                validation_result = _validate_validation_result(
                    record["validation_result"],
                    line_number,
                )

                if record["decision"] == "APPROVED":
                    if (
                        validation_result["performed"] is not True
                        or validation_result["valid"] is not True
                        or validation_result["status"] != "VALID"
                    ):
                        raise AuditError(
                            f"Malformed APPROVED audit record on line "
                            f"{line_number}: validation did not pass"
                        )

                elif record["decision"] == "REJECTED":
                    if validation_result["status"] == "NOT_PERFORMED":
                        if (
                            validation_result["performed"] is not False
                            or validation_result["valid"] is not None
                        ):
                            raise AuditError(
                                f"Malformed REJECTED audit record on line "
                                f"{line_number}: inconsistent NOT_PERFORMED validation"
                            )

                    elif validation_result["performed"] is not True:
                        raise AuditError(
                            f"Malformed REJECTED audit record on line "
                            f"{line_number}: validation metadata is inconsistent"
                        )

                terminal_ids.add(proposal_id)

    except AuditError:
        raise

    except (OSError, UnicodeDecodeError) as error:
        raise AuditError(
            f"Could not read audit file {audit_file}: {error}"
        ) from error

    finally:
        earlier_exception = sys.exc_info()[0]

        if audit_fd >= 0:
            try:
                os.close(audit_fd)
            except OSError as error:
                if earlier_exception is None:
                    raise AuditError(
                        f"Could not close audit file {audit_file}: {error}"
                    ) from error

    return terminal_ids


def _ensure_no_duplicate_decision(
    audit_file: Path,
    proposal_id: str,
) -> None:
    """Reject a second terminal decision for the same proposal ID."""
    terminal_ids = _read_audit_decisions(audit_file)

    if proposal_id in terminal_ids:
        raise ApprovalError(
            f"Proposal {proposal_id} already has an APPROVED or REJECTED decision"
        )


def _validation_not_performed() -> dict[str, Any]:
    """Describe PENDING rejection without pretending validation ran."""
    return {
        "performed": False,
        "valid": None,
        "status": "NOT_PERFORMED",
        "errors": [],
        "warnings": [],
    }


def _write_audit_record(
    audit_file: Path,
    proposal: dict[str, Any],
    proposal_id: str,
    reviewer: str,
    decision: str,
    reason: str,
    validation_result: dict[str, Any],
) -> None:
    """Append one approval event to the shared JSON Lines audit file."""
    if "performed" not in validation_result:
        validation_result = {
            "performed": True,
            "valid": validation_result.get("valid"),
            "status": validation_result.get("status"),
            "errors": validation_result.get("errors", []),
            "warnings": validation_result.get("warnings", []),
        }

    record = {
        "event_type": "APPROVAL",
        "proposal_id": proposal_id,
        "source_path": proposal.get("source_path"),
        "documentation_path": proposal.get("documentation_path"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "reviewer": reviewer,
        "decision": decision,
        "reason": reason,
        "validation_result": validation_result,
    }

    flags = _safe_open_flags(
        os.O_WRONLY | os.O_APPEND | os.O_CREAT
    )

    try:
        audit_fd = os.open(
            audit_file,
            flags,
            0o600,
        )
    except OSError as error:
        raise AuditError(
            f"Could not open audit file {audit_file}: {error}"
        ) from error

    try:
        file_stat = os.fstat(audit_fd)

        if not stat.S_ISREG(file_stat.st_mode):
            raise AuditError(
                f"Audit path is not a regular file: {audit_file}"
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
                raise AuditError(
                    f"Could not append audit record to {audit_file}"
                )

            written += count

        os.fsync(audit_fd)

    except AuditError:
        raise

    except (OSError, UnicodeEncodeError, TypeError) as error:
        raise AuditError(
            f"Could not write audit record to {audit_file}: {error}"
        ) from error

    finally:
        earlier_exception = sys.exc_info()[0]

        try:
            os.close(audit_fd)
        except OSError as error:
            if earlier_exception is None:
                raise AuditError(
                    f"Could not close audit file {audit_file}: {error}"
                ) from error


def validate_proposal(proposal: object) -> dict[str, Any]:
    """Validate a PENDING proposal and return a copied VALIDATED proposal."""
    proposal_dict = _require_exact_proposal(proposal)

    if proposal_dict.get("status") != "PENDING":
        raise ApprovalError(
            "proposal must have status PENDING before validation"
        )

    try:
        validation = validate_content(proposal_dict)
    except ContentValidationError as error:
        raise ApprovalError(
            f"Proposal input could not be validated: {error}"
        ) from error

    if (
        not isinstance(validation, dict)
        or validation.get("valid") is not True
    ):
        errors = (
            validation.get("errors", [])
            if isinstance(validation, dict)
            else []
        )

        if isinstance(errors, list) and errors:
            detail = "; ".join(str(error) for error in errors)
        else:
            detail = "content validation failed"

        raise ApprovalError(detail)

    validated = _copy_proposal(proposal_dict)
    validated["status"] = "VALIDATED"

    return validated


def approve_proposal(
    proposal: object,
    reviewer: object,
    project_directory: object,
    reason: object = "",
    audit_path: object = None,
) -> dict[str, Any]:
    """Approve a VALIDATED proposal after validation and persistent audit checks.

    project_directory identifies the selected project.
    audit_path is optional; relative paths are resolved inside project_directory.
    reason is optional for approval.
    """
    audit_file = _audit_file_path(
        project_directory,
        audit_path,
    )

    proposal_dict = _require_exact_proposal(proposal)
    reviewer_name = _require_reviewer(reviewer)
    reason_text = _require_reason(reason, required=False)

    _require_audit_paths(proposal_dict)

    if proposal_dict.get("status") != "VALIDATED":
        raise ApprovalError(
            "proposal must have status VALIDATED before approval"
        )

    proposal_id = _proposal_id(proposal_dict)

    with _audit_lock(audit_file):
        _check_audit_target(
            _resolve_project_directory(project_directory),
            audit_file,
        )

        _ensure_no_duplicate_decision(
            audit_file,
            proposal_id,
        )

        validation_candidate = _copy_proposal(proposal_dict)
        validation_candidate["status"] = "PENDING"

        try:
            validation = validate_content(validation_candidate)
        except ContentValidationError as error:
            raise ApprovalError(
                f"A validated proposal could not be revalidated: {error}"
            ) from error

        if (
            not isinstance(validation, dict)
            or validation.get("valid") is not True
        ):
            raise ApprovalError(
                "A validated proposal cannot be approved if it is invalid"
            )

        approved = _copy_proposal(proposal_dict)
        approved["status"] = "APPROVED"
        approved["proposal_id"] = proposal_id

        _ensure_no_duplicate_decision(
            audit_file,
            proposal_id,
        )

        _write_audit_record(
            audit_file,
            approved,
            proposal_id,
            reviewer_name,
            "APPROVED",
            reason_text,
            validation,
        )

        return approved


def reject_proposal(
    proposal: object,
    reviewer: object,
    reason: object,
    project_directory: object,
    audit_path: object = None,
) -> dict[str, Any]:
    """Reject a PENDING or VALIDATED proposal and persist the decision.

    project_directory is required.
    reason is required and must be non-empty.
    audit_path is optional and must remain inside project_directory.
    """
    audit_file = _audit_file_path(
        project_directory,
        audit_path,
    )

    proposal_dict = _require_exact_proposal(proposal)
    reviewer_name = _require_reviewer(reviewer)
    reason_text = _require_reason(reason, required=True)

    _require_audit_paths(proposal_dict)

    status = proposal_dict.get("status")

    if status not in ("PENDING", "VALIDATED"):
        raise ApprovalError(
            "proposal must have status PENDING or VALIDATED before rejection"
        )

    proposal_id = _proposal_id(proposal_dict)

    with _audit_lock(audit_file):
        _check_audit_target(
            _resolve_project_directory(project_directory),
            audit_file,
        )

        _ensure_no_duplicate_decision(
            audit_file,
            proposal_id,
        )

        if status == "VALIDATED":
            validation_candidate = _copy_proposal(proposal_dict)
            validation_candidate["status"] = "PENDING"

            try:
                validation = validate_content(validation_candidate)
            except ContentValidationError as error:
                raise ApprovalError(
                    f"A validated proposal could not be revalidated: {error}"
                ) from error

            if not isinstance(validation, dict):
                raise ApprovalError(
                    "Validation result must be a dictionary"
                )

            if validation.get("valid") is not True:
                raise ApprovalError(
                    "A validated proposal cannot be rejected when revalidation fails"
                )

        else:
            validation = _validation_not_performed()

        rejected = _copy_proposal(proposal_dict)
        rejected["status"] = "REJECTED"
        rejected["proposal_id"] = proposal_id

        _ensure_no_duplicate_decision(
            audit_file,
            proposal_id,
        )

        _write_audit_record(
            audit_file,
            rejected,
            proposal_id,
            reviewer_name,
            "REJECTED",
            reason_text,
            validation,
        )

        return rejected
