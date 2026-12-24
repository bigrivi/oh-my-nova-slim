"""Unit tests for write_scope.find_write_conflict (stdlib + pytest only)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from write_scope import LANES_SCHEMA, find_write_conflict, lane_label


def _lane(target: str, *paths: str) -> dict:
    return {"target": target, "task": "do it", "write_scope": list(paths)}


def test_disjoint_scopes_have_no_conflict() -> None:
    lanes = [_lane("fixer", "src/a"), _lane("designer", "src/b")]
    assert find_write_conflict(lanes) is None


def test_equal_paths_conflict() -> None:
    lanes = [_lane("fixer", "src/a"), _lane("designer", "src/a")]
    message = find_write_conflict(lanes)
    assert message is not None
    assert "fixer" in message and "designer" in message
    assert "src/a" in message


def test_nested_prefix_paths_conflict() -> None:
    lanes = [_lane("fixer", "src"), _lane("designer", "src/a/b")]
    message = find_write_conflict(lanes)
    assert message is not None
    assert "overlap" in message


def test_sibling_prefix_does_not_conflict() -> None:
    lanes = [_lane("fixer", "src/ab"), _lane("designer", "src/a")]
    assert find_write_conflict(lanes) is None


def test_empty_scopes_never_conflict() -> None:
    lanes = [
        {"target": "explorer", "task": "recon"},
        _lane("fixer", "src/a"),
        {"target": "oracle", "task": "advise", "write_scope": []},
    ]
    assert find_write_conflict(lanes) is None


def test_lanes_schema_requires_target_and_task() -> None:
    assert LANES_SCHEMA["required"] == ["lanes"]
    item = LANES_SCHEMA["properties"]["lanes"]["items"]
    assert set(item["required"]) == {"target", "task"}
    assert "write_scope" in item["properties"]


def test_lanes_schema_has_optional_step_id() -> None:
    item = LANES_SCHEMA["properties"]["lanes"]["items"]
    assert item["properties"]["step_id"]["type"] == "string"
    assert "step_id" not in item["required"]


def test_lanes_schema_has_optional_description() -> None:
    item = LANES_SCHEMA["properties"]["lanes"]["items"]
    assert item["properties"]["description"]["type"] == "string"
    assert "description" not in item["required"]


def test_lane_label_with_step_id() -> None:
    assert lane_label({"target": "fixer", "task": "t", "step_id": "T3"}) == "T3 fixer"


def test_lane_label_without_step_id() -> None:
    assert lane_label({"target": "fixer", "task": "t"}) == "lane:fixer"


def test_lane_label_blank_step_id_falls_back() -> None:
    assert lane_label({"target": "fixer", "task": "t", "step_id": "  "}) == (
        "lane:fixer"
    )
