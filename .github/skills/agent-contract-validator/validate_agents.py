
"""Validate GitHub Copilot agent and skill contracts.

Run from the repository root:

    python .github/skills/agent-contract-validator/validate_agents.py

Optionally specify a repository root:

    python .github/skills/agent-contract-validator/validate_agents.py C:/path/to/repository
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


AGENTS_DIRECTORY = Path(".github/agents")
SKILLS_DIRECTORY = Path(".github/skills")

REQUIRED_AGENT_FIELDS = {
    "name",
    "description",
    "user-invocable",
    "disable-model-invocation",
}

REQUIRED_SKILL_FIELDS = {
    "name",
    "description",
}

AGENT_BOOLEAN_FIELDS = {
    "user-invocable",
    "disable-model-invocation",
}

KEBAB_CASE_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass
class Finding:
    """Represents one validation finding."""

    category: str
    severity: str
    file_path: str
    message: str


class ContractValidator:
    """Read-only validator for agent and skill definitions."""

    def __init__(self, repository_root: Path) -> None:
        self.repository_root = repository_root.resolve()
        self.findings: list[Finding] = []
        self.agent_count = 0
        self.skill_count = 0

    def add_finding(
        self,
        category: str,
        severity: str,
        file_path: str,
        message: str,
    ) -> None:
        """Record a validation finding."""
        self.findings.append(
            Finding(
                category=category,
                severity=severity,
                file_path=file_path,
                message=message,
            )
        )

    def display_path(self, path: Path) -> str:
        """Return a repository-relative path where possible."""
        try:
            return str(path.relative_to(self.repository_root))
        except ValueError:
            return str(path)

    @staticmethod
    def parse_frontmatter(
        content: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Parse simple YAML-style frontmatter without external dependencies.

        This intentionally supports only simple scalar values and does not
        attempt to implement the complete YAML specification.
        """
        lines = content.splitlines()

        if not lines or lines[0].strip() != "---":
            return None, "File must start with YAML frontmatter (---)."

        closing_index = None

        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                closing_index = index
                break

        if closing_index is None:
            return None, "YAML frontmatter closing delimiter is missing."

        metadata: dict[str, Any] = {}

        for line_number, line in enumerate(
            lines[1:closing_index],
            start=2,
        ):
            stripped = line.strip()

            if not stripped or stripped.startswith("#"):
                continue

            if ":" not in line:
                return None, (
                    f"Invalid frontmatter entry at line {line_number}: "
                    "expected key: value."
                )

            key, raw_value = line.split(":", 1)
            key = key.strip()
            value = raw_value.strip()

            if not key:
                return None, f"Empty metadata key at line {line_number}."

            if key in metadata:
                return None, f"Duplicate metadata key '{key}'."

            if not value:
                metadata[key] = ""
                continue

            if value.lower() == "true":
                metadata[key] = True
            elif value.lower() == "false":
                metadata[key] = False
            elif (
                len(value) >= 2
                and value[0] == value[-1]
                and value[0] in {"'", '"'}
            ):
                metadata[key] = value[1:-1]
            else:
                metadata[key] = value

        return metadata, None

    def read_file(self, path: Path) -> str | None:
        """Read a UTF-8 file without modifying it."""
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            self.add_finding(
                "FILE_ENCODING",
                "ERROR",
                self.display_path(path),
                "File is not valid UTF-8.",
            )
        except OSError as exc:
            self.add_finding(
                "FILE_READ",
                "ERROR",
                self.display_path(path),
                f"Unable to read file: {exc}",
            )

        return None

    def validate_required_fields(
        self,
        metadata: dict[str, Any],
        required_fields: set[str],
        path: Path,
    ) -> bool:
        """Check presence and non-empty values of required metadata."""
        valid = True

        for field in sorted(required_fields):
            if field not in metadata:
                self.add_finding(
                    "MISSING_METADATA",
                    "ERROR",
                    self.display_path(path),
                    f"Required metadata field '{field}' is missing.",
                )
                valid = False
            elif metadata[field] == "":
                self.add_finding(
                    "EMPTY_METADATA",
                    "ERROR",
                    self.display_path(path),
                    f"Required metadata field '{field}' is empty.",
                )
                valid = False

        return valid

    def validate_agent(self, path: Path) -> str | None:
        """Validate one agent definition and return its name if valid."""
        content = self.read_file(path)

        if content is None:
            return None

        metadata, error = self.parse_frontmatter(content)

        if error:
            self.add_finding(
                "AGENT_FRONTMATTER",
                "ERROR",
                self.display_path(path),
                error,
            )
            return None

        assert metadata is not None

        self.validate_required_fields(
            metadata,
            REQUIRED_AGENT_FIELDS,
            path,
        )

        for field in AGENT_BOOLEAN_FIELDS:
            if field in metadata and not isinstance(metadata[field], bool):
                self.add_finding(
                    "AGENT_METADATA_TYPE",
                    "ERROR",
                    self.display_path(path),
                    f"Metadata field '{field}' must be true or false.",
                )

        agent_name = metadata.get("name")

        if not isinstance(agent_name, str) or not agent_name.strip():
            return None

        if not path.name.endswith(".agent.md"):
            self.add_finding(
                "AGENT_FILENAME",
                "ERROR",
                self.display_path(path),
                "Agent filename must end with '.agent.md'.",
            )

        if not re.search(
                r"^#{1,6}\s+(?:\d+(?:\.\d+)*\.?\s+)?Role\b",
                content,
                flags=re.MULTILINE | re.IGNORECASE,
        ):
            self.add_finding(
                "AGENT_ROLE_SECTION",
                "WARNING",
                self.display_path(path),
                "A Role heading was not found.",
            )

        return agent_name.strip()

    def validate_skill(self, path: Path) -> str | None:
        """Validate one skill definition and return its name if valid."""
        content = self.read_file(path)

        if content is None:
            return None

        metadata, error = self.parse_frontmatter(content)

        if error:
            self.add_finding(
                "SKILL_FRONTMATTER",
                "ERROR",
                self.display_path(path),
                error,
            )
            return None

        assert metadata is not None

        self.validate_required_fields(
            metadata,
            REQUIRED_SKILL_FIELDS,
            path,
        )

        skill_name = metadata.get("name")

        if not isinstance(skill_name, str) or not skill_name.strip():
            return None

        skill_name = skill_name.strip()
        expected_directory = path.parent.name

        if skill_name != expected_directory:
            self.add_finding(
                "SKILL_NAME_MISMATCH",
                "ERROR",
                self.display_path(path),
                (
                    f"Skill name '{skill_name}' does not match "
                    f"directory '{expected_directory}'."
                ),
            )

        if not KEBAB_CASE_PATTERN.fullmatch(skill_name):
            self.add_finding(
                "SKILL_NAMING",
                "ERROR",
                self.display_path(path),
                "Skill name must use lowercase kebab-case.",
            )

        if not re.search(
            r"^#\s+Skill:\s+.+$",
            content,
            flags=re.MULTILINE | re.IGNORECASE,
        ):
            self.add_finding(
                "SKILL_PURPOSE_SECTION",
                "WARNING",
                self.display_path(path),
                "A '# Skill: ...' heading was not found.",
            )

        return skill_name

    def check_duplicate_names(
        self,
        names: list[tuple[str, str]],
        category: str,
    ) -> None:
        """Report duplicate names within a category."""
        seen: dict[str, str] = {}

        for name, file_path in names:
            if name in seen:
                self.add_finding(
                    "DUPLICATE_NAME",
                    "ERROR",
                    file_path,
                    (
                        f"Duplicate {category} name '{name}'. "
                        f"Also declared in {seen[name]}."
                    ),
                )
            else:
                seen[name] = file_path

    def validate_agents(self) -> None:
        """Validate all agent definitions."""
        directory = self.repository_root / AGENTS_DIRECTORY

        if not directory.is_dir():
            self.add_finding(
                "AGENT_DIRECTORY",
                "ERROR",
                str(AGENTS_DIRECTORY),
                "Agent directory does not exist.",
            )
            return

        paths = sorted(directory.glob("*.agent.md"))
        self.agent_count = len(paths)

        if not paths:
            self.add_finding(
                "AGENT_FILES",
                "ERROR",
                str(AGENTS_DIRECTORY),
                "No '.agent.md' files were found.",
            )
            return

        names: list[tuple[str, str]] = []

        for path in paths:
            name = self.validate_agent(path)

            if name:
                names.append((name, self.display_path(path)))

        self.check_duplicate_names(names, "agent")

    def validate_skills(self) -> None:
        """Validate all skill definitions."""
        directory = self.repository_root / SKILLS_DIRECTORY

        if not directory.is_dir():
            self.add_finding(
                "SKILL_DIRECTORY",
                "ERROR",
                str(SKILLS_DIRECTORY),
                "Skills directory does not exist.",
            )
            return

        skill_files = sorted(directory.glob("*/SKILL.md"))
        self.skill_count = len(skill_files)

        if not skill_files:
            self.add_finding(
                "SKILL_FILES",
                "ERROR",
                str(SKILLS_DIRECTORY),
                "No skill SKILL.md files were found.",
            )
            return

        names: list[tuple[str, str]] = []

        for path in skill_files:
            name = self.validate_skill(path)

            if name:
                names.append((name, self.display_path(path)))

        self.check_duplicate_names(names, "skill")

    def run(self) -> int:
        """Execute all checks and return a CI-compatible exit code."""
        if not self.repository_root.is_dir():
            self.add_finding(
                "REPOSITORY_ROOT",
                "ERROR",
                str(self.repository_root),
                "Repository root does not exist or is not a directory.",
            )
            self.print_summary()
            return 2

        self.validate_agents()
        self.validate_skills()
        self.print_summary()

        has_errors = any(
            finding.severity == "ERROR"
            for finding in self.findings
        )

        return 1 if has_errors else 0

    def print_summary(self) -> None:
        """Print validation findings and summary."""
        print("\n=== Agentic SDLC Framework Validation ===\n")

        print(f"Repository: {self.repository_root}")
        print(f"Agent files inspected: {self.agent_count}")
        print(f"Skill files inspected: {self.skill_count}")

        errors = [
            finding
            for finding in self.findings
            if finding.severity == "ERROR"
        ]

        warnings = [
            finding
            for finding in self.findings
            if finding.severity == "WARNING"
        ]

        if self.findings:
            print("\n=== Findings ===")

            for finding in self.findings:
                print(
                    f"\n[{finding.severity}] {finding.category}"
                    f"\nFile: {finding.file_path}"
                    f"\nIssue: {finding.message}"
                )
        else:
            print("\nNo validation findings.")

        print("\n=== Summary ===")
        print(f"Errors: {len(errors)}")
        print(f"Warnings: {len(warnings)}")

        if errors:
            print("Final outcome: FAIL")
        elif warnings:
            print("Final outcome: PASS WITH WARNINGS")
        else:
            print("Final outcome: PASS")


def main() -> int:
    """Command-line entry point."""
    if len(sys.argv) > 2:
        print(
            "Usage: python validate_agents.py [repository_root]",
            file=sys.stderr,
        )
        return 2

    repository_root = (
        Path(sys.argv[1])
        if len(sys.argv) == 2
        else Path.cwd()
    )

    validator = ContractValidator(repository_root)
    return validator.run()


if __name__ == "__main__":
    raise SystemExit(main())
