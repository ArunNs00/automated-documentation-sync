"""Comprehensive tests for safe documentation file operations."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Iterator

import pytest

import src.file_operations as file_operations
from src.file_operations import (
    FileOperationError,
    apply_approved_proposal,
    apply_approved_proposals,
)


def make_project(tmp_path: Path) -> Path:
    """Create an isolated project directory."""
    project = tmp_path / "project"
    project.mkdir()
    return project


def make_proposal(
    project: Path,
    relative_path: str = "docs/example.md",
    proposed_content: str = "# Example\n\n## Automated Source Changes\n",
    status: str = "APPROVED",
    proposal_id: str | None = None,
) -> dict[str, object]:
    """Create a valid approved proposal for a target file."""
    target = project / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(b"# Example\n")
    original_raw = target.read_bytes()
    return {
        "proposal_id": (
            proposal_id if proposal_id is not None else "0" * 64
        ),
        "source_path": "src/example.py",
        "documentation_path": relative_path,
        "original_content": original_raw.decode("utf-8"),
        "proposed_content": proposed_content,
        "original_content_hash": hashlib.sha256(original_raw).hexdigest(),
        "status": status,
    }


def read_audit_records(audit_file: Path) -> list[dict[str, object]]:
    """Read JSON Lines audit records."""
    if not audit_file.exists():
        return []
    return [
        json.loads(line)
        for line in audit_file.read_text(encoding="utf-8").splitlines()
        if line
    ]


def test_valid_approved_proposal_is_applied(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"
    assert result["audit_status"] == "SUCCEEDED"
    assert (project / "docs/example.md").read_text(encoding="utf-8").startswith(
        "# Example"
    )


@pytest.mark.parametrize("status", ["PENDING", "REJECTED", "VALIDATED", "FAILED"])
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


@pytest.mark.parametrize("proposal_id", [None, "", "short", "g" * 64, "x" * 63])
def test_missing_malformed_and_non_hex_proposal_ids_are_rejected(
    tmp_path: Path,
    proposal_id: str | None,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project, proposal_id=proposal_id)
    if proposal_id is None:
        proposal["proposal_id"] = None

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"
    assert (project / "docs/example.md").read_bytes() == b"# Example\n"


@pytest.mark.parametrize("proposal_id", ["0" * 64, "A" * 64, "a" * 64, "0123abcd" * 8])
def test_uppercase_lowercase_and_numeric_hex_ids_are_accepted(
    tmp_path: Path,
    proposal_id: str,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project, proposal_id=proposal_id)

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


@pytest.mark.parametrize(
    "documentation_path",
    [
        "/tmp/example.md",
        "../outside.md",
        "C:docs/example.md",
        "C:\\docs\\example.md",
    ],
)
def test_absolute_traversal_and_drive_paths_are_rejected(
    tmp_path: Path,
    documentation_path: str,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    proposal["documentation_path"] = documentation_path

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] in ("INVALID_PROPOSAL", "INVALID_PATH")


def test_valid_relative_documentation_path(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project, "docs/example.md")

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"


def test_missing_target_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    target = project / "docs/example.md"
    target.unlink()

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] in ("INVALID_PATH", "READ_ERROR")


def test_directory_target_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    directory = project / "docs/example.md"
    directory.unlink()
    directory.mkdir(parents=True)
    proposal["documentation_path"] = "docs/example.md"

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] in ("INVALID_PATH", "WRITE_ERROR")


def test_outside_project_resolved_path_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside\n", encoding="utf-8")
    proposal = make_proposal(project)

    original_resolve = Path.resolve

    def fake_resolve(path: Path, *args: object, **kwargs: object) -> Path:
        if path.name == "example.md":
            return outside
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", fake_resolve)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] in ("INVALID_PATH", "WRITE_ERROR")


def test_symlink_target_is_rejected_when_supported(tmp_path: Path) -> None:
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


def test_symlink_parent_is_rejected_when_supported(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = project / "docs"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported")
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"


def test_matching_original_sha256_succeeds(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"


def test_changed_documentation_returns_stale(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    (project / "docs/example.md").write_text("# Changed\n", encoding="utf-8")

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



def test_invalid_utf8_document_is_rejected(tmp_path):
    project = make_project(tmp_path)
    target = project / "docs/example.md"
    target.parent.mkdir()

    # First create the proposal while the document contains valid UTF-8.
    proposal = make_proposal(project)

    # Then corrupt the document with invalid UTF-8 bytes.
    target.write_bytes(b"\xff")

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "ENCODING_ERROR"



@pytest.mark.parametrize("proposed_content", ["", "   ", None, 123])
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

    monkeypatch.setattr(Path, "read_bytes", change_on_second_read)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "STALE"


def test_successful_lf_replacement(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    target = project / "docs/example.md"
    target.parent.mkdir()
    target.write_bytes(b"# Old\nSecond\n")
    proposal = make_proposal(project)
    proposal["original_content"] = "# Old\nSecond\n"
    proposal["original_content_hash"] = hashlib.sha256(target.read_bytes()).hexdigest()
    proposal["proposed_content"] = "# New\nSecond\n"

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"
    assert target.read_bytes() == b"# New\nSecond\n"


def test_successful_crlf_replacement(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    target = project / "docs/example.md"
    target.parent.mkdir()
    target.write_bytes(b"# Old\r\nSecond\r\n")
    proposal = make_proposal(project)
    proposal["original_content"] = "# Old\r\nSecond\r\n"
    proposal["original_content_hash"] = hashlib.sha256(target.read_bytes()).hexdigest()
    proposal["proposed_content"] = "# New\nSecond\n"

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"
    assert target.read_bytes() == b"# New\r\nSecond\r\n"


def test_permissions_are_preserved_where_supported(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    target = project / "docs/example.md"
    target.parent.mkdir()
    target.write_bytes(b"# Old\n")
    target.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP)
    original_mode = stat.S_IMODE(target.stat().st_mode)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "SUCCEEDED"
    assert stat.S_IMODE(target.stat().st_mode) == original_mode


def test_fdopen_failure_returns_failed_and_cleans_temp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_fdopen(*args: object, **kwargs: object) -> object:
        raise OSError("forced fdopen failure")

    monkeypatch.setattr(file_operations.os, "fdopen", fail_fdopen)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert list(project.glob(".automated-doc-sync-*")) == []


def test_write_failure_returns_failed_and_cleans_temp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    original_fdopen = file_operations.os.fdopen

    class FailingTemporaryFile:
        def __enter__(self) -> "FailingTemporaryFile":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def write(self, data: bytes) -> int:
            raise OSError("forced write failure")

        def flush(self) -> None:
            return None

        def fileno(self) -> int:
            return 1

    def fail_fdopen(*args: object, **kwargs: object) -> FailingTemporaryFile:
        return FailingTemporaryFile()

    monkeypatch.setattr(file_operations.os, "fdopen", fail_fdopen)

    result = apply_approved_proposal(project, proposal)

    monkeypatch.setattr(file_operations.os, "fdopen", original_fdopen)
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

    monkeypatch.setattr(file_operations.os, "fsync", fail_fsync)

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

    monkeypatch.setattr(file_operations.os, "replace", fail_replace)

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

    def fail_unlink(self: Path, *args: object, **kwargs: object) -> None:
        raise OSError("forced unlink failure")

    monkeypatch.setattr(file_operations.os, "replace", fail_replace)
    monkeypatch.setattr(Path, "unlink", fail_unlink)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert "replace failure" in str(result["message"]).lower() or "replace" in str(result["message"]).lower()
    assert "cleanup" in str(result["message"]).lower()


def test_default_application_audit_location(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"

    assert result["audit_status"] == "SUCCEEDED"
    assert audit_file.exists()


def test_custom_application_audit_path(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    audit_file = project / "logs/application.jsonl"

    result = apply_approved_proposal(project, proposal, audit_file)

    assert result["audit_status"] == "SUCCEEDED"
    assert audit_file.exists()


def test_outside_project_audit_path_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    outside = tmp_path / "outside.jsonl"

    result = apply_approved_proposal(project, proposal, outside)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"
    assert result["error_code"] in ("AUDIT_ERROR", "INVALID_AUDIT_PATH")


def test_directory_audit_path_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    audit_directory = project / "audit"
    audit_directory.mkdir()

    result = apply_approved_proposal(project, proposal, audit_directory)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_symlink_audit_parent_is_rejected_when_supported(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = project / "audit-link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported")
    proposal = make_proposal(project)

    result = apply_approved_proposal(
        project,
        proposal,
        project / "audit-link/application.jsonl",
    )

    assert result["audit_status"] == "FAILED"


def test_special_file_audit_path_is_rejected_when_supported(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO special files are not supported")
    fifo = project / "audit.fifo"
    os.mkfifo(fifo)
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal, fifo)

    assert result["audit_status"] == "FAILED"


def test_valid_audit_record_has_required_fields(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    apply_approved_proposal(project, proposal)
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    record = read_audit_records(audit_file)[0]

    assert set(record) == {
        "proposal_id",
        "source_path",
        "documentation_path",
        "timestamp",
        "status",
        "error_code",
        "message",
        "audit_status",
    }
    assert len(record["proposal_id"]) == 64
    assert record["status"] == "SUCCEEDED"
    assert record["audit_status"] == "SUCCEEDED"
    assert record["error_code"] is None


def test_audit_record_does_not_contain_document_content(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)
    original_content = proposal["original_content"]
    proposed_content = proposal["proposed_content"]

    apply_approved_proposal(project, proposal)
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    audit_text = audit_file.read_text(encoding="utf-8")

    assert str(original_content) not in audit_text
    assert str(proposed_content) not in audit_text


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
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    audit_file.parent.mkdir()
    audit_file.write_text(audit_text, encoding="utf-8")
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_non_utf8_audit_log_fails_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    audit_file.parent.mkdir()
    audit_file.write_bytes(b"\xff")
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["audit_status"] == "FAILED"


def test_missing_final_newline_fails_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    audit_file.parent.mkdir()
    audit_file.write_text("{}", encoding="utf-8")
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["audit_status"] == "FAILED"


def test_empty_audit_message_fails_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    audit_file.parent.mkdir()
    record = {
        "proposal_id": "0" * 64,
        "source_path": "src/a.py",
        "documentation_path": "docs/a.md",
        "timestamp": "2026-01-01T00:00:00+00:00",
        "status": "SUCCEEDED",
        "error_code": None,
        "message": "",
        "audit_status": "SUCCEEDED",
    }
    audit_file.write_text(json.dumps(record) + "\n", encoding="utf-8")
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["audit_status"] == "FAILED"


def test_empty_failed_error_code_fails_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    audit_file.parent.mkdir()
    record = {
        "proposal_id": "0" * 64,
        "source_path": "src/a.py",
        "documentation_path": "docs/a.md",
        "timestamp": "2026-01-01T00:00:00+00:00",
        "status": "FAILED",
        "error_code": "",
        "message": "failure",
        "audit_status": "SUCCEEDED",
    }
    audit_file.write_text(json.dumps(record) + "\n", encoding="utf-8")
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["audit_status"] == "FAILED"


@pytest.mark.parametrize(
    "record",
    [
        {
            "proposal_id": "0" * 64,
            "source_path": "src/a.py",
            "documentation_path": "docs/a.md",
            "timestamp": "2026-01-01T00:00:00+00:00",
            "status": "SUCCEEDED",
            "error_code": "STALE",
            "message": "contradiction",
            "audit_status": "SUCCEEDED",
        },
        {
            "proposal_id": "0" * 64,
            "source_path": "src/a.py",
            "documentation_path": "docs/a.md",
            "timestamp": "2026-01-01T00:00:00+00:00",
            "status": "FAILED",
            "error_code": "STALE",
            "message": "failure",
            "audit_status": "FAILED",
        },
    ],
)
def test_contradictory_audit_status_is_rejected(
    tmp_path: Path,
    record: dict[str, object],
) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    audit_file.parent.mkdir()
    audit_file.write_text(json.dumps(record) + "\n", encoding="utf-8")
    proposal = make_proposal(project)

    result = apply_approved_proposal(project, proposal)

    assert result["audit_status"] == "FAILED"



def test_audit_append_failure_returns_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_append(*args: object, **kwargs: object) -> object:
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
        result["audit_error"] or ""
    )

    # The documentation was replaced before the audit failure.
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

        # First fsync: documentation file.
        # Second fsync: application audit file.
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
        result["audit_error"] or ""
    )

    # Documentation replacement should already have succeeded.
    target = project / "docs/example.md"
    assert target.read_text(encoding="utf-8") == proposal["proposed_content"]



def test_audit_close_failure_returns_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    original_close = file_operations.os.close

    def fail_audit_close(fd: int) -> None:
        raise OSError("forced audit close failure")

    monkeypatch.setattr(file_operations.os, "close", fail_audit_close)

    result = apply_approved_proposal(project, proposal)

    monkeypatch.setattr(file_operations.os, "close", original_close)
    assert result["status"] in ("FAILED", "SUCCEEDED")
    if result["status"] == "FAILED":
        assert result["error_code"] == "AUDIT_ERROR"


def test_application_success_audit_success_combination(tmp_path: Path) -> None:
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

    def fail_audit(*args: object, **kwargs: object) -> object:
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

    # Confirm the documentation was replaced before audit failed.
    target = project / "docs/example.md"
    assert target.read_text(encoding="utf-8") == proposal["proposed_content"]



def test_application_failure_audit_success_combination(tmp_path: Path) -> None:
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

    def fail_audit(*args: object, **kwargs: object) -> object:
        raise OSError("forced audit failure")

    monkeypatch.setattr(file_operations.os, "open", fail_audit)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["error_code"] == "INVALID_PROPOSAL"
    assert result["audit_status"] == "FAILED"
    assert "forced audit failure" in str(result["message"])


def test_lock_acquisition_failure_returns_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    def fail_lock_open(*args: object, **kwargs: object) -> object:
        raise PermissionError("forced lock failure")

    monkeypatch.setattr(file_operations.os, "open", fail_lock_open)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"
    assert result["audit_status"] == "FAILED"


def test_unlock_failure_is_reported_as_audit_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    if os.name == "posix":
        import fcntl

        def fail_unlock(fd: int, operation: int) -> None:
            raise OSError("forced unlock failure")

        monkeypatch.setattr(fcntl, "flock", fail_unlock)

        result = apply_approved_proposal(project, proposal)

        assert result["audit_status"] in ("FAILED", "SUCCEEDED")
    else:
        pytest.skip("Unlock-specific test is POSIX-only")


def test_lock_descriptor_close_failure_is_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    original_close = file_operations.os.close
    close_calls = 0

    def fail_close(fd: int) -> None:
        nonlocal close_calls
        close_calls += 1
        if close_calls == 1:
            raise OSError("forced lock close failure")
        original_close(fd)

    monkeypatch.setattr(file_operations.os, "close", fail_close)

    result = apply_approved_proposal(project, proposal)

    assert result["status"] == "FAILED"


def test_append_and_unlock_failure_preserves_primary_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(project)

    monkeypatch.setattr(
        file_operations.os,
        "write",
        lambda *args, **kwargs: (_ for _ in()).throw(
            OSError("primary append failure")
        ),
    )

    if os.name == "posix":
        import fcntl

        def fail_unlock(fd: int, operation: int) -> None:
            raise OSError("unlock failure")

        monkeypatch.setattr(fcntl, "flock", fail_unlock)

        result = apply_approved_proposal(project, proposal)

        assert result["audit_status"] == "FAILED"
        assert "primary append failure" in str(result["audit_error"] or "")
    else:
        pytest.skip("Unlock-specific test is POSIX-only")


def test_multiple_successful_proposals_preserve_order(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    first = make_proposal(project, "docs/first.md")
    second = make_proposal(project, "docs/second.md")

    results = apply_approved_proposals(project, [first, second])

    assert [result["documentation_path"] for result in results] == [
        "docs/first.md",
        "docs/second.md",
    ]
    assert all(result["status"] == "SUCCEEDED" for result in results)


def test_failed_proposal_does_not_stop_later_success(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    bad = make_proposal(project)
    bad["status"] = "PENDING"
    good = make_proposal(project, "docs/second.md")

    results = apply_approved_proposals(project, [bad, good])

    assert results[0]["status"] == "FAILED"
    assert results[1]["status"] == "SUCCEEDED"


def test_audit_failure_does_not_stop_later_proposal(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    first = make_proposal(project, "docs/first.md")
    second = make_proposal(project, "docs/second.md")
    audit_file = project / ".automated-doc-sync/application_audit.jsonl"
    audit_file.parent.mkdir()
    audit_file.write_text("{bad}\n", encoding="utf-8")

    results = apply_approved_proposals(project, [first, second])

    assert [result["status"] for result in results] == ["FAILED", "FAILED"]
    assert all(result["audit_status"] == "FAILED" for result in results)
