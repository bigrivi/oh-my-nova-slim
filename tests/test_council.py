"""Tests for the council multi-model deliberation helpers.

Pure static checks (stdlib + pytest only): council.py is loaded by path,
never imported as a package; plugin.py is asserted on as source text since
it only runs inside the Nova process.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_council():
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_council_under_test", REPO_ROOT / "council.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_parse_councillor_valid() -> None:
    """A well-formed provider/model spec splits into both parts."""
    mod = _load_council()
    assert mod.parse_councillor("openai/gpt-4o") == ("openai", "gpt-4o")


def test_parse_councillor_missing_slash() -> None:
    """No slash means no parseable spec."""
    mod = _load_council()
    assert mod.parse_councillor("openai") is None


def test_parse_councillor_empty_side() -> None:
    """An empty provider or model side is rejected."""
    mod = _load_council()
    assert mod.parse_councillor("/gpt-4o") is None
    assert mod.parse_councillor("openai/") is None
    assert mod.parse_councillor("/") is None


def test_build_synthesis_prompt_holds_question_answers_and_rule() -> None:
    """The synthesis prompt carries the question, each answer, and the rule."""
    mod = _load_council()
    prompt = mod.build_synthesis_prompt(
        "Is the sky blue?", [("a/m1", "Yes."), ("b/m2", "Mostly.")]
    )
    assert "Is the sky blue?" in prompt
    assert "Yes." in prompt and "Mostly." in prompt
    assert "a/m1" in prompt and "b/m2" in prompt
    assert "consensus:" in prompt


def test_parse_consensus_values_and_case() -> None:
    """Each verdict parses, case-insensitively; anything else is unknown."""
    mod = _load_council()
    assert mod.parse_consensus("consensus: unanimous\nWell...") == "unanimous"
    assert mod.parse_consensus("Consensus: Majority\nWell...") == "majority"
    assert mod.parse_consensus("CONSENSUS: SPLIT\nHmm.") == "split"
    assert mod.parse_consensus("No verdict here.") == "unknown"
    assert mod.parse_consensus("") == "unknown"


def test_format_council_structure() -> None:
    """Fixed input renders all three sections plus the consensus line."""
    mod = _load_council()
    out = mod.format_council(
        "Q?",
        [("a/m1", "Yes."), ("b/m2", "ERROR: boom")],
        "consensus: majority\nMostly yes.",
    )
    assert "## Council Response" in out
    assert "consensus: majority\nMostly yes." in out
    assert "## Per-Councillor Details" in out
    assert "- a/m1: Yes." in out
    assert "- b/m2: ERROR: boom" in out
    assert "## Council Summary" in out
    assert "consensus: majority" in out.split("## Council Summary")[1]


def test_council_module_exists_with_schema() -> None:
    """council.py exists and defines COUNCIL_SCHEMA (static)."""
    path = REPO_ROOT / "council.py"
    assert path.is_file(), "council.py is missing"
    assert "COUNCIL_SCHEMA" in path.read_text(encoding="utf-8")


def test_plugin_py_registers_council_tool() -> None:
    """plugin.py wires the council tool into register (static)."""
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    for token in ("council", "register_tool"):
        assert token in text, f"plugin.py lacks {token}"
