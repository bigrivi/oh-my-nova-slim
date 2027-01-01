# oh-my-nova-slim

A Nova plugin (the Nova counterpart of
[oh-my-opencode-slim](https://github.com/alvinunreal/oh-my-opencode-slim)):
an orchestrator primary-agent playbook + six specialist sub-agent identities
+ ten reusable skills, registered through the Nova v1 plugin loader.

Nothing in the Nova repo is touched — this directory is the plugin package;
installing it only copies this directory into the `$NOVA_HOME` plugin tree.

## What it registers

- **orchestrator** (`agents/orchestrator/IDENTITY.md`, `mode = primary`):
  a separate primary agent seeded alongside Nova's own `main` (which is never
  modified). Its identity is the orchestration playbook — Role / Workflow /
  Communication — enforcing the six iron laws: parallel lanes with mutually
  exclusive write domains, self-contained briefs (pass `path:line`, never paste
  full files), resume the same sub-session on failure, summary != evidence
  (always re-read artifacts), a single final check after reconcile, user words
  verbatim. Pick the Orchestrator agent in Nova to use it.
- **specialist sub-agents** (`agents.json` + `agents/<key>/IDENTITY.md`):
  explorer (read-only recon) / oracle (read-only architecture advice) /
  librarian (read-only external docs & web research) / fixer (the only code
  writer) / designer (UI) / observer (visual, read-only).
  Each agent's behavior comes from its `IDENTITY.md`, its tool boundary from
  `posture` (`read_only` roles get Nova's read-only toolset automatically;
  `full` roles get the full set). Sub-agents are declared in the primary
  agent's prompt/roster; there are no parent links.
- **skills** (`skills/`): `clonedeps` (clone dependency sources for inspection),
  `codemap` (hierarchical repo maps + root atlas), `deepwork` (multi-pass
  progress + reconcile per pass), `loop-engineering` (design and monitor Nova
  `/loop` sessions with clear stop conditions), `oh-my-nova-slim` (configure
  and tune this plugin), `reflect` (turn repeated workflow friction into
  reusable assets), `simplify` (behavior-preserving cleanup), `step-back`
  (re-derive approach from principles when stuck), `verification-planning`
  (define evidence paths before starting work), `worktrees` (git worktree
  isolation for parallel/risky lanes).
- **delegate_lanes tool** (`write_scope.py` + `plugin.py`): one call declares
  several lanes (per-lane target/task/write_scope); the tool rejects the whole
  batch with zero dispatch when two write scopes overlap, then submits each
  lane as an independent background sub-agent task. Main agent only; requires
  a Nova build with P2 `ctx.register_tool` support.
- **ast_grep_search / ast_grep_replace tools** (`tools_ast_grep.py` +
  `plugin.py`): AST-aware structural search and rewrite backed by the external
  `sg` (`ast-grep`) CLI; `replace` defaults to dry-run, only `dryRun=false`
  passes `--update-all`. The binary is an optional dependency — when `sg` is
  missing both tools fail fast with install instructions instead of running.
- **edit rescue hook** (`edit_rescue.py` + `plugin.py`): a `tool.before` hook on
  `edit` that tolerates whitespace/indentation drift in `oldString` — when the
  exact match fails but one unique candidate matches ignoring trailing
  whitespace or indentation, it rewrites `oldString` to the exact file text so
  the edit succeeds. Ambiguous matches are left for the edit tool to report.
- **council tool** (`council.py` + `plugin.py`): asks several configured
  models the same question in parallel, each answering independently, then
  merges the answers into a structured report with a consensus verdict
  (`unanimous`/`majority`/`split`). Main agent only; needs multiple
  providers/models configured.

Model choice is intentionally absent from `agents.json`: Nova routes through
`orchestration_profiles` in `~/.nova/config.json` (`nova profiles list/use`),
so profile entries pick models per agent key; per-agent model/provider/effort
can also be edited directly in each agent's `IDENTITY.md` frontmatter (catalog
fingerprint picks it up on the next turn; an IDENTITY edit also rebuilds that
session's prompt and its newer model route overrides the session pin). The verbal
tier guidance below still helps when picking a model manually (explorer
lightweight / oracle strong-reasoning / fixer strong-code). See
[docs/nova-gaps.md](docs/nova-gaps.md).

## Install

Requirements: a Nova build with the v1 plugin loader plus P2 `ctx.register_tool`
support (needed for the bundled `delegate_lanes` tool). No third-party
dependencies; the package itself is static files only. The `ast_grep_*` tools
additionally need the external `sg` binary (`brew install ast-grep` or
`cargo install ast-grep --locked`); without it they fail fast with install
instructions.

```bash
# Preferred: the Nova CLI copies the directory into $NOVA_HOME/plugins/
nova plugins install oh-my-nova-slim

# Manual equivalent
cp -r oh-my-nova-slim "$NOVA_HOME/plugins/"
```

Then restart Nova (or trigger a plugin reload), and **open a new session**:
the prompt roster is frozen per session, so the orchestrator section and the
agent roster only take effect in sessions started after install.

To upgrade, re-run `nova plugins install oh-my-nova-slim --force`. To uninstall,
`nova plugins remove oh-my-nova-slim` (add `--keep-agents` to keep the seeded
agent definitions; `--keep-db` is an alias). `nova plugins list` shows what is
installed.

## Directory tour

```text
oh-my-nova-slim/
  plugin.toml                  Plugin manifest (name/version/enabled)
  plugin.py                    The only code entry point: def register(ctx)
  write_scope.py               Write-scope overlap check + LANES_SCHEMA (stdlib only)
  tools_ast_grep.py            sg/ast-grep CLI wrapper: argv builder, JSON parser,
                                 result formatters, SEARCH/REPLACE_SCHEMA (stdlib only)
  council.py                 Multi-model deliberation helpers + COUNCIL_SCHEMA
                                 (stdlib only)
  agents.json                  Seven agent declarations (primary orchestrator + six subagents)
  edit_rescue.py               Whitespace/indentation rescue for edit oldString (stdlib only)
  agents/<key>/IDENTITY.md     Seed identities: orchestrator playbook + specialist duty/trigger/evidence
  skills/*/SKILL.md            clonedeps, codemap, deepwork, loop-engineering,
                                 oh-my-nova-slim, reflect, simplify, step-back,
                                 verification-planning, worktrees
  tests/test_plugin_package.py Static consistency tests (stdlib + pytest)
  docs/nova-gaps.md            Capability gaps Nova still needs (status/impact/fix/workaround)
```

## Verify

```bash
uv run --with pytest pytest -q  # or: python3 -m pytest -q, with pytest available
```
