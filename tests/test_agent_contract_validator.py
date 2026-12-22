
import importlib.util
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = (
    PROJECT_ROOT
    / ".github"
    / "skills"
    / "agent-contract-validator"
    / "validate_agents.py"
)

spec = importlib.util.spec_from_file_location(
    "validate_agents",
    VALIDATOR_PATH,
)

validator_module = importlib.util.module_from_spec(spec)
sys.modules["validate_agents"] = validator_module
spec.loader.exec_module(validator_module)

ContractValidator = validator_module.ContractValidator


def create_agent(root, filename="test.agent.md", content=None):
    agent_dir = root / ".github" / "agents"
    agent_dir.mkdir(parents=True, exist_ok=True)

    if content is None:
        content = """---
name: Test Agent
description: Test agent definition.
user-invocable: true
disable-model-invocation: true
---

## 1. Role

You are a test agent.
"""

    (agent_dir / filename).write_text(
        content,
        encoding="utf-8",
    )


def create_skill(root, content=None):
    skill_dir = (
        root
        / ".github"
        / "skills"
        / "test-skill"
    )
    skill_dir.mkdir(parents=True, exist_ok=True)

    if content is None:
        content = """---
name: test-skill
description: Test skill definition.
---

# Skill: Test Skill

This is a test skill.
"""

    (skill_dir / "SKILL.md").write_text(
        content,
        encoding="utf-8",
    )


def test_valid_agent_and_skill_pass(tmp_path):
    create_agent(tmp_path)
    create_skill(tmp_path)

    validator = ContractValidator(tmp_path)

    result = validator.run()

    assert result == 0
    assert not [
        finding
        for finding in validator.findings
        if finding.severity == "ERROR"
    ]


def test_missing_agent_metadata_is_detected(tmp_path):
    content = """---
name: Test Agent
description: Test agent.
---

## 1. Role

Test role.
"""

    create_agent(tmp_path, content=content)
    create_skill(tmp_path)

    validator = ContractValidator(tmp_path)

    result = validator.run()

    assert result == 1
    assert any(
        finding.category == "MISSING_METADATA"
        and finding.severity == "ERROR"
        for finding in validator.findings
    )


def test_invalid_agent_boolean_is_detected(tmp_path):
    content = """---
name: Test Agent
description: Test agent.
user-invocable: yes
disable-model-invocation: true
---

## 1. Role

Test role.
"""

    create_agent(tmp_path, content=content)
    create_skill(tmp_path)

    validator = ContractValidator(tmp_path)

    result = validator.run()

    assert result == 1
    assert any(
        finding.category == "AGENT_METADATA_TYPE"
        for finding in validator.findings
    )


def test_duplicate_agent_names_are_detected(tmp_path):
    create_agent(tmp_path, "first.agent.md")

    second_content = """---
name: Test Agent
description: Another test agent.
user-invocable: true
disable-model-invocation: true
---

## 1. Role

Another test role.
"""

    create_agent(
        tmp_path,
        "second.agent.md",
        second_content,
    )
    create_skill(tmp_path)

    validator = ContractValidator(tmp_path)

    result = validator.run()

    assert result == 1
    assert any(
        finding.category == "DUPLICATE_NAME"
        for finding in validator.findings
    )


def test_missing_agent_role_heading_produces_warning(tmp_path):
    content = """---
name: Test Agent
description: Test agent.
user-invocable: true
disable-model-invocation: true
---

# Responsibilities

Test responsibilities.
"""

    create_agent(tmp_path, content=content)
    create_skill(tmp_path)

    validator = ContractValidator(tmp_path)

    result = validator.run()

    assert result == 0
    assert any(
        finding.category == "AGENT_ROLE_SECTION"
        and finding.severity == "WARNING"
        for finding in validator.findings
    )


def test_missing_skill_heading_produces_warning(tmp_path):
    skill_content = """---
name: test-skill
description: Test skill definition.
---

## Responsibilities

Test responsibilities.
"""

    create_agent(tmp_path)
    create_skill(tmp_path, content=skill_content)

    validator = ContractValidator(tmp_path)

    result = validator.run()

    assert result == 0
    assert any(
        finding.category == "SKILL_PURPOSE_SECTION"
        and finding.severity == "WARNING"
        for finding in validator.findings
    )
