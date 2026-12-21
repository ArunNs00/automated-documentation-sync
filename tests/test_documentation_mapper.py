
"""Beginner-friendly tests for documentation mapping."""

from __future__ import annotations

import os
from collections import UserDict
from pathlib import Path

import pytest

from src.documentation_mapper import (
    MappingConfigurationError,
    map_changed_files,
    validate_mapping_config,
)


def make_project(tmp_path: Path) -> Path:
    """Create an isolated project directory."""
    project = tmp_path / "project"
    project.mkdir()
    return project


def write_text(
    project: Path,
    relative_path: str,
    content: str = "# Test\n",
) -> Path:
    """Write a UTF-8 file and create parent directories."""
    file_path = project / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")
    return file_path


def can_create_symlinks(
    target: Path,
    link: Path,
) -> bool:
    """Return True when the operating system allows a test symlink."""
    try:
        target.mkdir(exist_ok=True)
        link.symlink_to(target, target_is_directory=True)
        link.unlink()
        return True
    except (OSError, NotImplementedError):
        return False


def test_valid_source_to_documentation_mapping(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    write_text(project, "docs/change_detector.md")

    result = validate_mapping_config(
        project,
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result == {
        "src/change_detector.py": "docs/change_detector.md",
    }


def test_multiple_valid_mappings(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    result = validate_mapping_config(
        project,
        {
            "src/change_detector.py": "docs/change_detector.md",
            "src/content_validator.py": "docs/content_validator.md",
        },
    )

    assert result == {
        "src/change_detector.py": "docs/change_detector.md",
        "src/content_validator.py": "docs/content_validator.md",
    }


def test_missing_documentation_file(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    result = map_changed_files(
        project,
        [{"file_path": "src/change_detector.py"}],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "missing"
    assert result[0]["mapped"] is False
    assert result[0]["exists"] is False
    assert result[0]["readable"] is False
    assert "Missing documentation file" in str(result[0]["message"])


def test_unmapped_changed_source_file(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    result = map_changed_files(
        project,
        [{"file_path": "src/unknown.py"}],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result == [
        {
            "source_path": "src/unknown.py",
            "documentation_path": None,
            "status": "unmapped",
            "mapped": False,
            "exists": False,
            "readable": False,
            "message": "No documentation mapping configured for src/unknown.py",
        }
    ]


def test_changed_file_dictionary_containing_file_path(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    write_text(project, "docs/change_detector.md")

    result = map_changed_files(
        project,
        [{"file_path": "src/change_detector.py", "change_type": "modified"}],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "mapped"
    assert result[0]["source_path"] == "src/change_detector.py"


def test_changed_file_path_supplied_as_string(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    write_text(project, "docs/change_detector.md")

    result = map_changed_files(
        project,
        "src/change_detector.py",
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "mapped"


def test_duplicate_documentation_targets_are_rejected(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(MappingConfigurationError, match="Conflicting mapping"):
        validate_mapping_config(
            project,
            {
                "src/first.py": "docs/shared.md",
                "src/second.py": "docs/shared.md",
            },
        )


def test_duplicate_source_paths_are_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)

    with pytest.raises(MappingConfigurationError, match="Duplicate source"):
        validate_mapping_config(
            project,
            {
                "src/change_detector.py": "docs/change_detector.md",
                "./src/change_detector.py": "docs/other.md",
            },
        )


@pytest.mark.skipif(
    os.name != "nt",
    reason="Case-insensitive duplicate test is specific to Windows",
)
def test_normalized_duplicate_source_paths_are_rejected_on_windows(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(MappingConfigurationError, match="Duplicate source"):
        validate_mapping_config(
            project,
            {
                "src/change_detector.py": "docs/change_detector.md",
                "SRC/change_detector.py": "docs/other.md",
            },
        )


@pytest.mark.parametrize(
    "invalid_config",
    [
        [],
        "src/change_detector.py",
        None,
        UserDict({"src/change_detector.py": "docs/change_detector.md"}),
    ],
)
def test_invalid_mapping_config_types_are_rejected(
    tmp_path: Path,
    invalid_config: object,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(
        MappingConfigurationError,
        match="mapping_config must be an actual Python dict",
    ):
        validate_mapping_config(project, invalid_config)


def test_dict_subclass_is_rejected(tmp_path: Path) -> None:
    class CustomDict(dict):
        pass

    project = make_project(tmp_path)

    with pytest.raises(
        MappingConfigurationError,
        match="mapping_config must be an actual Python dict",
    ):
        validate_mapping_config(
            project,
            CustomDict({"src/change_detector.py": "docs/change_detector.md"}),
        )


@pytest.mark.parametrize(
    "mapping",
    [
        {"/src/change_detector.py": "docs/change_detector.md"},
        {"src/change_detector.py": "/docs/change_detector.md"},
    ],
)
def test_absolute_paths_are_rejected(
    tmp_path: Path,
    mapping: dict,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(MappingConfigurationError, match="project-relative"):
        validate_mapping_config(project, mapping)


@pytest.mark.parametrize(
    "mapping",
    [
        {"../src/change_detector.py": "docs/change_detector.md"},
        {"src/change_detector.py": "../docs/change_detector.md"},
    ],
)
def test_parent_directory_traversal_is_rejected(
    tmp_path: Path,
    mapping: dict,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(MappingConfigurationError, match="parent traversal"):
        validate_mapping_config(project, mapping)


@pytest.mark.parametrize(
    "mapping",
    [
        {"C:src/change_detector.py": "docs/change_detector.md"},
        {"src/change_detector.py": "C:docs/change_detector.md"},
    ],
)
def test_windows_drive_relative_paths_are_rejected(
    tmp_path: Path,
    mapping: dict,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(MappingConfigurationError, match="drive-relative"):
        validate_mapping_config(project, mapping)


def test_resolved_path_outside_project_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()

    import src.documentation_mapper as documentation_mapper

    original_resolve = Path.resolve

    def fake_resolve(
        path: Path,
        *args: object,
        **kwargs: object,
    ) -> Path:
        if path.name == "change_detector.py":
            return outside / "change_detector.py"
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", fake_resolve)

    with pytest.raises(
        MappingConfigurationError,
        match="resolves outside",
    ):
        documentation_mapper.validate_mapping_config(
            project,
            {"src/change_detector.py": "docs/change_detector.md"},
        )


def test_symlink_source_path_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside.py"
    outside.write_text("outside = True\n", encoding="utf-8")
    source_link = project / "source.py"

    try:
        source_link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported in this environment")

    with pytest.raises(MappingConfigurationError, match="Symlinks"):
        validate_mapping_config(
            project,
            {"source.py": "docs/source.md"},
        )


def test_symlink_documentation_path_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text("# Outside\n", encoding="utf-8")
    documentation_link = project / "documentation.md"

    try:
        documentation_link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not supported in this environment")

    with pytest.raises(MappingConfigurationError, match="Symlinks"):
        validate_mapping_config(
            project,
            {"src/change_detector.py": "documentation.md"},
        )


def test_symlink_parent_directory_is_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    outside_directory = tmp_path / "outside-docs"
    outside_directory.mkdir()
    linked_directory = project / "docs"

    if not can_create_symlinks(outside_directory, linked_directory):
        pytest.skip("Symlinks are not supported in this environment")

    # The helper checks symlink support and removes its test symlink.
    # Re-create the actual symlink so the mapper can detect it.
    linked_directory.symlink_to(
        outside_directory,
        target_is_directory=True,
    )

    with pytest.raises(MappingConfigurationError, match="Symlinks"):
        validate_mapping_config(
            project,
            {"src/change_detector.py": "docs/change_detector.md"},
        )


def test_directory_documentation_target_is_unreadable(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    (project / "docs").mkdir()
    (project / "docs" / "change_detector.md").mkdir()

    result = map_changed_files(
        project,
        ["src/change_detector.py"],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "unreadable"
    assert result[0]["exists"] is True
    assert result[0]["readable"] is False


def test_invalid_utf8_documentation_is_unreadable(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    write_text(project, "docs/change_detector.md")
    (project / "docs" / "change_detector.md").write_bytes(b"\xff")

    result = map_changed_files(
        project,
        ["src/change_detector.py"],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "unreadable"
    assert "not valid UTF-8" in str(result[0]["message"])


def test_permission_error_inspecting_documentation_is_unreadable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    documentation = write_text(project, "docs/change_detector.md")

    original_stat = Path.stat

    def fake_stat(
        path: Path,
        *args: object,
        **kwargs: object,
    ):
        if (
            path == documentation
            and kwargs.get("follow_symlinks", True) is not False
        ):
            raise PermissionError("test permission denied")
        return original_stat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", fake_stat)

    result = map_changed_files(
        project,
        ["src/change_detector.py"],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "unreadable"
    assert "Permission denied" in str(result[0]["message"])


def test_permission_error_reading_documentation_is_unreadable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    documentation = write_text(project, "docs/change_detector.md")

    original_read_text = Path.read_text

    def fake_read_text(
        path: Path,
        *args: object,
        **kwargs: object,
    ):
        if path == documentation:
            raise PermissionError("test read denied")
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fake_read_text)

    result = map_changed_files(
        project,
        ["src/change_detector.py"],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "unreadable"
    assert "Permission denied" in str(result[0]["message"])


def test_source_files_do_not_need_to_exist(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    write_text(project, "docs/change_detector.md")
    missing_source = project / "src" / "change_detector.py"
    assert not missing_source.exists()

    result = map_changed_files(
        project,
        ["src/change_detector.py"],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "mapped"


def test_filename_containing_spaces_is_supported(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    write_text(project, "docs/change detector.md")

    result = map_changed_files(
        project,
        ["src/change detector.py"],
        {"src/change detector.py": "docs/change detector.md"},
    )

    assert result[0]["status"] == "mapped"


def test_mapper_does_not_create_or_modify_files(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)
    documentation = write_text(
        project,
        "docs/change_detector.md",
        "# Original\n",
    )
    original_content = documentation.read_bytes()

    map_changed_files(
        project,
        ["src/change_detector.py"],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert documentation.read_bytes() == original_content
    assert not (project / "docs" / "missing.md").exists()


@pytest.mark.parametrize(
    "mapping",
    [
        {"src/\x00module.py": "docs/module.md"},
        {"src/module.py": "docs/\x00module.md"},
    ],
)
def test_null_characters_in_mapping_paths_are_rejected(
    tmp_path: Path,
    mapping: dict,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(
        MappingConfigurationError,
        match="null character",
    ):
        validate_mapping_config(project, mapping)


def test_invalid_changed_file_entry_is_rejected(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(
        MappingConfigurationError,
        match="Changed source entries",
    ):
        map_changed_files(
            project,
            [123],
            {},
        )


def test_non_iterable_changed_files_input_is_rejected(
    tmp_path: Path,
) -> None:
    project = make_project(tmp_path)

    with pytest.raises(
        MappingConfigurationError,
        match="changed_files must be a path or iterable",
    ):
        map_changed_files(
            project,
            123,
            {},
        )


def test_documentation_disappearing_during_read_is_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    documentation = write_text(
        project,
        "docs/change_detector.md",
    )

    original_read_text = Path.read_text

    def fake_read_text(
        path: Path,
        *args: object,
        **kwargs: object,
    ) -> str:
        if path == documentation:
            raise FileNotFoundError("test file disappeared")

        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fake_read_text)

    result = map_changed_files(
        project,
        ["src/change_detector.py"],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "missing"
    assert result[0]["exists"] is False
    assert result[0]["readable"] is False


def test_os_error_reading_documentation_is_unreadable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(tmp_path)
    documentation = write_text(
        project,
        "docs/change_detector.md",
    )

    original_read_text = Path.read_text

    def fake_read_text(
        path: Path,
        *args: object,
        **kwargs: object,
    ) -> str:
        if path == documentation:
            raise OSError("test disk read failure")

        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fake_read_text)

    result = map_changed_files(
        project,
        ["src/change_detector.py"],
        {"src/change_detector.py": "docs/change_detector.md"},
    )

    assert result[0]["status"] == "unreadable"
    assert result[0]["exists"] is True
    assert result[0]["readable"] is False
    assert "test disk read failure" in str(result[0]["message"])
