"""oh-my-nova-slim Nova plugin entry point.

Imported by the Nova process; pure declaration, no logic beyond registration.
PluginContext, AgentSpec, SkillSpec, and PromptSection are injected by Nova
(from nova.plugins.context); this module never touches the DB itself.
"""

from __future__ import annotations

import json
from pathlib import Path

from nova.plugins.context import AgentSpec, PromptSection, SkillSpec

HERE = Path(__file__).resolve().parent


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
    for name in ("deepwork", "verification-planning"):
        ctx.register_skill(SkillSpec(name=name, source_dir=HERE / "skills" / name))
