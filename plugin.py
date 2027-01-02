"""oh-my-nova-slim Nova plugin entry point.

Imported by the Nova process; pure declaration, no logic beyond registration.
PluginContext, AgentSpec, SkillSpec, and ToolSpec are injected by Nova
(from nova.plugins.context); this module never touches the DB itself.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from nova.plugins.context import (
    AgentSpec,
    HookSpec,
    SkillSpec,
    ToolSpec,
)

HERE = Path(__file__).resolve().parent


def _load_edit_rescue():
    """Load rescue_old_string from edit_rescue.py by path."""
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_edit_rescue", HERE / "edit_rescue.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.rescue_old_string


def _rescue_edit(ctx):
    """tool.before hook for `edit`: tolerate whitespace/indentation drift.

    When the model's oldString does not match the file exactly but does match
    once trailing whitespace or indentation is ignored (uniquely), rewrite the
    call's oldString to the exact file text so the edit succeeds.
    """
    args = getattr(ctx, "args", None)
    if not isinstance(args, dict):
        return None
    file_path = args.get("filePath")
    old_string = args.get("oldString")
    if not isinstance(file_path, str) or not isinstance(old_string, str):
        return None
    try:
        from nova.tools.workspace_context import resolve_path

        path = resolve_path(file_path)
        if not path.is_file():
            from nova.session.manager import get_session_manager

            session = get_session_manager().get_current_session()
            workspace = getattr(session, "workspace_dir", None) if session else None
            if workspace:
                alt = Path(workspace).expanduser() / file_path
                if alt.is_file():
                    path = alt
        if not path.is_file():
            return None
        content = path.read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 -- a rescue hook must never break edit
        return None
    try:
        fixed = _load_edit_rescue()(content, old_string)
    except Exception:  # noqa: BLE001
        return None
    if not fixed or fixed == old_string:
        return None
    next_args = dict(args)
    next_args["oldString"] = fixed
    return {"args": next_args}


def _load_write_scope():
    """Load find_write_conflict + LANES_SCHEMA from write_scope.py by path."""
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_write_scope", HERE / "write_scope.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.find_write_conflict, module.LANES_SCHEMA, module.lane_label


async def _delegate_lanes(lanes, **kwargs):
    from novakit.llm import ToolResult

    from nova.agent.catalog import get_agent_definition
    from nova.agent.spawn import MAX_SPAWN_DEPTH, SPAWN_DEPTH
    from nova.session.manager import get_session_manager
    from nova.tasks.manager import get_background_task_manager

    find_write_conflict, _, lane_label = _load_write_scope()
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
    for lane in lanes:
        target = lane.get("target")
        definition = get_agent_definition(target, session.workspace_dir)
        if definition is None or definition.mode != "subagent":
            return ToolResult(success=False, content=f"unknown target '{target}'")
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
                "description": str(lane.get("description") or "").strip(),
            },
            session_id=session.id,
            label=lane_label(lane),
            timeout_seconds=None,
            background=True,
        )
        task_ids.append(str(getattr(record, "task_id", record)))
    return ToolResult(
        success=True,
        content=f"dispatched {len(task_ids)} lanes: " + ", ".join(task_ids),
    )


def _load_ast_grep():
    """Load find_sg/build_args/parse_matches/format_* helpers by path."""
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_tools_ast_grep", HERE / "tools_ast_grep.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _sg_fail(content: str):
    from novakit.llm import ToolResult

    return ToolResult(success=False, content=content)


async def _ast_grep_search(**kwargs):
    from novakit.llm import ToolResult

    mod = _load_ast_grep()
    lang = kwargs.get("lang", "")
    if lang not in mod.CLI_LANGUAGES:
        return ToolResult(success=False, content=f"unsupported lang '{lang}'")
    pattern = kwargs.get("pattern")
    if not pattern:
        return ToolResult(success=False, content="pattern is required")
    sg = mod.find_sg()
    if sg is None:
        return _sg_fail(
            "ast-grep not found; install it: "
            "brew install ast-grep (or cargo install ast-grep)"
        )
    args = mod.build_args(
        pattern,
        lang,
        context=kwargs.get("context") or 0,
        globs=kwargs.get("globs"),
        paths=kwargs.get("paths"),
        sg=sg,
    )
    try:
        import subprocess

        proc = subprocess.run(
            args, capture_output=True, text=True, timeout=mod.TIMEOUT_SECONDS
        )
        stdout, stderr = proc.stdout or "", proc.stderr or ""
        if proc.returncode != 0 and not stdout.strip():
            if "No files found" in stderr:
                return ToolResult(success=True, content="No matches found.")
            if stderr.strip():
                return ToolResult(
                    success=False, content=f"ast-grep error: {stderr.strip()[:2000]}"
                )
            return ToolResult(success=True, content="No matches found.")
        truncated = None
        if len(stdout) >= mod.MAX_OUTPUT_BYTES:
            stdout = stdout[: mod.MAX_OUTPUT_BYTES]
            truncated = "max_output_bytes"
        matches = mod.parse_matches(stdout)
        if len(matches) > mod.MAX_MATCHES:
            truncated = truncated or "max_matches"
        output = mod.format_search(matches, truncated)
        if not matches:
            hint = mod.get_empty_result_hint(pattern, lang)
            if hint:
                output += f"\n\n{hint}"
        return ToolResult(success=True, content=output)
    except FileNotFoundError as e:
        return ToolResult(success=False, content=f"ast-grep not found: {e}")
    except TimeoutError as e:
        return ToolResult(success=False, content=f"ast-grep timeout: {e}")
    except Exception as e:  # never raise; answer every announced call
        name = type(e).__name__
        if name == "TimeoutExpired":
            return ToolResult(success=False, content=f"ast-grep timeout: {e}")
        return ToolResult(success=False, content=f"ast-grep failed: {e}")


async def _ast_grep_replace(**kwargs):
    from novakit.llm import ToolResult

    mod = _load_ast_grep()
    lang = kwargs.get("lang", "")
    if lang not in mod.CLI_LANGUAGES:
        return ToolResult(success=False, content=f"unsupported lang '{lang}'")
    pattern, rewrite = kwargs.get("pattern"), kwargs.get("rewrite")
    if not pattern or not rewrite:
        return ToolResult(success=False, content="pattern and rewrite are required")
    sg = mod.find_sg()
    if sg is None:
        return _sg_fail(
            "ast-grep not found; install it: "
            "brew install ast-grep (or cargo install ast-grep)"
        )
    dry_run = kwargs.get("dryRun", True)
    if dry_run is None:
        dry_run = True
    common = {
        "rewrite": rewrite,
        "globs": kwargs.get("globs"),
        "paths": kwargs.get("paths"),
        "replace": True,
        "sg": sg,
    }
    try:
        import subprocess

        # Always preview first: --update-all conflicts with --json, so the
        # applying run cannot report what it changed. The JSON preview gives
        # the matches (files + replacements) and the apply run writes them.
        preview = subprocess.run(
            mod.build_args(pattern, lang, update_all=False, **common),
            capture_output=True,
            text=True,
            timeout=mod.TIMEOUT_SECONDS,
        )
        stdout, stderr = preview.stdout or "", preview.stderr or ""
        if preview.returncode != 0 and not stdout.strip():
            if "No files found" in stderr:
                return ToolResult(
                    success=True, content="No matches found for replacement."
                )
            if stderr.strip():
                return ToolResult(
                    success=False, content=f"ast-grep error: {stderr.strip()[:2000]}"
                )
            return ToolResult(
                success=True, content="No matches found for replacement."
            )
        truncated = None
        if len(stdout) >= mod.MAX_OUTPUT_BYTES:
            stdout = stdout[: mod.MAX_OUTPUT_BYTES]
            truncated = "max_output_bytes"
        matches = mod.parse_matches(stdout)
        if len(matches) > mod.MAX_MATCHES:
            truncated = truncated or "max_matches"
        if not matches:
            return ToolResult(
                success=True, content="No matches found for replacement."
            )
        if not dry_run:
            applied = subprocess.run(
                mod.build_args(pattern, lang, update_all=True, **common),
                capture_output=True,
                text=True,
                timeout=mod.TIMEOUT_SECONDS,
            )
            if applied.returncode != 0:
                detail = (applied.stderr or applied.stdout or "").strip()[:2000]
                return ToolResult(
                    success=False,
                    content=f"ast-grep error: {detail or 'replace failed'}",
                )
        return ToolResult(
            success=True, content=mod.format_replace(matches, dry_run, truncated)
        )
    except FileNotFoundError as e:
        return ToolResult(success=False, content=f"ast-grep not found: {e}")
    except TimeoutError as e:
        return ToolResult(success=False, content=f"ast-grep timeout: {e}")
    except Exception as e:  # never raise; answer every announced call
        name = type(e).__name__
        if name == "TimeoutExpired":
            return ToolResult(success=False, content=f"ast-grep timeout: {e}")
        return ToolResult(success=False, content=f"ast-grep failed: {e}")


def _load_council():
    """Load council helpers from council.py by path."""
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_council", HERE / "council.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


async def _council(**kwargs):
    import asyncio

    from novakit.llm import Done, Error, Message, ToolResult

    from nova.app.runtime import build_llm

    mod = _load_council()
    question = kwargs.get("question") or ""
    councillors = kwargs.get("councillors") or []
    if not question.strip() or not councillors:
        return ToolResult(
            success=False,
            content=(
                "council needs a question and at least one "
                "councillor (provider/model)"
            ),
        )

    async def _ask(spec: str) -> tuple[str, str]:
        parsed = mod.parse_councillor(spec)
        if parsed is None:
            return spec, f"ERROR: invalid councillor spec '{spec}' (want provider/model)"
        provider, model = parsed
        try:
            llm = build_llm(provider, model)
            resp = await llm.chat(
                [Message(role="user", content=question)], model=model, stream=False
            )
            if isinstance(resp, Done):
                return spec, resp.content
            if isinstance(resp, Error):
                return spec, f"ERROR: {resp.message or resp.content}"
            return spec, f"ERROR: unexpected response {type(resp).__name__}"
        except Exception as e:
            return spec, f"ERROR: {e}"

    outcomes = await asyncio.gather(
        *[_ask(spec) for spec in councillors], return_exceptions=True
    )
    results: list[tuple[str, str]] = []
    for spec, outcome in zip(councillors, outcomes):
        if isinstance(outcome, BaseException):
            results.append((spec, f"ERROR: {outcome}"))
        elif isinstance(outcome, tuple):
            results.append(outcome)
        else:
            results.append((spec, f"ERROR: {outcome}"))

    synth = kwargs.get("synthesizer") or councillors[0]
    parsed_synth = mod.parse_councillor(synth)
    if parsed_synth is None:
        return ToolResult(
            success=False,
            content=f"invalid synthesizer spec '{synth}' (want provider/model)",
        )
    try:
        synth_provider, synth_model = parsed_synth
        llm = build_llm(synth_provider, synth_model)
        resp = await llm.chat(
            [
                Message(
                    role="user",
                    content=mod.build_synthesis_prompt(question, results),
                )
            ],
            model=synth_model,
            stream=False,
        )
    except Exception as e:
        return ToolResult(success=False, content=f"council synthesis failed: {e}")
    if isinstance(resp, Error):
        return ToolResult(
            success=False,
            content=f"council synthesis failed: {resp.message or resp.content}",
        )
    if not isinstance(resp, Done):
        return ToolResult(
            success=False,
            content=f"council synthesis failed: unexpected {type(resp).__name__}",
        )
    return ToolResult(
        success=True, content=mod.format_council(question, results, resp.content)
    )


def load_agents(path: str | Path) -> list[dict]:
    """Read the AgentSpec roster from agents.json."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["agents"]


