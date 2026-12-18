"""Beginner-friendly tests for proposal content validation."""

from __future__ import annotations

import hashlib
from collections import UserDict

import pytest

from src.content_validator import (
    ContentValidationError,
    validate_content,
)


def make_proposal(
    original_content: str = "# Example\n",
    proposed_content: str = (
        "# Example\n\n"
        "## Automated Source Changes\n\n"
        "- Source file: `src/example.py`\n"
    ),
    status: str = "PENDING",
) -> dict[str, object]:
    """Create a valid proposal dictionary for in-memory tests."""
    return {
        "source_path": "src/example.py",
        "documentation_path": "docs/example.md",
        "original_content": original_content,
        "proposed_content": proposed_content,
        "original_content_hash": hashlib.sha256(
            original_content.encode("utf-8")
        ).hexdigest(),
        "status": status,
    }


def test_valid_proposal_returns_valid() -> None:
    result = validate_content(make_proposal())

    assert result == {
        "valid": True,
        "errors": [],
        "warnings": [],
        "status": "VALID",
    }


@pytest.mark.parametrize("proposed_content", ["", "   ", "\n\t"])
def test_empty_or_whitespace_only_proposed_content_is_rejected(
    proposed_content: str,
) -> None:
    proposal = make_proposal(proposed_content=proposed_content)

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("empty or whitespace-only" in error for error in result["errors"])


def test_missing_required_fields_raise_content_validation_error() -> None:
    proposal = make_proposal()
    del proposal["status"]

    with pytest.raises(ContentValidationError, match="missing required fields"):
        validate_content(proposal)


@pytest.mark.parametrize(
    "invalid_input",
    [None, [], "proposal", UserDict({"status": "PENDING"})],
)
def test_non_dictionary_inputs_are_rejected(invalid_input: object) -> None:
    with pytest.raises(ContentValidationError, match="proposal must be a dictionary"):
        validate_content(invalid_input)


def test_dictionary_subclass_is_rejected() -> None:
    class ProposalDict(dict):
        pass

    with pytest.raises(ContentValidationError, match="proposal must be a dictionary"):
        validate_content(ProposalDict(make_proposal()))


@pytest.mark.parametrize(
    "status",
    ["APPROVED", "REJECTED", "VALIDATED", "FAILED", "pending", ""],
)
def test_status_other_than_pending_is_rejected(status: str) -> None:
    result = validate_content(make_proposal(status=status))

    assert result["valid"] is False
    assert any("status must be PENDING" in error for error in result["errors"])


def test_missing_original_content_hash_is_rejected() -> None:
    proposal = make_proposal()
    proposal["original_content_hash"] = ""

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("original_content_hash" in error for error in result["errors"])


def test_incorrect_original_content_hash_is_rejected() -> None:
    proposal = make_proposal()
    proposal["original_content_hash"] = "0" * 64

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("does not match original_content" in error for error in result["errors"])


def test_exactly_one_automated_heading_is_accepted() -> None:
    assert validate_content(make_proposal())["valid"] is True


def test_missing_automated_heading_is_rejected() -> None:
    proposal = make_proposal(
        proposed_content="# Example\n\nNo generated heading.\n",
    )

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("exactly one" in error for error in result["errors"])


def test_duplicate_automated_headings_are_rejected() -> None:
    proposal = make_proposal(
        proposed_content=(
            "# Example\n\n"
            "## Automated Source Changes\n\n"
            "## Automated Source Changes\n"
        ),
    )

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("duplicate" in error for error in result["errors"])


def test_heading_inside_backtick_fence_is_ignored() -> None:
    tick = "`"
    proposal = make_proposal(
        proposed_content=(
            "# Example\n\n"
            "## Automated Source Changes\n\n"
            + tick * 3
            + "markdown\n"
            + "## Automated Source Changes\n"
            + tick * 3
            + "\n"
        ),
    )

    assert validate_content(proposal)["valid"] is True


def test_balanced_backtick_fences_are_accepted() -> None:
    tick = "`"
    proposal = make_proposal(
        proposed_content=(
            "## Automated Source Changes\n\n"
            + tick * 3
            + "python\n"
            + "print('hello')\n"
            + tick * 3
            + "\n"
        ),
    )

    assert validate_content(proposal)["valid"] is True


