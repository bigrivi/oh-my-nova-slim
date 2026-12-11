# Nova capability gaps (oh-my-nova-slim perspective)

> One format per item: gap name / Nova status quo (with verified file paths) /
> impact on this repo / suggested fix / current state.
> Every Nova path cited was checked with glob/grep before writing;
> anything not fully confirmable is marked "to be verified" — no invented APIs.

---

## Gap 1: Third-party plugin loading — COVERED by this repo's plugin shape + Nova v1 plugin loader

- **Nova status quo**: Nova v1 ships a plugin loader that scans
  `$NOVA_HOME/plugins/` for packages and exposes a registration context
  (`from nova.plugins.context import PluginContext, AgentSpec, SkillSpec,
  PromptSection`) with `register_agent / register_skill / register_prompt_section`.
- **Impact on this repo**: none remaining — this repo is now a plugin package:
  `plugin.toml` (name/version/enabled) + `plugin.py` (`def register(ctx)`)
  declares the orchestrator prompt section, the five specialists, and the two
  skills, and Nova calls it on load.
- **Current state**: install with `nova plugins install oh-my-nova-slim`
  (or `cp -r` manually), then restart Nova and open a new session.
  `nova plugins {list,remove,reload}` manage the installed plugin; `remove`
  also rolls back the seeded agent rows unless `--keep-db` is passed.

## Gap 2: No preset routing (model choice stays with the user) — PARTIAL

- **Nova status quo**: each agent's model comes only from DB rows and
  `nova/app/runtime.py:348` `resolve_route(settings, tiers)` (request > session >
  agent-DB-record precedence); the word `preset` appears nowhere in that file
  (grep-confirmed); `registry_cache_key` (`:374`) has no preset dimension either.
- **Impact on this repo**: `agents.json` carries no model field on purpose —
  Nova would not consume it. The model is left for the user to set when
  selecting an agent, with verbal tier guidance per role (explorer lightweight /
  oracle strong-reasoning / fixer strong-code).
- **Suggested fix**: Nova adds an `orchestration.presets` config section
  (each preset a model + variant snapshot, mirroring the upstream preset shape)
  and includes the preset in `registry_cache_key`.
- **Current state**: partial — plugin shape is ready to carry a model field once
  Nova adds presets; until then the user picks the model.

## Gap 3: No hard nested-dispatch interception — AS BEFORE

- **Nova status quo**: only two enforcement layers — the posture/tools allowlist
  in `nova/agent/posture.py` (`resolve_allowed_tools`; a non-empty DB
  `agents.tools` JSON is authoritative) and the `SPAWN_DEPTH` recursion ceiling
  (`nova/agent/spawn.py:3-5`, re-exported from `novakit.agent.spawn`;
  over-limit refusals in `nova/tools/delegate.py:67-75`).
  There is no "strip dispatch tools from every sub-agent" hard block.
- **Impact on this repo**: fixer/designer must-not-nest-dispatch rests on
  posture + "they are simply not given the `delegate_to_agent` tool" —
  a soft constraint, not a runtime guarantee. (The plugin sets `tools = null`
  for every agent, so enforcement falls back to posture alone.)
- **Suggested fix**: on the Nova side, `ToolsetBuilder` strips dispatch tools
  (`delegate_to_agent` et al — full list to be verified) from all sub-agents,
  decoupled from posture.
- **Current state**: unchanged — seed IDENTITY files state the off-limits
  explicitly; unbounded recursion still has the `SPAWN_DEPTH` backstop.

## Gap 4: Roster frozen per session (no live agent reload) — PARTIAL

- **Nova status quo**: skills have dual-directory discovery
  (`nova/skills/service.py:23` `skills_dir` + `fallback_dir`, `scan_skills`
  with on-demand loading); but the prompt roster, assembled via
  `child_agent_records` (`nova/agent/hierarchy.py:44`, wired in
  `nova/agent/assembly.py:131` into the builder), is cached frozen per session
  (`nova/agent/messaging.py:80-89` remembers the whole system prompt through
  `prompt_key` in `nova/prompt/session_cache.py`).
- **Impact on this repo**: the plugin loader covers discovery (copy the package
  into `$NOVA_HOME/plugins/` and reload), but already-open sessions never see
  new agents or prompt sections — a fresh session is still required.
- **Suggested fix**: Nova ships a `reload-agents` command that invalidates and
  rebuilds the frozen roster for live sessions.
