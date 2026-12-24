"""Write-scope overlap check for parallel dispatch lanes (stdlib only).

Kept dependency-free so the slim repo's test suite can exercise it without
Nova or novakit installed.
"""

from __future__ import annotations

import os
import posixpath
from pathlib import PurePosixPath

LANES_SCHEMA = {
    "type": "object",
    "properties": {
        "lanes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "target": {"type": "string"},
                    "task": {"type": "string"},
                    "step_id": {
                        "type": "string",
                        "description": (
                            "Plan step this lane executes, e.g. T3 (optional)"
                        ),
                    },
                    "write_scope": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "description": {
                        "type": "string",
                        "description": (
                            "A short 3-5 word label for the lane, "
                            "displayed to the user (optional)"
                        ),
                    },
                },
                "required": ["target", "task"],
            },
        }
    },
    "required": ["lanes"],
}


def _normalize(path: str) -> str:
    expanded = os.path.expanduser(path)
    return posixpath.normpath(PurePosixPath(expanded).as_posix())


def _lane_label(lane: dict, index: int) -> str:
    target = lane.get("target")
    return str(target) if target else f"#{index}"


def lane_label(lane: dict) -> str:
    """Build the background-task label for one dispatch lane.

    Args:
        lane: Lane entry with ``target`` and optional ``step_id``.

    Returns:
        ``"<step_id> <target>"`` (e.g. ``"T3 fixer"``) when a non-blank
        ``step_id`` is present, else ``"lane:<target>"``.
    """
    target = lane.get("target")
    step_id = str(lane.get("step_id") or "").strip()
    if step_id:
        return f"{step_id} {target}" if target else step_id
    return f"lane:{target}" if target else "lane:?"


def find_write_conflict(lanes: list[dict]) -> str | None:
    """Return a human-readable overlap message, or None when scopes are disjoint.

    Args:
        lanes: Each entry carries ``target``, ``task`` and an optional
            ``write_scope`` list of paths. Entries without a scope are
            treated as read-only and never conflict.

    Returns:
        A ``"write scope conflict: lane 'x' and lane 'y' overlap on '<path>'"``
        string on the first overlap found, else None.
    """
    normalized: list[tuple[str, list[str]]] = []
    for index, lane in enumerate(lanes):
        label = _lane_label(lane, index)
        paths = [
            _normalize(p)
            for p in (lane.get("write_scope") or [])
            if isinstance(p, str) and p.strip()
        ]
        normalized.append((label, paths))
    for i in range(len(normalized)):
        label_i, paths_i = normalized[i]
        for j in range(i + 1, len(normalized)):
            label_j, paths_j = normalized[j]
            for a in paths_i:
                for b in paths_j:
                    if a == b or a.startswith(b + "/") or b.startswith(a + "/"):
                        overlap = a if len(a) >= len(b) else b
                        return (
                            f"write scope conflict: lane '{label_i}' and lane "
                            f"'{label_j}' overlap on '{overlap}'"
                        )
    return None