def test_balanced_tilde_fences_are_accepted() -> None:
    proposal = make_proposal(
        proposed_content=(
            "## Automated Source Changes\n\n"
            "~~~~yaml\n"
            "name: example\n"
            "~~~~\n"
        ),
    )

    assert validate_content(proposal)["valid"] is True


@pytest.mark.parametrize(
    "fence",
    [
        "```python\nprint('hello')\n",
        "~~~~python\nprint('hello')\n",
    ],
)
def test_unclosed_fences_are_rejected(fence: str) -> None:
    proposal = make_proposal(
        proposed_content="## Automated Source Changes\n\n" + fence,
    )

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("Unclosed fenced code block" in error for error in result["errors"])


def test_mismatched_fence_characters_are_rejected() -> None:
    proposal = make_proposal(
        proposed_content=(
            "## Automated Source Changes\n\n"
            "```python\n"
            "print('hello')\n"
            "~~~\n"
        ),
    )

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("Unclosed fenced code block" in error for error in result["errors"])


def test_closing_fence_shorter_than_opening_fence_is_rejected() -> None:
    proposal = make_proposal(
        proposed_content=(
            "## Automated Source Changes\n\n"
            "````python\n"
            "print('hello')\n"
            "```\n"
        ),
    )

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("Unclosed fenced code block" in error for error in result["errors"])


@pytest.mark.parametrize(
    "fence",
    [
        "````python\nprint('hello')\n``````\n",
        "~~~~python\nprint('hello')\n~~~~~~\n",
    ],
)
def test_longer_valid_closing_fences_are_accepted(fence: str) -> None:
    proposal = make_proposal(
        proposed_content="## Automated Source Changes\n\n" + fence,
    )

    assert validate_content(proposal)["valid"] is True


@pytest.mark.parametrize("line_ending", ["\n", "\r\n"])
def test_lf_and_crlf_line_endings_are_handled(line_ending: str) -> None:
    proposal = make_proposal(
        original_content="# Example" + line_ending,
        proposed_content=(
            "# Example"
            + line_ending
            + line_ending
            + "## Automated Source Changes"
            + line_ending
        ),
    )

    assert validate_content(proposal)["valid"] is True


def test_invalid_unicode_surrogate_content_is_rejected_safely() -> None:
    proposal = {
        "source_path": "src/example.py",
        "documentation_path": "docs/example.md",
        "original_content": "\ud800",
        "proposed_content": "## Automated Source Changes\n",
        "original_content_hash": "0" * 64,
        "status": "PENDING",
    }

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("cannot be encoded as UTF-8" in error for error in result["errors"])


def test_surrogate_in_proposed_content_is_rejected_safely() -> None:
    proposal = make_proposal(
        proposed_content="## Automated Source Changes\n\ud800",
    )

    result = validate_content(proposal)

    assert result["valid"] is False
    assert any("cannot be encoded as UTF-8" in error for error in result["errors"])


def test_proposal_dictionary_is_not_modified() -> None:
    proposal = make_proposal()
    original_copy = dict(proposal)

    validate_content(proposal)

    assert proposal == original_copy


def test_validation_performs_no_file_operations(monkeypatch: pytest.MonkeyPatch) -> None:
    proposal = make_proposal()

    def unexpected_file_operation(*args: object, **kwargs: object) -> None:
        raise AssertionError("validate_content performed a file operation")

    monkeypatch.setattr("pathlib.Path.read_text", unexpected_file_operation)
    monkeypatch.setattr("pathlib.Path.write_text", unexpected_file_operation)
    monkeypatch.setattr("pathlib.Path.open", unexpected_file_operation)

    assert validate_content(proposal)["valid"] is True


def test_warnings_and_errors_are_returned_separately() -> None:
    proposal = make_proposal(
        proposed_content="# Example\n",
    )
    result = validate_content(proposal)

    assert isinstance(result["errors"], list)
    assert isinstance(result["warnings"], list)
    assert result["valid"] is False
    assert result["warnings"] == [
        "proposed_content is unchanged from original_content"
    ]

    unchanged_proposal = make_proposal(
        original_content="# Example\n",
        proposed_content="# Example\n",
    )
    unchanged_result = validate_content(unchanged_proposal)

    assert unchanged_result["valid"] is False
    assert unchanged_result["warnings"] == [
        "proposed_content is unchanged from original_content"
    ]