- **Current state**: partial — discovery solved, live reload still missing;
  both the README and the install flow say "open a new session".

## Gap 5: Parallel-lane orchestration — COVERED by this plugin's delegate_lanes tool

- **Nova status quo**: the host still provides only single-task delegation via
  `delegate_to_agent` (`nova/tools/delegate.py:55` — background submit through
  `BackgroundTaskManager`, isolated child sessions via
  `SessionManager.create_child_session` (`nova/session/manager.py:69`),
  auto-wake delivery back to the parent); `nova/tasks/executors/` holds only
  `code_run / subagent / scheduled / shell` (glob-confirmed) — no
  `orchestration.py`, no lane concept (grep for `lane|orchestration` there
  returns zero hits). Lane orchestration therefore lives in this plugin, and
  it requires a Nova build with P2 `ctx.register_tool` support.
- **Impact on this repo**: the orchestrator's "parallel lanes" are dispatched
  through the bundled `plugin__oh-my-nova-slim__delegate_lanes` tool: one call
  declares several lanes (per-lane write-scope declarations + exclusivity
  precheck with zero dispatch on overlap + independent background submit per
  lane). Failed lanes still resume via single `delegate_to_agent` calls to the
  same sub-session.
- **Suggested fix**: no host change strictly required now; a future
  `nova/tasks/executors/orchestration.py` could move the lane concept into the
  host.
- **Current state**: covered by this plugin — `write_scope.py`
  (`find_write_conflict` + `LANES_SCHEMA`) plus the `delegate_lanes` tool
  registered in `plugin.py`; `orchestration.md` step 2 prefers it over issuing
  multiple `delegate_to_agent` calls in the same turn; `todo_write` tracks
  each lane's progress.

## Gap 6: No loop guard (repeated identical tool calls are never intercepted) — AS BEFORE

- **Nova status quo**: repo-wide grep for `loop_guard|LoopGuard` under `nova/`
  returns zero hits; nothing on the Nova side stops repeated identical tool
  calls (upstream Slim has "warn 3 times, block 5 times").
  The ToolInvoker delivery-pairing guarantee (every announced call gets a
  result/error/refusal — see the Stream protocol section of Nova's `AGENTS.md`;
  `novakit.agent.tool_invoker` is implemented in the external novakit package —
  the claim that `nova/agent/tool_invoker.py` is a re-export comes from
  `.slim/.../phase3-structure.md:22`, exact line numbers to be verified) is
  about "calls terminate", not "repeated calls should stop".
- **Impact on this repo**: if the orchestrator or a sub-agent gets stuck
  repeating a call (e.g. re-reading the same file), only prompt discipline
  stands in the way — no circuit breaker.
- **Suggested fix**: add guidance at the ToolInvoker layer: after N consecutive
  identical tool + identical args calls, warn first, then block and demand a
  lane change or an escalated stop (mirroring upstream's warn-3/block-5).
- **Current state**: unchanged — the orchestrator prompt demands per-lane acceptance
  criteria + a single final check, leaving little room for "aimless retries";
  no runtime mechanism yet.

## Gap 8: AST structural search — COVERED by this plugin (external sg)

- **Nova status quo**: no AST-aware search/rewrite tool ships with the host.
- **Impact on this repo**: structural queries (`$VAR`/ellipsis
  meta-variables) go through the bundled `plugin__oh-my-nova-slim__ast_grep_search`
  and `plugin__oh-my-nova-slim__ast_grep_replace` tools, which shell out to the
  external `sg` binary (dry-run by default; `--update-all` only on
  `dryRun=false`).
- **Current state**: covered when `sg` is installed; without it both tools fail
  fast with install instructions.

## Gap 7: No council mandatory-output validation (later, out of scope)

- **Nova status quo**: repo-wide grep for `council` (case-insensitive) under
  `nova/` returns zero hits — no multi-agent deliberation or mandatory output
  validation exists; output shape is enforced by prompt constraints only.
- **Impact on this repo**: the specialists' "output evidence format" sections
  are conventions, not checks; drift is only caught when the orchestrator
  re-reads artifacts.
- **Suggested fix**: deferred: add lightweight schema validation at reconcile
  time (bounce a lane back to the same sub-session when evidence sections are
  missing). Not in this round.
- **Current state**: `tests/test_plugin_package.py` checks static consistency
  only (file presence, posture, keywords); runtime format drift is covered by
  the orchestrator re-reading artifacts. Council multi-model deliberation is
  provided by this plugin's `council` tool.
