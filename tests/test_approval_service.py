"""Beginner-friendly tests for proposal approval and audit behavior."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Iterator

import pytest

import src.approval_service as approval_service
from src.approval_service import (
    ApprovalError,
    AuditError,
    approve_proposal,
    reject_proposal,
    validate_proposal,
)


def make_project(tmp_path: Path) -> Path:
    """Create an isolated project directory."""
    project = tmp_path / "project"
    project.mkdir()
    return project


def make_proposal(status: str = "PENDING") -> dict[str, object]:
    """Create a valid proposal without filesystem dependencies."""
    original_content = "# Example\n"
    return {
        "source_path": "src/example.py",
        "documentation_path": "docs/example.md",
        "original_content": original_content,
        "proposed_content": (
            "# Example\n\n"
            "## Automated Source Changes\n\n"
            "- Source file: `src/example.py`\n"
        ),
        "original_content_hash": hashlib.sha256(
            original_content.encode("utf-8")
        ).hexdigest(),
        "status": status,
    }


def read_audit_lines(audit_file: Path) -> list[dict[str, object]]:
    """Read and parse all JSON Lines audit records."""
    if not audit_file.exists():
        return []
    return [
        json.loads(line)
        for line in audit_file.read_text(encoding="utf-8").splitlines()
        if line
    ]


def test_valid_pending_proposal_becomes_validated() -> None:
    original = make_proposal()

    validated = validate_proposal(original)

    assert validated["status"] == "VALIDATED"
    assert validated is not original
    assert original["status"] == "PENDING"


def test_invalid_content_is_rejected_by_validation() -> None:
    proposal = make_proposal()
    proposal["proposed_content"] = "No required heading\n"

    with pytest.raises(ApprovalError, match="exactly one"):
        validate_proposal(proposal)


def test_missing_required_field_is_rejected_by_validation() -> None:
    proposal = make_proposal()
    del proposal["source_path"]

    with pytest.raises(ApprovalError, match="missing|required"):
        validate_proposal(proposal)


@pytest.mark.parametrize("invalid_input", [None, [], "proposal", (), 1])
def test_invalid_proposal_type_is_rejected(invalid_input: object) -> None:
    with pytest.raises(ApprovalError, match="exact built-in dictionary"):
        validate_proposal(invalid_input)


@pytest.mark.parametrize(
    "status",
    ["VALIDATED", "APPROVED", "REJECTED", "FAILED", "STALE", ""],
)
def test_validation_rejects_unsupported_lifecycle_states(status: str) -> None:
    with pytest.raises(ApprovalError, match="PENDING"):
        validate_proposal(make_proposal(status=status))


def test_validation_does_not_modify_original_proposal() -> None:
    proposal = make_proposal()
    original_copy = dict(proposal)

    validate_proposal(proposal)

    assert proposal == original_copy


def test_validated_proposal_can_be_approved(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    validated = validate_proposal(make_proposal())

    approved = approve_proposal(
        validated,
        "Reviewer",
        project,
        "Looks correct",
    )

    assert approved["status"] == "APPROVED"
    assert isinstance(approved["proposal_id"], str)
    assert len(approved["proposal_id"]) == 64


def test_approval_revalidates_content_before_appending(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    validated = validate_proposal(make_proposal())
    validated["proposed_content"] = "Modified without validation\n"

    with pytest.raises(ApprovalError, match="invalid"):
        approve_proposal(validated, "Reviewer", project)

    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    assert not audit_file.exists()


@pytest.mark.parametrize("reviewer", ["", "   ", None, 123])
def test_invalid_reviewer_is_rejected(
    tmp_path: Path,
    reviewer: object,
) -> None:
    project = make_project(tmp_path)
    validated = validate_proposal(make_proposal())

    with pytest.raises(ApprovalError, match="reviewer"):
        approve_proposal(validated, reviewer, project)


@pytest.mark.parametrize("project_directory", [None, 123, "missing-directory"])
def test_invalid_project_directory_is_rejected(
    project_directory: object,
) -> None:
    validated = validate_proposal(make_proposal())

    with pytest.raises(ApprovalError, match="project_directory"):
        approve_proposal(validated, "Reviewer", project_directory)


@pytest.mark.parametrize("status", ["PENDING", "REJECTED", "APPROVED", "FAILED"])
def test_invalid_status_cannot_be_approved(
    tmp_path: Path,
    status: str,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(ApprovalError, match="VALIDATED"):
        approve_proposal(
            make_proposal(status=status),
            "Reviewer",
            project,
        )


def test_approval_does_not_modify_original_proposal(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    original = make_proposal()
    validated = validate_proposal(original)
    validated_copy = dict(validated)

    approve_proposal(validated, "Reviewer", project)

    assert validated == validated_copy
    assert original["status"] == "PENDING"


def test_pending_proposal_can_be_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal()

    rejected = reject_proposal(
        proposal,
        "Reviewer",
        "Documentation needs work",
        project,
    )

    assert rejected["status"] == "REJECTED"
    assert isinstance(rejected["proposal_id"], str)
    assert len(rejected["proposal_id"]) == 64
    assert proposal["status"] == "PENDING"


def test_validated_proposal_can_be_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    validated = validate_proposal(make_proposal())

    rejected = reject_proposal(
        validated,
        "Reviewer",
        "No update needed",
        project,
    )

    assert rejected["status"] == "REJECTED"


@pytest.mark.parametrize("reason", ["", "   ", None, 123])
def test_rejection_requires_non_empty_reason(
    tmp_path: Path,
    reason: object,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(ApprovalError, match="reason"):
        reject_proposal(make_proposal(), "Reviewer", reason, project)


def test_invalid_validated_content_rejection_raises_approval_error(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal(status="VALIDATED")
    proposal["proposed_content"] = "Invalid content\n"

    with pytest.raises(ApprovalError, match="revalidation fails"):
        reject_proposal(proposal, "Reviewer", "Invalid", project)

    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    assert not audit_file.exists()


def test_default_audit_record_is_json_lines(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    rejected = reject_proposal(
        make_proposal(),
        "Reviewer",
        "Needs changes",
        project,
    )

    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    records = read_audit_lines(audit_file)

    assert len(records) == 1
    assert records[0]["proposal_id"] == rejected["proposal_id"]
    assert records[0]["decision"] == "REJECTED"
    assert "validation_result" in records[0]


def test_pending_rejection_validation_result_is_not_performed(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    reject_proposal(make_proposal(), "Reviewer", "No", project)

    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    record = read_audit_lines(audit_file)[0]

    assert record["validation_result"] == {
        "performed": False,
        "valid": None,
        "status": "NOT_PERFORMED",
        "errors": [],
        "warnings": [],
    }


def test_approved_record_contains_successful_validation(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    validated = validate_proposal(make_proposal())

    approve_proposal(validated, "Reviewer", project)

    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    record = read_audit_lines(audit_file)[0]

    assert record["decision"] == "APPROVED"
    assert record["validation_result"]["performed"] is True
    assert record["validation_result"]["valid"] is True
    assert record["validation_result"]["status"] == "VALID"


def test_audit_record_does_not_contain_document_content(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal()
    approved = approve_proposal(
        validate_proposal(proposal),
        "Reviewer",
        project,
    )

    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    audit_text = audit_file.read_text(encoding="utf-8")

    assert approved["status"] == "APPROVED"
    assert proposal["original_content"] not in audit_text
    assert proposal["proposed_content"] not in audit_text


@pytest.mark.parametrize(
    "audit_text",
    [
        "{bad json}\n",
        "\n",
        "{}\n",
        '{"proposal_id":"bad"}\n',
    ],
)
def test_malformed_audit_records_fail_closed(
    tmp_path: Path,
    audit_text: str,
) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    audit_file.parent.mkdir()
    audit_file.write_text(audit_text, encoding="utf-8")
    proposal = make_proposal()

    with pytest.raises(AuditError):
        reject_proposal(proposal, "Reviewer", "No", project)


@pytest.mark.parametrize(
    "decision",
    ["APPROVE", "DECLINED", "UNKNOWN", ""],
)
def test_unknown_audit_decision_fails_closed(
    tmp_path: Path,
    decision: str,
) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    audit_file.parent.mkdir()
    record = {
        "proposal_id": "0" * 64,
        "source_path": "src/a.py",
        "documentation_path": "docs/a.md",
        "timestamp": "2026-01-01T00:00:00+00:00",
        "reviewer": "R",
        "decision": decision,
        "reason": "test",
        "validation_result": {
            "performed": False,
            "valid": None,
            "status": "NOT_PERFORMED",
            "errors": [],
            "warnings": [],
        },
    }
    audit_file.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(AuditError):
        reject_proposal(make_proposal(), "Reviewer", "No", project)


def test_invalid_field_types_fail_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    audit_file.parent.mkdir()
    record = {
        "proposal_id": 123,
        "source_path": "src/a.py",
        "documentation_path": "docs/a.md",
        "timestamp": "2026-01-01T00:00:00+00:00",
        "reviewer": "R",
        "decision": "APPROVED",
        "reason": "test",
        "validation_result": {
            "performed": True,
            "valid": True,
            "status": "VALID",
            "errors": [],
            "warnings": [],
        },
    }
    audit_file.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(AuditError):
        reject_proposal(make_proposal(), "Reviewer", "No", project)


def test_invalid_validation_result_fields_fail_closed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    audit_file = project / ".automated-doc-sync" / "audit.jsonl"
    audit_file.parent.mkdir()
    record = {
        "proposal_id": "0" * 64,
        "source_path": "src/a.py",
        "documentation_path": "docs/a.md",
        "timestamp": "2026-01-01T00:00:00+00:00",
        "reviewer": "R",
        "decision": "APPROVED",
        "reason": "test",
        "validation_result": {
            "performed": True,
            "valid": True,
            "status": "VALID",
            "errors": [],
            "warnings": [],
            "unexpected": True,
        },
    }
    audit_file.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(AuditError):
        reject_proposal(make_proposal(), "Reviewer", "No", project)


def test_invalid_proposal_id_is_replaced_by_generated_id(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal()
    proposal["proposal_id"] = "not-a-sha256-id"

    rejected = reject_proposal(proposal, "R", "No", project)

    assert len(rejected["proposal_id"]) == 64
    assert int(rejected["proposal_id"], 16) >= 0


def test_second_approval_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    validated = validate_proposal(make_proposal())
    approve_proposal(validated, "R", project)

    with pytest.raises(ApprovalError, match="already has"):
        approve_proposal(validated, "R", project)


def test_second_rejection_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal()
    reject_proposal(proposal, "R", "No", project)

    with pytest.raises(ApprovalError, match="already has"):
        reject_proposal(proposal, "R", "No again", project)


def test_approval_after_rejection_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal()
    reject_proposal(proposal, "R", "No", project)
    validated = validate_proposal(make_proposal())

    with pytest.raises(ApprovalError, match="already has"):
        approve_proposal(validated, "R", project)


def test_rejection_after_approval_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    validated = validate_proposal(make_proposal())
    approve_proposal(validated, "R", project)

    with pytest.raises(ApprovalError, match="already has"):
        reject_proposal(make_proposal(), "R", "No", project)


def test_duplicate_protection_works_after_reopening(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal()
    validated = validate_proposal(proposal)
    approve_proposal(validated, "R", project)

    with pytest.raises(ApprovalError, match="already has"):
        approve_proposal(validated, "R", project)


def test_custom_audit_path_inside_project(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    custom_audit = project / "logs" / "approvals.jsonl"

    reject_proposal(
        make_proposal(),
        "R",
        "No",
        project,
        custom_audit,
    )

    assert custom_audit.exists()


def test_outside_project_audit_path_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside.jsonl"

    with pytest.raises(AuditError, match="project_directory"):
        reject_proposal(
            make_proposal(),
            "R",
            "No",
            project,
            outside,
        )


def test_directory_audit_path_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    audit_directory = project / "audit"
    audit_directory.mkdir()

    with pytest.raises(AuditError, match="directory"):
        reject_proposal(
            make_proposal(),
            "R",
            "No",
            project,
            audit_directory,
        )


def test_symlink_audit_file_is_rejected_when_supported(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside.jsonl"
    outside.write_text("", encoding="utf-8")
    link = project / "audit-link.jsonl"

    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported in this environment")

    with pytest.raises(AuditError):
        reject_proposal(
            make_proposal(),
            "R",
            "No",
            project,
            link,
        )


def test_symlink_audit_parent_is_rejected_when_supported(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = project / "logs"

    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported in this environment")

    with pytest.raises(AuditError):
        reject_proposal(
            make_proposal(),
            "R",
            "No",
            project,
            project / "logs" / "audit.jsonl",
        )


def test_special_file_audit_path_is_rejected_when_supported(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    if not hasattr(os, "mkfifo"):
        pytest.skip("Special files are not supported on this platform")

    fifo = project / "audit.fifo"
    os.mkfifo(fifo)

    with pytest.raises(AuditError):
        reject_proposal(
            make_proposal(),
            "R",
            "No",
            project,
            fifo,
        )


def test_audit_lock_failure_raises_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)

    def fail_lock_open(*args: object, **kwargs: object) -> object:
        raise PermissionError("forced lock failure")

    monkeypatch.setattr(approval_service.os, "open", fail_lock_open)

    with pytest.raises(AuditError, match="lock"):
        reject_proposal(make_proposal(), "R", "No", project)


def test_audit_write_failure_raises_audit_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    original_open = approval_service.os.open

    def fail_audit_append(path: object, flags: int, *args: object, **kwargs: object) -> int:
        if flags & getattr(approval_service.os, "O_APPEND", 0):
            raise PermissionError("forced audit write failure")
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(approval_service.os, "open", fail_audit_append)

    with pytest.raises(AuditError):
        reject_proposal(make_proposal(), "R", "No", project)


def test_failed_audit_write_returns_no_decision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal()
    original_copy = dict(proposal)

    def fail_open(*args: object, **kwargs: object) -> object:
        raise PermissionError("forced write failure")

    monkeypatch.setattr(approval_service.os, "open", fail_open)

    with pytest.raises(AuditError):
        reject_proposal(proposal, "R", "No", project)

    assert proposal == original_copy


@pytest.mark.skipif(
    os.name not in ("nt", "posix"),
    reason="Requires a supported OS process and lock implementation",
)
def test_separate_process_duplicate_approval(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    worker = tmp_path / "approval_worker.py"
    worker.write_text(
        (
            "import hashlib\n"
            "import sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "from src.approval_service import approve_proposal, validate_proposal\n"
            "original = '# Example\\n'\n"
            "proposal = {\n"
            " 'source_path': 'src/example.py',\n"
            " 'documentation_path': 'docs/example.md',\n"
            " 'original_content': original,\n"
            " 'proposed_content': '# Example\\n\\n## Automated Source Changes\\n',\n"
            " 'original_content_hash': hashlib.sha256(original.encode()).hexdigest(),\n"
            " 'status': 'PENDING',\n"
            "}\n"
            "try:\n"
            "    approved = approve_proposal(validate_proposal(proposal), 'R', sys.argv[2])\n"
            "    print('success:' + approved['status'])\n"
            "except Exception as error:\n"
            "    print(type(error).__name__)\n"
        ),
        encoding="utf-8",
    )

    workspace = str(Path(__file__).resolve().parents[1])
    project_arg = str(project)
    processes = [
        subprocess.Popen(
            [sys.executable, str(worker), workspace, project_arg],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(2)
    ]

    outputs = [process.communicate(timeout=30)[0].strip() for process in processes]
    successes = [output for output in outputs if output.startswith("success:")]
    failures = [output for output in outputs if output]

    assert len(successes) == 1
    assert len(failures) == 2


def test_valid_but_forged_proposal_id_is_replaced(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    proposal = make_proposal()
    proposal["proposal_id"] = "a" * 64

    rejected = reject_proposal(
        proposal,
        "Reviewer",
        "Needs changes",
        project,
    )

    assert rejected["proposal_id"] != "a" * 64
    assert len(rejected["proposal_id"]) == 64


def test_different_supplied_ids_cannot_bypass_duplicate_protection(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    first_proposal = make_proposal()
    first_proposal["proposal_id"] = "a" * 64

    reject_proposal(
        first_proposal,
        "Reviewer",
        "Needs changes",
        project,
    )

    second_proposal = make_proposal()
    second_proposal["proposal_id"] = "b" * 64

    with pytest.raises(ApprovalError, match="already has"):
        reject_proposal(
            second_proposal,
            "Reviewer",
            "Another decision",
            project,
        )
