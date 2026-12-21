
"""Validate generated Markdown documentation proposals."""

from __future__ import annotations

import hashlib


class ContentValidationError(RuntimeError):
    """Raised when proposal input is not a usable dictionary."""


_REQUIRED_FIELDS = frozenset({
    "source_path",
    "documentation_path",
    "original_content",
    "proposed_content",
    "original_content_hash",
    "status",
})


def _validation_result(
    errors: list[str],
    warnings: list[str] | None = None,
) -> dict[str, object]:
    """Create the public validation result dictionary."""
    warning_list = warnings if warnings is not None else []
    valid = not errors

    return {
        "valid": valid,
        "errors": errors,
        "warnings": warning_list,
        "status": "VALID" if valid else "INVALID",
    }


def _utf8_bytes(value: object) -> bytes | None:
    """Encode a string as UTF-8, returning None for invalid values."""
    if not isinstance(value, str):
        return None

    if "\x00" in value:
        return None

    try:
        return value.encode("utf-8")
    except UnicodeEncodeError:
        return None


def _fence_at_start(line: str) -> tuple[str, int, str] | None:
    """Return fence character, length, and optional info string."""
    # CommonMark fences may have up to three leading spaces.
    indentation = len(line) - len(line.lstrip(" "))

    if indentation > 3:
        return None

    stripped = line[indentation:]

    for character in ("`", "~"):
        if not stripped.startswith(character * 3):
            continue

        length = 0
        for current in stripped:
            if current != character:
                break
            length += 1

        if length < 3:
            continue

        info = stripped[length:].strip()

        # A backtick fence's info string cannot contain backticks.
        if character == "`" and "`" in info:
            continue

        return character, length, info

    return None


def _closing_fence(
    line: str,
    character: str,
    opening_length: int,
) -> bool:
    """Return True when a line correctly closes the current fence."""
    indentation = len(line) - len(line.lstrip(" "))

    if indentation > 3:
        return False

    stripped = line[indentation:]

    if not stripped or stripped[0] != character:
        return False

    length = 0
    for current in stripped:
        if current != character:
            break
        length += 1

    return length >= opening_length and stripped[length:].strip() == ""


def _validate_fences(content: str) -> tuple[list[str], set[int]]:
    """Validate fenced code blocks and identify headings outside fences."""
    errors: list[str] = []
    open_character: str | None = None
    open_length = 0
    open_line_number = 0
    heading_line_numbers: set[int] = set()

    for line_number, line in enumerate(content.splitlines(), start=1):
        if open_character is not None:
            if _closing_fence(line, open_character, open_length):
                open_character = None
                open_length = 0
                open_line_number = 0
            continue

        opening = _fence_at_start(line)

        if opening is not None:
            open_character, open_length, _info = opening
            open_line_number = line_number
            continue

        heading_line_numbers.add(line_number)

    if open_character is not None:
        errors.append(
            f"Unclosed fenced code block starting on line {open_line_number}"
        )

    return errors, heading_line_numbers


def _is_automated_heading(line: str) -> bool:
    """Return True when a line is exactly the automated heading."""
    return line.strip() == "## Automated Source Changes"


def validate_content(proposal: object) -> dict[str, object]:
    """Validate a generated proposal without changing or writing files.

    Successful validation returns status "VALID".
    Blocking validation problems return status "INVALID".
    """
    if type(proposal) is not dict:
        raise ContentValidationError("proposal must be a dictionary")

    missing_fields = sorted(_REQUIRED_FIELDS.difference(proposal.keys()))

    if missing_fields:
        raise ContentValidationError(
            "proposal is missing required fields: "
            + ", ".join(missing_fields)
        )

    errors: list[str] = []
    warnings: list[str] = []

    source_path = proposal["source_path"]
    documentation_path = proposal["documentation_path"]
    original_content = proposal["original_content"]
    proposed_content = proposal["proposed_content"]
    original_hash = proposal["original_content_hash"]
    status = proposal["status"]

    # Validate paths.
    if not isinstance(source_path, str) or not source_path.strip():
        errors.append("source_path must be a non-empty string")
    elif "\x00" in source_path:
        errors.append("source_path cannot contain null characters")

    if (
        not isinstance(documentation_path, str)
        or not documentation_path.strip()
    ):
        errors.append("documentation_path must be a non-empty string")
    elif "\x00" in documentation_path:
        errors.append(
            "documentation_path cannot contain null characters"
        )

    # Only pending proposals can be validated.
    if status != "PENDING":
        errors.append("proposal status must be PENDING before validation")

    # Validate original content.
    original_bytes = _utf8_bytes(original_content)

    if not isinstance(original_content, str):
        errors.append("original_content must be a string")
    elif "\x00" in original_content:
        errors.append("original_content cannot contain null characters")
    elif original_bytes is None:
        errors.append("original_content cannot be encoded as UTF-8")

    # Validate proposed content.
    proposed_bytes = _utf8_bytes(proposed_content)

    if not isinstance(proposed_content, str):
        errors.append("proposed_content must be a string")
    else:
        if "\x00" in proposed_content:
            errors.append("proposed_content cannot contain null characters")
        elif proposed_bytes is None:
            errors.append("proposed_content cannot be encoded as UTF-8")

        if not proposed_content.strip():
            errors.append(
                "proposed_content cannot be empty or whitespace-only"
            )

    # Validate the original content hash.
    if not isinstance(original_hash, str) or not original_hash:
        errors.append("original_content_hash must be a non-empty string")
    elif original_bytes is not None:
        calculated_hash = hashlib.sha256(original_bytes).hexdigest()

        if original_hash.lower() != calculated_hash:
            errors.append(
                "original_content_hash does not match original_content"
            )

    # Validate Markdown fences and the required heading.
    if isinstance(proposed_content, str) and proposed_bytes is not None:
        fence_errors, heading_line_numbers = _validate_fences(
            proposed_content
        )
        errors.extend(fence_errors)

        automated_heading_count = sum(
            1
            for line_number, line in enumerate(
                proposed_content.splitlines(),
                start=1,
            )
            if (
                line_number in heading_line_numbers
                and _is_automated_heading(line)
            )
        )

        if automated_heading_count == 0:
            errors.append(
                "proposed_content must contain exactly one "
                "## Automated Source Changes heading"
            )
        elif automated_heading_count > 1:
            errors.append(
                "proposed_content contains duplicate "
                "## Automated Source Changes headings"
            )

    # An unchanged proposal is valid but should be brought to the user's
    # attention.
    if (
        isinstance(original_content, str)
        and isinstance(proposed_content, str)
        and proposed_content == original_content
    ):
        warnings.append(
            "proposed_content is unchanged from original_content"
        )

    return _validation_result(errors, warnings)
