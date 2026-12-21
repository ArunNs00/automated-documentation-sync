
"""Beginner-friendly tests for deterministic suggestion generation."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest

from src.suggestion_generator import (
    SuggestionGenerationError,
    generate_suggestion,
    generate_suggestions,
)


def make_project(tmp_path: Path) -> Path:
    """Create an isolated project directory with an initialized Git repository."""
    project = tmp_path / "project"
    project.mkdir()

    subprocess.run(
        ["git", "init", "-q"],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "Initial commit", "-q"],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )

    return project


def write_text(project: Path, relative_path: str, content: str) -> Path:
    """Write a UTF-8 text file and create parent directories."""
    file_path = project / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8", newline="")
    return file_path


def mapped_result(
    source: str = "src/change_detector.py",
    documentation: str = "docs/change_detector.md",
) -> dict[str, object]:
    """Create a fully valid mapping result."""
    return {
        "source_path": source,
        "documentation_path": documentation,
        "status": "mapped",
        "mapped": True,
        "exists": True,
        "readable": True,
    }


def test_successful_proposal_generation(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/change_detector.py", "value = 1\n")
    write_text(
        project,
        "docs/change_detector.md",
        "# Change Detector\n\nExisting text.\n",
    )

    proposal = generate_suggestion(
        project,
        "src/change_detector.py",
        "docs/change_detector.md",
    )

    assert proposal["status"] == "PENDING"
    assert proposal["source_path"] == "src/change_detector.py"
    assert proposal["documentation_path"] == "docs/change_detector.md"
    assert proposal["original_content"] == (
        "# Change Detector\n\nExisting text.\n"
    )
    assert "## Automated Source Changes" in str(
        proposal["proposed_content"]
    )
    assert str(proposal["message"]).startswith("Generated proposal")


def test_deterministic_output(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/example.py", "x = 1\n")
    write_text(project, "docs/example.md", "# Example\n")

    first = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )
    second = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert first == second


def test_existing_automated_section_is_replaced(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/example.py", "x = 1\n")
    write_text(
        project,
        "docs/example.md",
        (
            "# Example\n\n"
            "## Automated Source Changes\n\n"
            "- Old generated text\n\n"
            "## Other Section\n\n"
            "Keep this text.\n"
        ),
    )

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )
    proposed = str(proposal["proposed_content"])

    assert "Old generated text" not in proposed
    assert "## Automated Source Changes" in proposed
    assert "## Other Section" in proposed
    assert "Keep this text." in proposed


def test_documentation_sha256_uses_exact_raw_bytes(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/example.py", "x = 1\n")

    documentation = project / "docs" / "example.md"
    documentation.parent.mkdir()
    raw_content = b"# Example\r\n\r\nText.\r\n"
    documentation.write_bytes(raw_content)

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert proposal["original_content_hash"] == hashlib.sha256(
        raw_content
    ).hexdigest()


def test_missing_source_file_produces_failed_proposal(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    write_text(project, "docs/example.md", "# Example\n")

    proposal = generate_suggestion(
        project,
        "src/missing.py",
        "docs/example.md",
    )

    assert proposal["status"] == "FAILED"
    assert "missing" in str(proposal["message"]).lower()
    assert proposal["proposed_content"] == ""


def test_missing_documentation_file_produces_failed_proposal(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    write_text(project, "src/example.py", "x = 1\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/missing.md",
    )

    assert proposal["status"] == "FAILED"
    assert "missing" in str(proposal["message"]).lower()
    assert proposal["original_content_hash"] == ""


def test_invalid_utf8_source_produces_failed_proposal(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    source = project / "src" / "example.py"
    source.parent.mkdir()
    source.write_bytes(b"\xff")

    write_text(project, "docs/example.md", "# Example\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert proposal["status"] == "FAILED"
    assert "UTF-8" in str(proposal["message"])


def test_invalid_utf8_documentation_produces_failed_proposal(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/example.py", "x = 1\n")

    documentation = project / "docs" / "example.md"
    documentation.parent.mkdir()
    documentation.write_bytes(b"\xff")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert proposal["status"] == "FAILED"
    assert "UTF-8" in str(proposal["message"])


@pytest.mark.parametrize(
    "relative_path",
    ["src/example.py", "docs/example.md"],
)
def test_binary_files_produce_failed_proposals(
    tmp_path: Path,
    relative_path: str,
) -> None:
    project = make_project(tmp_path)

    file_path = project / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(b"binary\x00data")

    if relative_path.startswith("src/"):
        write_text(project, "docs/example.md", "# Example\n")
    else:
        write_text(project, "src/example.py", "x = 1\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert proposal["status"] == "FAILED"
    assert "binary" in str(proposal["message"]).lower()


@pytest.mark.parametrize(
    "mapping_result",
    [
        {
            "status": "unmapped",
            "mapped": False,
            "exists": False,
            "readable": False,
        },
        {
            "status": "missing",
            "mapped": False,
            "exists": False,
            "readable": False,
        },
        {
            "status": "unreadable",
            "mapped": False,
            "exists": True,
            "readable": False,
        },
        {
            "status": "mapped",
            "mapped": False,
            "exists": True,
            "readable": True,
        },
        {
            "status": "mapped",
            "mapped": True,
            "exists": False,
            "readable": True,
        },
        {
            "status": "mapped",
            "mapped": True,
            "exists": True,
            "readable": False,
        },
    ],
)
def test_unmapped_or_inconsistent_mapping_results_are_skipped(
    tmp_path: Path,
    mapping_result: dict[str, object],
) -> None:
    project = make_project(tmp_path)

    mapping_result["source_path"] = "src/example.py"
    mapping_result["documentation_path"] = "docs/example.md"

    proposals = generate_suggestions(project, [mapping_result])

    assert proposals == []


def test_valid_mapped_result_is_processed(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/example.py", "x = 1\n")
    write_text(project, "docs/example.md", "# Example\n")

    proposals = generate_suggestions(
        project,
        [mapped_result("src/example.py", "docs/example.md")],
    )

    assert len(proposals) == 1
    assert proposals[0]["status"] == "PENDING"


@pytest.mark.parametrize(
    "source_path,documentation_path",
    [
        ("../src/example.py", "docs/example.md"),
        ("C:src/example.py", "docs/example.md"),
        ("src/example.py", "/docs/example.md"),
    ],
)
def test_unsafe_paths_raise_suggestion_generation_error(
    tmp_path: Path,
    source_path: str,
    documentation_path: str,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(SuggestionGenerationError):
        generate_suggestion(
            project,
            source_path,
            documentation_path,
        )


def test_source_and_documentation_files_are_not_modified(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    source = write_text(project, "src/example.py", "x = 1\n")
    documentation = write_text(project, "docs/example.md", "# Example\n")

    source_before = source.read_bytes()
    documentation_before = documentation.read_bytes()

    generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert source.read_bytes() == source_before
    assert documentation.read_bytes() == documentation_before


def test_appended_markdown_section_has_blank_line(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/example.py", "x = 1\n")
    write_text(project, "docs/example.md", "# Example\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert str(proposal["proposed_content"]).startswith(
        "# Example\n\n## Automated Source Changes"
    )


def test_crlf_line_endings_are_preserved_for_appended_section(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/example.py", "x = 1\n")

    documentation = project / "docs" / "example.md"
    documentation.parent.mkdir()
    documentation.write_bytes(b"# Example\r\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    proposed = str(proposal["proposed_content"])

    assert "\r\n" in proposed
    assert proposed.startswith(
        "# Example\r\n\r\n## Automated Source Changes"
    )
    assert "\n## " not in proposed.replace("\r\n", "")


def test_untracked_source_file_is_included_in_proposal(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    write_text(project, "src/example.py", "value = 100\n")
    write_text(project, "docs/example.md", "# Example\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    proposed = str(proposal["proposed_content"])

    assert proposal["status"] == "PENDING"
    assert "+value = 100" in proposed
    assert "New file" in proposed


def test_tracked_source_changes_are_included_in_proposal(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    source = write_text(project, "src/example.py", "value = 1\n")
    write_text(project, "docs/example.md", "# Example\n")

    subprocess.run(
        ["git", "add", "src/example.py", "docs/example.md"],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "commit", "-m", "Add example files", "-q"],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )

    source.write_text("value = 2\n", encoding="utf-8")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    proposed = str(proposal["proposed_content"])

    assert proposal["status"] == "PENDING"
    assert "-value = 1" in proposed
    assert "+value = 2" in proposed


def test_repository_without_initial_commit_supports_new_source(
    tmp_path: Path,
) -> None:
    project = tmp_path / "project"
    project.mkdir()

    subprocess.run(
        ["git", "init", "-q"],
        cwd=project,
        check=True,
        capture_output=True,
        text=True,
    )

    write_text(project, "src/example.py", "value = 5\n")
    write_text(project, "docs/example.md", "# Example\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    proposed = str(proposal["proposed_content"])

    assert proposal["status"] == "PENDING"
    assert "+value = 5" in proposed


def test_project_without_git_repository_returns_failed_proposal(
    tmp_path: Path,
) -> None:
    project = tmp_path / "project"
    project.mkdir()

    write_text(project, "src/example.py", "value = 1\n")
    write_text(project, "docs/example.md", "# Example\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert proposal["status"] == "FAILED"
    assert "Git repository" in str(proposal["message"])
    assert proposal["proposed_content"] == ""


@pytest.mark.parametrize(
    "source_path,documentation_path",
    [
        ("src/\x00example.py", "docs/example.md"),
        ("src/example.py", "docs/\x00example.md"),
    ],
)
def test_null_characters_in_paths_are_rejected(
    tmp_path: Path,
    source_path: str,
    documentation_path: str,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(
        SuggestionGenerationError,
        match="null character",
    ):
        generate_suggestion(
            project,
            source_path,
            documentation_path,
        )


def test_markdown_code_fence_is_safe_when_source_contains_backticks(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    write_text(
        project,
        "src/example.py",
        'example = """\n```\nsource text\n```\n"""\n',
    )
    write_text(project, "docs/example.md", "# Example\n")

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    proposed = str(proposal["proposed_content"])

    assert proposal["status"] == "PENDING"
    assert "````diff" in proposed


def test_git_diff_error_does_not_create_pending_proposal(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src import suggestion_generator

    project = make_project(tmp_path)

    write_text(project, "src/example.py", "value = 1\n")
    write_text(project, "docs/example.md", "# Example\n")

    def failing_git_command(
        project_path: Path,
        arguments: list[str],
    ) -> subprocess.CompletedProcess[str]:
        if arguments == ["rev-parse", "--is-inside-work-tree"]:
            return subprocess.CompletedProcess(
                args=arguments,
                returncode=0,
                stdout="true\n",
                stderr="",
            )

        if arguments == ["rev-parse", "--verify", "HEAD"]:
            return subprocess.CompletedProcess(
                args=arguments,
                returncode=0,
                stdout="abc123\n",
                stderr="",
            )

        if arguments and arguments[0] == "diff":
            return subprocess.CompletedProcess(
                args=arguments,
                returncode=1,
                stdout="",
                stderr="Git diff failed",
            )

        return subprocess.CompletedProcess(
            args=arguments,
            returncode=0,
            stdout="",
            stderr="",
        )

    monkeypatch.setattr(
        suggestion_generator,
        "_run_git",
        failing_git_command,
    )

    proposal = generate_suggestion(
        project,
        "src/example.py",
        "docs/example.md",
    )

    assert proposal["status"] == "FAILED"
    assert "Git diff" in str(proposal["message"])
    assert proposal["proposed_content"] == ""
