"""Subagent board summary + entrypoint manifest checks."""

from __future__ import annotations

import importlib.util
import tomllib
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_board():
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_subagent_board_test", REPO_ROOT / "subagent_board.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_summarize_tasks_exposes_only_public_fields() -> None:
    board = _load_board()
    payload = board.summarize_tasks(
        [
            {
                "kind": "subagent",
                "task_id": "t1",
                "session_id": "s1",
                "status": "running",
                "label": "lane: frontend-developer",
                "metadata": {"target": "frontend-developer", "output": "secret"},
            },
            {"kind": "other", "task_id": "t2", "session_id": "s1", "status": "x"},
        ]
    )
    assert payload["session_id"] == "s1"
    assert payload["items"] == [
        {
            "id": "t1",
            "title": "frontend-developer",
            "subtitle": "frontend-developer",
            "status": "running",
        }
    ]


def test_board_without_session_is_empty() -> None:
    board = _load_board()
    request = SimpleNamespace(state=SimpleNamespace(plugin_session_id=None))
    assert board.subagent_board(request)["items"] == []


def test_manifest_declares_gui_and_tui_entrypoints() -> None:
    with open(REPO_ROOT / "plugin.toml", "rb") as f:
        manifest = tomllib.load(f)
    entrypoints = manifest["entrypoints"]
    for surface in ("gui", "tui"):
        assert (REPO_ROOT / entrypoints[surface]).is_file()
