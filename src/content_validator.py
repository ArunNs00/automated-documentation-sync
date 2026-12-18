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
    valid = len(errors) == 0
    return {
        "valid": valid,
        "errors": errors,
        "warnings": warning_list,
        "status": "VALID" if valid else "INVALID",
    }


def _utf8_bytes(value: object) -> bytes | None:
    """Encode a string as UTF-8, returning None for invalid string values."""
    if not isinstance(value, str):
        return None
    try:
        return value.encode("utf-8")
    except UnicodeEncodeError:
        return None


def _fence_at_start(line: str) -> tuple[str, int, str] | None:
    """Return fence character, length, and optional info for an opening fence."""
    stripped = line.lstrip()
    for character in ("`", "~"):
        if stripped.startswith(character * 3):
            length = 0
            for expected_character in stripped:
                if expected_character != character:
                    break
                length += 1
            if length >= 3:
                return character, length, stripped[length:].strip()
    return None


def _closing_fence(line: str, character: str, opening_length: int) -> bool:
    """Return True when a line closes the current fence correctly."""
    stripped = line.strip()
    if not stripped or stripped[0] != character:
        return False

    length = 0
    for expected_character in stripped:
        if expected_character != character:
            break
        length += 1
    return length >= opening_length and stripped[length:].strip() == ""


def _validate_fences(content: str) -> tuple[list[str], set[int]]:
    """Validate fenced code blocks and return headings that are outside fences."""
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
    """Validate a generated proposal without changing or writing any files.

    The proposal remains unchanged. Successful validation returns status
    "VALID"; blocking validation problems return "INVALID".
    """
    if type(proposal) is not dict:
        raise ContentValidationError(
            "proposal must be a dictionary"
        )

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

    if not isinstance(source_path, str) or not source_path.strip():
        errors.append("source_path must be a non-empty string")
    if not isinstance(documentation_path, str) or not documentation_path.strip():
        errors.append("documentation_path must be a non-empty string")
    if status != "PENDING":
        errors.append("proposal status must be PENDING before validation")

    original_bytes = _utf8_bytes(original_content)
    if not isinstance(original_content, str):
        errors.append("original_content must be a string")
    elif original_bytes is None:
        errors.append("original_content cannot be encoded as UTF-8")

    proposed_bytes = _utf8_bytes(proposed_content)
    if not isinstance(proposed_content, str):
        errors.append("proposed_content must be a string")
    else:
        if proposed_bytes is None:
            errors.append("proposed_content cannot be encoded as UTF-8")

        if not proposed_content.strip():
            errors.append("proposed_content cannot be empty or whitespace-only")

    if not isinstance(original_hash, str) or not original_hash:
        errors.append("original_content_hash must be a non-empty string")
    elif original_bytes is not None:
        calculated_hash = hashlib.sha256(original_bytes).hexdigest()
        if original_hash.lower() != calculated_hash:
            errors.append("original_content_hash does not match original_content")

    if isinstance(proposed_content, str):
        if proposed_bytes is not None:
            fence_errors, heading_line_numbers = _validate_fences(proposed_content)
            errors.extend(fence_errors)

            automated_heading_count = 0
            for line_number, line in enumerate(
                proposed_content.splitlines(),
                start=1,
            ):
                if (
                    line_number in heading_line_numbers
                    and _is_automated_heading(line)
                ):
                    automated_heading_count += 1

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

    if isinstance(original_content, str) and isinstance(proposed_content, str):
        if proposed_content == original_content:
            warnings.append(
                "proposed_content is unchanged from original_content"
            )

    return _validation_result(errors, warnings)
