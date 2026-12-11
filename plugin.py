"""oh-my-nova-slim Nova plugin entry point.

Imported by the Nova process; pure declaration, no logic beyond registration.
PluginContext, AgentSpec, SkillSpec, and PromptSection are injected by Nova
(from nova.plugins.context); this module never touches the DB itself.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from nova.plugins.context import AgentSpec, PromptSection, SkillSpec, ToolSpec

HERE = Path(__file__).resolve().parent


def _load_write_scope():
    """Load find_write_conflict + LANES_SCHEMA from write_scope.py by path."""
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_write_scope", HERE / "write_scope.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.find_write_conflict, module.LANES_SCHEMA


async def _delegate_lanes(lanes, **kwargs):
    from novakit.llm import ToolResult

    from nova.agent.spawn import MAX_SPAWN_DEPTH, SPAWN_DEPTH
    from nova.db import get_default_data_source
    from nova.session.manager import get_session_manager
    from nova.tasks.manager import get_background_task_manager

    find_write_conflict, _ = _load_write_scope()
    if not lanes:
        return ToolResult(success=False, content="no lanes")
    conflict = find_write_conflict(lanes if isinstance(lanes, list) else [])
    if conflict:
        return ToolResult(success=False, content=conflict)
    if SPAWN_DEPTH.get() + 1 > MAX_SPAWN_DEPTH:
        return ToolResult(success=False, content="spawn depth limit")
    session = get_session_manager().get_current_session()
    if session is None:
        return ToolResult(success=False, content="no active session")
    parent_key = session.agent_key or "main"
    children = {
        c["key"] for c in await get_default_data_source().get_child_agents(parent_key)
    }
    for lane in lanes:
        if lane.get("target") not in children:
            return ToolResult(
                success=False, content=f"unknown target '{lane.get('target')}'"
            )
    task_ids: list[str] = []
    for lane in lanes:
        record = get_background_task_manager().submit(
            "subagent",
            {
                "target": lane["target"],
                "task_message": lane["task"],
                "depth": SPAWN_DEPTH.get() + 1,
                "workspace": session.workspace_dir,
                "parent_session_id": session.id,
            },
            session_id=session.id,
            label=f"lane:{lane['target']}",
            timeout_seconds=None,
            background=True,
        )
        task_ids.append(str(getattr(record, "task_id", record)))
    return ToolResult(
        success=True,
        content=f"dispatched {len(task_ids)} lanes: " + ", ".join(task_ids),
    )


def load_agents(path: str | Path) -> list[dict]:
    """Read the AgentSpec roster from agents.json."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["agents"]


def register(ctx):
    # 1. Main-agent orchestration section.
    ctx.register_prompt_section(
        PromptSection(
            slot="after_identity",
            markdown=(HERE / "orchestration.md").read_text(encoding="utf-8"),
            order=100,
        )
    )
    # 2. Five specialists.
    for spec in load_agents(HERE / "agents.json"):
        ctx.register_agent(
            AgentSpec(
                key=spec["key"],
                name=spec["name"],
                description=spec["description"],
                posture=spec["posture"],
                tools=spec.get("tools"),
                identity_md=(HERE / "agents" / spec["key"] / "IDENTITY.md").read_text(
                    encoding="utf-8"
                ),
                parents=spec.get("parents", ["main"]),
            )
        )
    # 3. Skills.
    for name in (
        "clonedeps",
        "codemap",
        "deepwork",
        "simplify",
        "step-back",
        "verification-planning",
    ):
        ctx.register_skill(SkillSpec(name=name, source_dir=HERE / "skills" / name))
    # 4. Parallel-lane dispatch tool (main agent only).
    _, lanes_schema = _load_write_scope()
    ctx.register_tool(
        ToolSpec(
            name="delegate_lanes",
            description=(
                "Dispatch multiple sub-agents in one call with a "
                "write-scope mutual-exclusion precheck plus parallel "
                "background dispatch; main agent only."
            ),
            func=_delegate_lanes,
            params_schema=lanes_schema,
        )
    )
