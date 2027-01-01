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
  declares the primary orchestrator, the six specialist subagents, and the ten
  skills, and Nova calls it on load.
- **Current state**: install with `nova plugins install oh-my-nova-slim`
  (or `cp -r` manually), then restart Nova and open a new session.
  `nova plugins {list,remove,reload}` manage the installed plugin; `remove`
  also rolls back the seeded agent definition files unless `--keep-agents`
  (`--keep-db` alias) is passed.

## Gap 2: Preset / profile routing — COVERED by Nova orchestration profiles

- **Nova status quo**: Nova resolves models through
  `orchestration_profiles` (`nova/settings/settings.py:178`, parser at
  `nova/settings/parsers.py:599`, routing in `nova/app/runtime.py:390`
  `profile_route`), with `nova profiles list/use` CLI management and
  per-agent wildcard/override routes plus `@effort`. Route precedence is
  request > session > active profile > agent definition.
- **Impact on this repo**: `agents.json` still carries no model field on
  purpose — routing belongs in `~/.nova/config.json` profiles rather than
  the plugin package. The verbal tier guidance per role (explorer lightweight
  / oracle strong-reasoning / fixer strong-code) remains useful when a user
  picks models manually or builds a profile.
- **Current state**: covered by Nova host configuration; no plugin change
  needed. Set a profile (for example `{"*": "provider/model"}`) and activate
  it with `nova profiles use <name>`.

## Gap 3: Hard nested-dispatch interception — COVERED by Nova ToolsetBuilder

- **Nova status quo**: `ToolsetBuilder` strips dispatch tools from every
  sub-agent (`nova/agent/toolset.py:48` `_DISPATCH_TOOL_NAMES`, enforced at
  registration in `:346`), in addition to the posture/tools allowlist
  (`nova/agent/posture.py`) and the `SPAWN_DEPTH` recursion ceiling
  (`nova/agent/spawn.py`, re-exported from `novakit.agent.spawn`; over-limit
  refusals in `nova/tools/delegate.py`).
- **Impact on this repo**: fixer/designer must-not-nest-dispatch is enforced
  by the host toolset, not only prompt discipline; `agents.json` keeps
  `tools: null` so posture governs the rest.
- **Current state**: covered by the Nova host; the plugin identities still
  state the off-limits explicitly and `SPAWN_DEPTH` remains the backstop.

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
  registered in `plugin.py`; `agents/orchestrator/IDENTITY.md` step 2 prefers it over issuing
  multiple `delegate_to_agent` calls in the same turn; `todo_write` tracks
  each lane's progress.

## Gap 6: Loop guard — COVERED by novakit ToolGuardrails

- **Nova status quo**: `ToolGuardrails` from novakit
  (`novakit/agent/tool_guardrails.py`) is wired in `nova/agent/assembly.py:261`
  with repeated-call and repeated-failure limits (`max_same_call=5`,
  `max_same_failure=3`, `max_no_write_reads=10`) plus the host's declared
  read-only tool names. A halted repeated call returns a "repeating the same
  action" failure to the model; the ToolInvoker pairing rule still ensures
  every announced call gets a terminal answer.
- **Impact on this repo**: the orchestrator prompt's acceptance criteria and
  final check remain the first defense; a stuck agent that repeats identical
  calls is now stopped at the host layer as well.
- **Current state**: covered by the Nova host / novakit; no plugin-side loop
  guard needed. (Upstream Slim's warn-3/block-5 is approximated by
  ToolGuardrails' halt threshold.)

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
