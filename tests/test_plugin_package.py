"""Static consistency tests for the oh-my-nova-slim plugin package.

Pure static checks (stdlib + pytest only): JSON/TOML/markdown files are read
as text, never imported or executed. plugin.py runs only inside the Nova
process (Nova injects the registration ctx), so tests assert on its source
text instead of importing it.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

READ_ONLY_KEYS = {"explorer", "oracle", "observer", "librarian"}
FULL_KEYS = {"orchestrator", "fixer", "designer"}

# Six-iron-law keywords (orchestrator IDENTITY.md must contain every one).
ORCHESTRATOR_KEYWORDS = [
    "mutually exclusive",
    "self-contained",
    "path:line",
    "same sub-session",
    "final check",
    "verbatim",
]


def _agents() -> list[dict]:
    data = json.loads((REPO_ROOT / "agents.json").read_text(encoding="utf-8"))
    assert isinstance(data["agents"], list)
    return data["agents"]


def test_every_agent_has_nonempty_identity() -> None:
    """Every agents.json key owns a non-empty agents/<key>/IDENTITY.md."""
    for agent in _agents():
        identity = REPO_ROOT / "agents" / agent["key"] / "IDENTITY.md"
        assert identity.is_file(), f"{agent['key']} lacks IDENTITY.md"
        assert identity.read_text(encoding="utf-8").strip(), (
            f"{agent['key']} IDENTITY.md is empty"
        )


def test_postures_and_modes_match_roles() -> None:
    """orchestrator is the full primary; the specialists are subagents."""
    postures = {a["key"]: a["posture"] for a in _agents()}
    assert set(postures) == READ_ONLY_KEYS | FULL_KEYS
    for key in READ_ONLY_KEYS:
        assert postures[key] == "read_only", key
    for key in FULL_KEYS:
        assert postures[key] == "full", key
    modes = {a["key"]: a.get("mode", "subagent") for a in _agents()}
    assert modes["orchestrator"] == "primary"
    for key in READ_ONLY_KEYS | FULL_KEYS - {"orchestrator"}:
        assert modes[key] == "subagent", key


def test_plugin_toml_parses_with_name_version_enabled() -> None:
    """plugin.toml parses and carries name/version plus enabled=true."""
    with open(REPO_ROOT / "plugin.toml", "rb") as f:
        meta = tomllib.load(f)
    assert meta["name"]
    assert meta["version"]
    assert meta["enabled"] is True


def test_orchestrator_identity_has_six_iron_laws() -> None:
    """The orchestrator identity holds the six-iron-law keywords."""
    text = (
        REPO_ROOT / "agents" / "orchestrator" / "IDENTITY.md"
    ).read_text(encoding="utf-8")
    assert text.strip()
    for keyword in ORCHESTRATOR_KEYWORDS:
        assert keyword in text, f"orchestrator IDENTITY.md lacks keyword: {keyword}"


def test_agents_have_no_parent_links() -> None:
    """Nova's file-based agents are parentless: no `parents` anywhere."""
    for agent in _agents():
        assert "parents" not in agent, agent["key"]
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    assert "parents=" not in text
    assert "get_child_agents" not in text
    assert "nova.db" not in text


def test_delegate_lanes_validates_against_file_catalog() -> None:
    """_delegate_lanes checks targets via nova.agent.catalog subagent mode."""
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    assert "from nova.agent.catalog import get_agent_definition" in text
    assert "get_agent_definition(target, session.workspace_dir)" in text
    assert 'definition.mode != "subagent"' in text


def test_plugin_py_declares_register_and_specs() -> None:
    """plugin.py declares def register(ctx) and imports the spec types."""
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    assert "def register(ctx)" in text
    for name in ("AgentSpec", "SkillSpec", "ToolSpec", "HookSpec"):
        assert name in text, f"plugin.py never imports {name}"
    assert "register_prompt_section" not in text
    assert "PromptSection" not in text


def test_plugin_py_registers_delegate_lanes_tool() -> None:
    """plugin.py registers the delegate_lanes tool via write_scope (static)."""
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    for token in ("register_tool", "ToolSpec", "delegate_lanes", "write_scope"):
        assert token in text, f"plugin.py lacks {token}"


def _skill_dirs() -> list[Path]:
    skills_root = REPO_ROOT / "skills"
    return sorted(
        path
        for path in skills_root.iterdir()
        if path.is_dir() and (path / "SKILL.md").is_file()
    )


def test_plugin_py_registers_all_skills() -> None:
    """plugin.py register_skill list covers every skill directory."""
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    for path in _skill_dirs():
        assert f'"{path.name}"' in text, f"plugin.py never registers skill: {path.name}"


def test_every_skill_has_nonempty_skill_md() -> None:
    """Every skill owns a non-empty skills/<name>/SKILL.md."""
    for path in _skill_dirs():
        assert path.joinpath("SKILL.md").read_text(encoding="utf-8").strip(), (
            f"{path.name} SKILL.md is empty"
        )


def test_every_skill_has_frontmatter_with_name_and_description() -> None:
    """Every SKILL.md opens with frontmatter that Nova's scanner can parse."""
    for path in _skill_dirs():
        text = (path / "SKILL.md").read_text(encoding="utf-8")
        assert text.startswith("---\n"), f"{path.name} SKILL.md lacks frontmatter"
        end = text.find("\n---\n", 4)
        assert end != -1, f"{path.name} SKILL.md frontmatter is not closed"
        fields: dict[str, str] = {}
        for line in text[4:end].splitlines():
            if ":" in line and not line[:1].isspace():
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip()
        assert fields.get("name") == path.name, f"{path.name} frontmatter name mismatch"
        assert fields.get("description"), f"{path.name} frontmatter lacks description"


def test_plugin_py_registers_edit_rescue_hook() -> None:
    """plugin.py registers the edit rescue hook via edit_rescue.py (static)."""
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    for token in ("register_hook", "HookSpec", "edit_rescue", "_rescue_edit"):
        assert token in text, f"plugin.py lacks {token}"
    assert (REPO_ROOT / "edit_rescue.py").is_file()


def test_write_scope_module_exists_with_finder() -> None:
    """write_scope.py exists and defines find_write_conflict (static)."""
    path = REPO_ROOT / "write_scope.py"
    assert path.is_file(), "write_scope.py is missing"
    text = path.read_text(encoding="utf-8")
    assert "def find_write_conflict" in text


def test_delegate_lanes_labels_carry_step_id() -> None:
    """plugin.py builds the dispatch label via lane_label (static).

    The step_id -> label mapping itself lives in write_scope.lane_label
    (covered by test_write_scope.py); here we pin the wiring.
    """
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    assert "lane_label" in text
    assert "label=lane_label(lane)" in text