def _load_subagent_board():
    """Load subagent_board.py by path, following this package's other loaders."""
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_subagent_board", HERE / "subagent_board.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def register(ctx):
    # 1. Primary orchestrator + six specialist subagents.
    for spec in load_agents(HERE / "agents.json"):
        ctx.register_agent(
            AgentSpec(
                key=spec["key"],
                name=spec["name"],
                description=spec["description"],
                posture=spec["posture"],
                tools=spec.get("tools"),
                mode=spec.get("mode", "subagent"),
                identity_md=(HERE / "agents" / spec["key"] / "IDENTITY.md").read_text(
                    encoding="utf-8"
                ),
            )
        )
    # 3. Skills.
    for name in (
        "clonedeps",
        "codemap",
        "deepwork",
        "loop-engineering",
        "oh-my-nova-slim",
        "reflect",
        "simplify",
        "step-back",
        "verification-planning",
        "worktrees",
    ):
        ctx.register_skill(SkillSpec(name=name, source_dir=HERE / "skills" / name))
    # 7. Edit rescue hook: tolerate whitespace/indentation drift in oldString.
    ctx.register_hook(
        HookSpec(
            event="tool.before",
            match="edit",
            func=_rescue_edit,
            description="Rescue edit oldString whitespace/indentation drift",
        )
    )
    # 4. Parallel-lane dispatch tool (main agent only).
    _, lanes_schema, _ = _load_write_scope()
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
    # 5. AST-aware search/replace tools (main agent only; need external sg).
    mod = _load_ast_grep()
    ctx.register_tool(
        ToolSpec(
            name="ast_grep_search",
            description=(
                "Search code patterns across filesystem using AST-aware "
                "matching. Use meta-variables: $VAR (single node), $$$ "
                "(multiple nodes). Patterns must be complete AST nodes. "
                "Example: 'console.log($MSG)'."
            ),
            func=_ast_grep_search,
            params_schema=mod.SEARCH_SCHEMA,
            sub_agent_visible=True,
        )
    )
    ctx.register_tool(
        ToolSpec(
            name="ast_grep_replace",
            description=(
                "Replace code patterns across filesystem with AST-aware "
                "rewriting. Dry-run by default. Use meta-variables in "
                "rewrite to preserve matched content. Example: "
                "pattern='console.log($MSG)' rewrite='logger.info($MSG)'."
            ),
            func=_ast_grep_replace,
            params_schema=mod.REPLACE_SCHEMA,
            sub_agent_visible=True,
        )
    )
    # 6. Council multi-model deliberation tool (main agent only).
    council = _load_council()
    ctx.register_tool(
        ToolSpec(
            name="council",
            description=(
                "Ask several configured models the same question in parallel, "
                "each answering independently, then merge the answers into a "
                "structured council report with a consensus verdict "
                "(unanimous/majority/split); main agent only."
            ),
            func=_council,
            params_schema=council.COUNCIL_SCHEMA,
        )
    )
    board = _load_subagent_board()
    published: dict[str, str] = {}

    def subagent_board_route(request):
        """Serve the board summary and publish retained frames on change.

        GUI/TUI code panels subscribe to ``subagent-board-changed`` and
        refetch; a retained frame also seeds clients that connect later.
        Publishing only on payload change keeps identical polls silent.
        """
        payload = board.subagent_board(request)
        session_id = payload.get("session_id") or ""
        signature = json.dumps(payload.get("items"), sort_keys=True)
        if session_id and published.get(session_id) != signature:
            published[session_id] = signature
            ctx.publish_plugin(
                "subagent-board-changed",
                payload,
                session_id=session_id,
                retained=True,
            )
        return payload

    ctx.register_route("GET", "/subagent-board", subagent_board_route)
