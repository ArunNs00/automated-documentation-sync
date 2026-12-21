
"""Comprehensive tests for safe documentation file operations."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path

import pytest

import src.file_operations as file_operations
from src.approval_service import approve_proposal, validate_proposal
from src.file_operations import (
    apply_approved_proposal,
    apply_approved_proposals,
)


AUDIT_RELATIVE_PATH = Path(".automated-doc-sync") / "audit.jsonl"

VALID_PROPOSED_CONTENT = (
    "# Example\n\n"
    "## Automated Source Changes\n\n"
    "Updated documentation content.\n"
)


def make_project(tmp_path: Path) -> Path:
    """Create an isolated project directory."""
    project = tmp_path / "project"
    project.mkdir()
    return project


def make_proposal(
    project: Path,
    relative_path: str = "docs/example.md",
    proposed_content: str = VALID_PROPOSED_CONTENT,
    status: str = "APPROVED",
    proposal_id: str | None = None,
    audit_path: Path | None = None,
    initial_content: bytes = b"# Example\n",
) -> dict[str, object]:
    """Create a proposal with a genuine approval audit record."""
    target = project / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)

    if not target.exists():
        target.write_bytes(initial_content)

    original_raw = target.read_bytes()

    pending_proposal = {
        "source_path": "src/example.py",
        "documentation_path": relative_path,
        "original_content": original_raw.decode("utf-8"),
        "proposed_content": proposed_content,
        "original_content_hash": hashlib.sha256(
            original_raw
        ).hexdigest(),
        "status": "PENDING",
    }

    validated_proposal = validate_proposal(pending_proposal)

    approved_proposal = approve_proposal(
        validated_proposal,
        reviewer="Test Reviewer",
        project_directory=project,
        reason="Approved for automated test",
        audit_path=audit_path,
    )

    if status != "APPROVED":
        approved_proposal["status"] = status

    if proposal_id is not None:
        approved_proposal["proposal_id"] = proposal_id

    return approved_proposal


def audit_file_for(
    project: Path,
    audit_path: Path | None = None,
) -> Path:
    """Return the expected audit file path."""
    if audit_path is None:
        return project / AUDIT_RELATIVE_PATH

    if audit_path.is_absolute():
        return audit_path

    return project / audit_path


def read_audit_records(audit_file: Path) -> list[dict[str, object]]:
    """Read JSON Lines audit records."""
    if not audit_file.exists():
        return []

    return [
        json.loads(line)
        for line in audit_file.read_text(
            encoding="utf-8"
        ).splitlines()
        if line
    ]


def application_records(
    audit_file: Path,
) -> list[dict[str, object]]:
    """Return only application events from the shared audit file."""
    return [
        record
        for record in read_audit_records(audit_file)
        if record.get("event_type") == "APPLICATION"
    ]


def append_raw_application_record(
    audit_file: Path,
    **overrides: object,
) -> None:
    """Append a test application record to an existing audit file."""
    record: dict[str, object] = {
        "event_type": "APPLICATION",
        "proposal_id": "0" * 64,
        "source_path": "src/example.py",
        "documentation_path": "docs/example.md",
        "timestamp": "2026-01-01T00:00:00+00:00",
        "status": "SUCCEEDED",
        "error_code": "",
        "message": "Test application event",
        "audit_status": "SUCCEEDED",
    }
    record.update(overrides)

    with audit_file.open("a", encoding="utf-8") as audit:
        audit.write(json.dumps(record) + "\n")


# ---------------------------------------------------------------------------
# Successful application and proposal lifecycle
# ---------------------------------------------------------------------------


def test_valid_approved_proposal_is_applied(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    target = project / "docs/example.md"

    assert result["status"] == "SUCCEEDED"
    assert result["audit_status"] == "SUCCEEDED"
    assert target.read_text(encoding="utf-8") == proposal["proposed_content"]


@pytest.mark.parametrize(
    "status",
    ["PENDING", "REJECTED", "VALIDATED", "FAILED"],
)
def test_non_approved_status_is_rejected(
    tmp_path: Path,
    status: str,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project, status=status)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"


def test_missing_required_field_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    del proposal["source_path"]

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"


@pytest.mark.parametrize(
    "proposal_id",
    [None, "", "short", "g" * 64, "x" * 63],
)
def test_missing_malformed_and_non_hex_proposal_ids_are_rejected(
    tmp_path: Path,
    proposal_id: str | None,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    proposal["proposal_id"] = proposal_id

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"
    assert (project / "docs/example.md").read_bytes() == b"# Example\n"


def test_computed_proposal_id_accepts_uppercase_hex(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    proposal["proposal_id"] = str(
        proposal["proposal_id"]
    ).upper()

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"


@pytest.mark.parametrize(
    "proposal_id",
    [123, [], {}, True],
)
def test_invalid_proposal_id_types_are_rejected(
    tmp_path: Path,
    proposal_id: object,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    proposal["proposal_id"] = proposal_id

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"


def test_original_proposal_is_not_modified(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    original_copy = dict(proposal)

    apply_approved_proposal(project, proposal)

    assert proposal == original_copy


def test_proposal_without_a_genuine_approval_is_rejected(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    audit_file = project / AUDIT_RELATIVE_PATH
    records = read_audit_records(audit_file)

    audit_file.write_text("", encoding="utf-8")

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "APPROVAL_VERIFICATION_FAILED"
    assert records


# ---------------------------------------------------------------------------
# Path validation and filesystem safety
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "documentation_path",
    [
        "/tmp/example.md",
        "../outside.md",
        "C:docs/example.md",
        "C:\\docs\\example.md",
        "",
        "docs/../outside.md",
    ],
)
def test_absolute_traversal_and_invalid_paths_are_rejected(
    tmp_path: Path,
    documentation_path: str,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    proposal["documentation_path"] = documentation_path

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"


def test_valid_relative_documentation_path(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project, "docs/example.md")

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"


def test_non_markdown_documentation_path_is_rejected(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    proposal["documentation_path"] = "docs/example.txt"

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"


def test_missing_target_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    (project / "docs/example.md").unlink()

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PATH"


def test_directory_target_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    target = project / "docs/example.md"
    target.unlink()
    target.mkdir()

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PATH"


def test_outside_project_resolved_path_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside\n", encoding="utf-8")
    proposal = make_proposal(project)

    original_resolve = Path.resolve

    def fake_resolve(
        path: Path,
        *args: object,
        **kwargs: object,
    ) -> Path:
        if path.name == "example.md":
            return outside
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", fake_resolve)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PATH"


def test_symlink_target_is_rejected_when_supported(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside\n", encoding="utf-8")

    target = project / "docs/example.md"
    target.parent.mkdir(parents=True)

    try:
        target.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported")

    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"


def test_symlink_parent_is_rejected_when_supported(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()

    (outside / "example.md").write_text(
        "# Example\n",
        encoding="utf-8",
    )

    link = project / "docs"

    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported")

    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"


# ---------------------------------------------------------------------------
# Content hashes, stale files, and encoding
# ---------------------------------------------------------------------------


def test_matching_original_sha256_succeeds(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"


def test_changed_documentation_returns_stale(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    (project / "docs/example.md").write_text(
        "# Changed\n",
        encoding="utf-8",
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "STALE"


def test_invalid_hash_format_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    proposal["original_content_hash"] = "not-a-hash"

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"


def test_invalid_utf8_document_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    target = project / "docs/example.md"
    target.write_bytes(b"\xff")

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "ENCODING_ERROR"


@pytest.mark.parametrize(
    "proposed_content",
    ["", "   ", None, 123],
)
def test_invalid_proposed_content_is_rejected(
    tmp_path: Path,
    proposed_content: object,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    proposal["proposed_content"] = proposed_content

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"


def test_target_changed_between_initial_and_final_hash_checks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    target = project / "docs/example.md"

    original_read_bytes = Path.read_bytes
    read_count = 0

    def change_on_second_read(path: Path) -> bytes:
        nonlocal read_count

        data = original_read_bytes(path)

        if path == target:
            read_count += 1

            if read_count >= 2:
                target.write_bytes(b"# External change\n")

        return data

    monkeypatch.setattr(
        Path,
        "read_bytes",
        change_on_second_read,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "STALE"


# ---------------------------------------------------------------------------
# Newline handling and permissions
# ---------------------------------------------------------------------------


def test_successful_lf_replacement(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    proposed_content = (
        "# New\n\n"
        "## Automated Source Changes\n\n"
        "Updated LF documentation.\n"
    )

    proposal = make_proposal(
        project,
        initial_content=b"# Old\nSecond\n",
        proposed_content=proposed_content,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"
    assert (
        project / "docs/example.md"
    ).read_bytes() == proposed_content.encode("utf-8")


def test_successful_crlf_replacement(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    proposed_content = (
        "# New\n\n"
        "## Automated Source Changes\n\n"
        "Updated CRLF documentation.\n"
    )

    proposal = make_proposal(
        project,
        initial_content=b"# Old\r\nSecond\r\n",
        proposed_content=proposed_content,
    )

    result = apply_approved_proposal(project, proposal)

    expected_content = proposed_content.replace(
        "\n",
        "\r\n",
    )

    assert result["status"] == "SUCCEEDED"
    assert (
        project / "docs/example.md"
    ).read_bytes() == expected_content.encode("utf-8")


def test_permissions_are_preserved_where_supported(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    target = project / "docs/example.md"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"# Old\n")
    target.chmod(
        stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP
    )

    original_mode = stat.S_IMODE(target.stat().st_mode)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"
    assert stat.S_IMODE(target.stat().st_mode) == original_mode


# ---------------------------------------------------------------------------
# Temporary-file and replacement failures
# ---------------------------------------------------------------------------


def test_fdopen_failure_returns_failed_and_cleans_temp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_fdopen(
        *args: object,
        **kwargs: object,
    ) -> object:
        raise OSError("forced fdopen failure")

    monkeypatch.setattr(
        file_operations.os,
        "fdopen",
        fail_fdopen,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert list(project.glob(".automated-doc-sync-*")) == []


def test_write_failure_returns_failed_and_cleans_temp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    original_close = file_operations.os.close

    class FailingTemporaryFile:
        def __init__(self, descriptor: int) -> None:
            self.descriptor = descriptor
            self.closed = False

        def __enter__(self) -> "FailingTemporaryFile":
            return self

        def __exit__(
            self,
            exc_type: object,
            exc_value: object,
            traceback: object,
        ) -> None:
            self.close()

        def __iter__(self):
            raise OSError("forced write failure")

        def write(self, data: bytes) -> int:
            raise OSError("forced write failure")

        def flush(self) -> None:
            return None

        def fileno(self) -> int:
            return self.descriptor

        def close(self) -> None:
            if not self.closed:
                self.closed = True
                original_close(self.descriptor)

    def fail_fdopen(
        descriptor: int,
        *args: object,
        **kwargs: object,
    ) -> FailingTemporaryFile:
        return FailingTemporaryFile(descriptor)

    monkeypatch.setattr(
        file_operations.os,
        "fdopen",
        fail_fdopen,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert list(project.glob(".automated-doc-sync-*")) == []


def test_fsync_failure_returns_failed_and_cleans_temp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_fsync(fd: int) -> None:
        raise OSError("forced fsync failure")

    monkeypatch.setattr(
        file_operations.os,
        "fsync",
        fail_fsync,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert list(project.glob(".automated-doc-sync-*")) == []


def test_os_replace_failure_returns_failed_and_cleans_temp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_replace(src: object, dst: object) -> None:
        raise OSError("forced replace failure")

    monkeypatch.setattr(
        file_operations.os,
        "replace",
        fail_replace,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "WRITE_ERROR"
    assert list(project.glob(".automated-doc-sync-*")) == []


def test_temp_unlink_failure_reports_cleanup_detail(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_replace(src: object, dst: object) -> None:
        raise OSError("forced replace failure")

    def fail_unlink(
        self: Path,
        *args: object,
        **kwargs: object,
    ) -> None:
        raise OSError("forced unlink failure")

    monkeypatch.setattr(
        file_operations.os,
        "replace",
        fail_replace,
    )
    monkeypatch.setattr(
        Path,
        "unlink",
        fail_unlink,
    )

    result = apply_approved_proposal(project, proposal)

    message = str(result["message"]).lower()

    assert result["status"] == "FAILED"
    assert "replace failure" in message
    assert "cleanup" in message
    assert "failed" in message
    assert "unlink failure" in message


# ---------------------------------------------------------------------------
# Shared audit file and audit record structure
# ---------------------------------------------------------------------------


def test_default_application_audit_location(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)
    audit_file = project / AUDIT_RELATIVE_PATH

    assert result["audit_status"] == "SUCCEEDED"
    assert audit_file.exists()


def test_custom_audit_path_is_shared_by_approval_and_application(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    audit_file = project / "logs/application.jsonl"

    proposal = make_proposal(
        project,
        audit_path=audit_file,
    )

    result = apply_approved_proposal(
        project,
        proposal,
        audit_file,
    )

    assert result["status"] == "SUCCEEDED"
    assert result["audit_status"] == "SUCCEEDED"
    assert audit_file.exists()

    records = read_audit_records(audit_file)

    assert any(
        record.get("event_type") == "APPROVAL"
        for record in records
    )
    assert any(
        record.get("event_type") == "APPLICATION"
        for record in records
    )


def test_outside_project_audit_path_is_rejected(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    outside = tmp_path / "outside.jsonl"

    result = apply_approved_proposal(
        project,
        proposal,
        outside,
    )

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_directory_audit_path_is_rejected(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    audit_directory = project / "audit"
    audit_directory.mkdir()

    result = apply_approved_proposal(
        project,
        proposal,
        audit_directory,
    )

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_symlink_audit_parent_is_rejected_when_supported(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    outside = tmp_path / "outside"
    outside.mkdir()

    link = project / "audit-link"

    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported")

    result = apply_approved_proposal(
        project,
        proposal,
        project / "audit-link/application.jsonl",
    )

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_special_file_audit_path_is_rejected_when_supported(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO special files are not supported")

    fifo = project / "audit.fifo"
    os.mkfifo(fifo)

    proposal = make_proposal(project)

    result = apply_approved_proposal(
        project,
        proposal,
        fifo,
    )

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_valid_application_audit_record_has_required_fields(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    apply_approved_proposal(project, proposal)

    records = application_records(project / AUDIT_RELATIVE_PATH)
    assert len(records) == 1

    record = records[0]

    assert set(record) == {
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

    assert record["event_type"] == "APPLICATION"
    assert len(record["proposal_id"]) == 64
    assert record["status"] == "SUCCEEDED"
    assert record["audit_status"] == "SUCCEEDED"
    assert record["error_code"] == ""


def test_approval_and_application_events_share_one_file(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    apply_approved_proposal(project, proposal)

    records = read_audit_records(project / AUDIT_RELATIVE_PATH)
    event_types = [record["event_type"] for record in records]

    assert event_types.count("APPROVAL") == 1
    assert event_types.count("APPLICATION") == 1


def test_audit_record_does_not_contain_document_content(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    original_content = proposal["original_content"]
    proposed_content = proposal["proposed_content"]

    apply_approved_proposal(project, proposal)

    audit_text = (
        project / AUDIT_RELATIVE_PATH
    ).read_text(encoding="utf-8")

    assert str(original_content) not in audit_text
    assert str(proposed_content) not in audit_text


# ---------------------------------------------------------------------------
# Malformed shared audit history
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "audit_text",
    [
        "{bad json}\n",
        "\n",
        "{}\n",
        '{"proposal_id":"bad"}\n',
    ],
)
def test_malformed_audit_log_fails_closed(
    tmp_path: Path,
    audit_text: str,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    audit_file = project / AUDIT_RELATIVE_PATH
    audit_file.write_text(
        audit_text,
        encoding="utf-8",
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_non_utf8_audit_log_fails_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    audit_file = project / AUDIT_RELATIVE_PATH
    audit_file.write_bytes(b"\xff")

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_missing_final_newline_fails_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    audit_file = project / AUDIT_RELATIVE_PATH
    audit_file.write_text(
        "{}",
        encoding="utf-8",
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_empty_audit_message_fails_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    audit_file = project / AUDIT_RELATIVE_PATH
    append_raw_application_record(
        audit_file,
        message="",
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_empty_failed_error_code_fails_closed(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    audit_file = project / AUDIT_RELATIVE_PATH
    append_raw_application_record(
        audit_file,
        status="FAILED",
        error_code="",
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


@pytest.mark.parametrize(
    "record_overrides",
    [
        {
            "status": "SUCCEEDED",
            "error_code": "STALE",
        },
        {
            "status": "FAILED",
            "error_code": "STALE",
            "audit_status": "FAILED",
        },
    ],
)
def test_contradictory_application_audit_record_is_rejected(
    tmp_path: Path,
    record_overrides: dict[str, object],
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    audit_file = project / AUDIT_RELATIVE_PATH
    append_raw_application_record(
        audit_file,
        **record_overrides,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


# ---------------------------------------------------------------------------
# Audit writing and locking failures
# ---------------------------------------------------------------------------


def test_audit_append_failure_returns_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_append(
        *args: object,
        **kwargs: object,
    ) -> object:
        raise OSError("forced audit append failure")

    monkeypatch.setattr(
        file_operations,
        "_append_application_audit",
        fail_append,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "AUDIT_ERROR"
    assert result["audit_status"] == "FAILED"
    assert "forced audit append failure" in str(
        result["audit_error"]
    )

    target = project / "docs/example.md"
    assert target.read_text(encoding="utf-8") == proposal["proposed_content"]


def test_audit_fsync_failure_returns_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    original_fsync = file_operations.os.fsync
    fsync_calls = 0

    def fail_audit_fsync(fd: int) -> None:
        nonlocal fsync_calls
        fsync_calls += 1

        if fsync_calls == 2:
            raise OSError("forced audit fsync failure")

        original_fsync(fd)

    monkeypatch.setattr(
        file_operations.os,
        "fsync",
        fail_audit_fsync,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "AUDIT_ERROR"
    assert result["audit_status"] == "FAILED"
    assert "forced audit fsync failure" in str(
        result["audit_error"]
    )

    target = project / "docs/example.md"
    assert target.read_text(encoding="utf-8") == proposal["proposed_content"]


def test_audit_close_failure_returns_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_close(fd: int) -> None:
        raise OSError("forced audit close failure")

    monkeypatch.setattr(
        file_operations.os,
        "close",
        fail_close,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_application_success_audit_success_combination(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"
    assert result["error_code"] is None
    assert result["audit_status"] == "SUCCEEDED"


def test_application_success_audit_failure_combination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_audit(
        *args: object,
        **kwargs: object,
    ) -> object:
        raise OSError("forced audit failure")

    monkeypatch.setattr(
        file_operations,
        "_append_application_audit",
        fail_audit,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "AUDIT_ERROR"
    assert result["audit_status"] == "FAILED"
    assert "replaced" in str(result["message"]).lower()

    target = project / "docs/example.md"
    assert target.read_text(encoding="utf-8") == proposal["proposed_content"]


def test_application_failure_audit_success_combination(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project, status="PENDING")

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"
    assert result["audit_status"] == "SUCCEEDED"


def test_application_failure_audit_failure_combination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project, status="PENDING")

    def fail_open(
        *args: object,
        **kwargs: object,
    ) -> object:
        raise OSError("forced audit open failure")

    monkeypatch.setattr(
        file_operations.os,
        "open",
        fail_open,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"
    assert result["audit_status"] == "FAILED"
    assert "forced audit open failure" in str(result["message"])


def test_lock_acquisition_failure_returns_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_lock_open(
        *args: object,
        **kwargs: object,
    ) -> object:
        raise PermissionError("forced lock failure")

    monkeypatch.setattr(
        file_operations.os,
        "open",
        fail_lock_open,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_unlock_failure_is_reported_as_audit_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if os.name != "posix":
        pytest.skip("Unlock-specific test is POSIX-only")

    import fcntl

    project = make_project(tmp_path)
    proposal = make_proposal(project)

    original_flock = fcntl.flock

    def fail_unlock(fd: int, operation: int) -> None:
        if operation & fcntl.LOCK_UN:
            raise OSError("forced unlock failure")

        original_flock(fd, operation)

    monkeypatch.setattr(fcntl, "flock", fail_unlock)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_lock_descriptor_close_failure_is_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    original_close = file_operations.os.close
    close_calls = 0

    def fail_first_close(fd: int) -> None:
        nonlocal close_calls
        close_calls += 1

        if close_calls == 1:
            raise OSError("forced lock close failure")

        original_close(fd)

    monkeypatch.setattr(
        file_operations.os,
        "close",
        fail_first_close,
    )

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"


def test_append_and_unlock_failure_preserves_primary_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if os.name != "posix":
        pytest.skip("Unlock-specific test is POSIX-only")

    import fcntl

    project = make_project(tmp_path)
    proposal = make_proposal(project)

    original_flock = fcntl.flock

    def fail_unlock(fd: int, operation: int) -> None:
        if operation & fcntl.LOCK_UN:
            raise OSError("unlock failure")

        original_flock(fd, operation)

    monkeypatch.setattr(
        fcntl,
        "flock",
        fail_unlock,
    )

    monkeypatch.setattr(
        file_operations.os,
        "write",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            OSError("primary append failure")
        ),
    )

    result = apply_approved_proposal(project, proposal)

    assert result["audit_status"] == "FAILED"
    assert "primary append failure" in str(
        result["audit_error"]
    )


# ---------------------------------------------------------------------------
# Batch processing and cancellation
# ---------------------------------------------------------------------------


def test_multiple_successful_proposals_preserve_order(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    first = make_proposal(project, "docs/first.md")
    second = make_proposal(project, "docs/second.md")

    results = apply_approved_proposals(
        project,
        [first, second],
    )

    assert [
        result["documentation_path"]
        for result in results
    ] == [
        "docs/first.md",
        "docs/second.md",
    ]

    assert all(
        result["status"] == "SUCCEEDED"
        for result in results
    )



def test_failed_proposal_cancels_later_proposals(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    bad = make_proposal(project)
    bad["status"] = "PENDING"

    good = make_proposal(
        project,
        "docs/second.md",
    )

    results = apply_approved_proposals(
        project,
        [bad, good],
    )

    assert results[0]["status"] == "FAILED"
    assert results[1]["status"] == "CANCELED"

    # Confirm the second document remains unchanged.
    assert (
        project / "docs/second.md"
    ).read_text(encoding="utf-8") == "# Example\n"

    # Read application events from the shared audit file.
    audit_file = project / AUDIT_RELATIVE_PATH
    records = application_records(audit_file)

    assert len(records) == 2

    failed_record = next(
        record
        for record in records
        if record["proposal_id"] == bad["proposal_id"]
    )

    canceled_record = next(
        record
        for record in records
        if record["proposal_id"] == good["proposal_id"]
    )

    # Verify the failed application audit event.
    assert failed_record["status"] == "FAILED"
    assert failed_record["error_code"] == "INVALID_PROPOSAL"
    assert failed_record["audit_status"] == "SUCCEEDED"

    # Verify the canceled application audit event.
    assert canceled_record["status"] == "CANCELED"
    assert canceled_record["error_code"] == "BATCH_STOPPED"
    assert canceled_record["audit_status"] == "SUCCEEDED"



def test_audit_failure_cancels_later_proposals(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    first = make_proposal(project, "docs/first.md")
    second = make_proposal(project, "docs/second.md")

    audit_file = project / AUDIT_RELATIVE_PATH
    audit_file.write_text(
        "{bad}\n",
        encoding="utf-8",
    )

    results = apply_approved_proposals(
        project,
        [first, second],
    )

    assert [
        result["status"]
        for result in results
    ] == [
        "FAILED",
        "CANCELED",
    ]

    assert all(
        result["audit_status"] == "FAILED"
        for result in results
    )
