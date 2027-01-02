"""Read-only subagent board summary for the GUI and TUI code entrypoints."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

TERMINAL_STATUSES = frozenset(
    {"succeeded", "failed", "cancelled", "timed_out", "interrupted"}
)


def _text(value: object) -> str:
    """Return *value* as text when it is a string, otherwise an empty string."""
    return value.strip() if isinstance(value, str) else ""


def _humanized_label(label: str) -> str:
    """Drop a ``lane:`` or ``delegate:`` prefix from a task label."""
    lowered = label.lower()
    for prefix in ("lane:", "delegate:"):
        if lowered.startswith(prefix):
            return label[len(prefix) :].strip()
    return label.strip()


def _task_title(task: Mapping[str, Any]) -> tuple[str, str]:
    """Return ``(title, target)`` using only public task snapshot fields."""
    metadata = task.get("metadata") if isinstance(task.get("metadata"), Mapping) else {}
    title = (
        _text(metadata.get("task_title"))
        or _text(metadata.get("description"))
        or _humanized_label(_text(task.get("label")))
        or _text(metadata.get("target"))
        or _text(task.get("task_id"))
    )
    target = _text(metadata.get("target"))
    return title, target


def summarize_tasks(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize background subagent tasks without exposing task output.

    Args:
        tasks: Task snapshots from ``TaskRecord.to_dict(include_output=False)``.

    Returns:
        ``{"items": [...], "session_id": ..., "kind": "subagent"}`` where each
        item contains only ``id``, ``title``, ``subtitle``, and ``status``.
    """
    session_id = ""
    items: list[dict[str, str]] = []
    for task in tasks:
        if not isinstance(task, Mapping):
            continue
        if task.get("kind") != "subagent":
            continue
        if not session_id and isinstance(task.get("session_id"), str):
            session_id = task["session_id"]
        title, target = _task_title(task)
        status = _text(task.get("status")) or "queued"
        items.append(
            {
                "id": _text(task.get("task_id")),
                "title": title,
                "subtitle": target,
                "status": status,
            }
        )
    return {"items": items, "session_id": session_id, "kind": "subagent"}


def subagent_board(request: Any = None, session_id: str | None = None) -> dict[str, Any]:
    """Return the current session's subagent summary for the plugin route.

    Args:
        request: Optional host request, used only for ``plugin_session_id``.
        session_id: Optional explicit session state used by direct callers.

    Returns:
        A list-shaped payload for ``kind = "list"`` and code panels.
    """
    if session_id is None:
        state = getattr(request, "state", None)
        session_id = getattr(state, "plugin_session_id", None)
    if not isinstance(session_id, str) or not session_id:
        return {"items": [], "session_id": "", "kind": "subagent"}

    from nova.tasks.manager import get_background_task_manager

    tasks = get_background_task_manager().list_for_session(session_id)
    payload = summarize_tasks([task.to_dict(include_output=False) for task in tasks])
    payload["session_id"] = session_id
    return payload
