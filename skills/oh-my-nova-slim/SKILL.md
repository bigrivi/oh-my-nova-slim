---
name: oh-my-nova-slim
description: Configure and tune oh-my-nova-slim: models and profiles, agent identities, skills, hooks, tools, and TUI options; turn recurring friction into safe config changes.
---

# oh-my-nova-slim

Configure and tune the oh-my-nova-slim plugin for the current user: models and
profiles, agent identities, skills, hooks, tools, and TUI options.

Use when the user asks how to configure or change oh-my-nova-slim, switch
models per role, adjust agent behavior, add/remove skills, or turn recurring
friction into a safe config change.

## Where things live

| Path | Purpose |
|---|---|
| `$NOVA_HOME/plugins/oh-my-nova-slim/` | Installed plugin package (`plugin.toml`, `plugin.py`, `agents.json`, `agents/`, `skills/`, helper modules) |
| `$NOVA_HOME/config.json` | Nova core config: `providers`, `orchestration_profiles`, `disabled_plugins`, `plugin_settings.<plugin>`, `mcp_servers` |
| `$NOVA_HOME/.plugin-secrets.json` | Sensitive plugin settings (`{plugin: {key: value}}`, 0600) |
| `$NOVA_HOME/agents/<key>/IDENTITY.md` | Seeded agent identity — `orchestrator` (primary) and six specialists (editable; seeded only when missing) |
| `$NOVA_HOME/skills/` | User skills (merged with plugin skills) |
| `$NOVA_HOME/tui.json` | TUI plugins (for example the logo-pulse plugin) |
| `$NOVA_HOME/nova.db` | Agents, sessions, messages, plan steps |

## Tuning models per role

Models are chosen by Nova's routing: request > session > active profile >
agent DB record > default provider. Use orchestration profiles to set a model
tier for the whole roster:

```json
{
  "orchestration_profiles": {
    "active": "work",
    "extends": {"work": "base"},
    "profiles": {
      "base": {"*": "magpie/workbuddy/deepseek-v4.1-flash"},
      "work": {"fixer": "magpie/workbuddy/deepseek-v4.1-flash@high"}
    }
  }
}
```

- `"*"` is the wildcard; a specific agent key overrides it.
- `@effort` sets the reasoning effort (validated against the model; unsupported
  levels are dropped).
- `extends` inherits another profile's routes (child overrides parent; cycles
  fall back to the profile's own routes).
- CLI: `nova profiles list` / `nova profiles use <name>`.

## Tuning agent behavior

- Edit `$NOVA_HOME/agents/<key>/IDENTITY.md` for an agent's duties, triggers,
  off-limits rules, output format, or route (`model` / `provider` /
  `reasoning_effort` frontmatter); catalog fingerprint detection takes effect
  on the next turn, and an IDENTITY edit rebuilds that session's prompt.
- `posture` (in `agents.json`/agent DB) controls the tool boundary:
  `read_only` gets Nova's read-only toolset; `full` gets the full set. Sub-agents
  never receive dispatch tools (`delegate_to_agent` / `message_subagent`).
- Sub-agents are declared in the main agent's prompt/roster (no parent links),
  so the orchestrator can delegate to them and see them in the roster.
- `agents/orchestrator/IDENTITY.md` is the orchestrator playbook (lane rules,
  six iron laws, plan protocol, worktrees); the six specialists live under
  `agents/<key>/IDENTITY.md`. The orchestrator is a separate `primary` agent —
  Nova's own `main` agent is not modified. Edit the plugin copy or append a
  project rule; the next turn picks up changes.

## Skills, hooks and tools

- Skills: `skills/<name>/SKILL.md`; register a new skill in `plugin.py`'s
  `register_skill` list (plugin reload/new session needed). Plugin skills are
  merged with `$NOVA_HOME/skills/`; the main directory wins on a name clash.
- Hooks: `plugin.py` registers `HookSpec`s via `ctx.register_hook` (for example
  the `tool.before` edit rescue hook). `match` is an fnmatch glob over tool
  names; before hooks can rewrite args or deny, after hooks rewrite content.
- Tools: `delegate_lanes` (batch + write-scope precheck, main only),
  `ast_grep_search/replace` (needs external `ast-grep`/`sg`; fail-fast if
  missing; visible to full sub-agents), `council` (multi-model synthesis).
- Options: `plugin.toml [settings]` defaults, overridden by config
  `plugin_settings.oh-my-nova-slim`, with sensitive keys only from
  `$NOVA_HOME/.plugin-secrets.json`.

## Plugin lifecycle and limits

- Install/upgrade: `nova plugins install <path> --consent` (consent is required
  when adding tools/hooks/permission flags); `--force` upgrades.
- Disable/enable: `nova plugins disable|enable oh-my-nova-slim [--scope user|project]`
  (`<workspace>/.nova/plugins.json` overrides the user list when it has the
  `disabled_plugins` key).
- `nova plugins reload` verifies the plugin loads; a running server still needs
  a restart. Prompt changes take effect in a new session.
- Nova plugin limits: no `register_executor`, no rewriting built-in tools
  (hooks can rewrite args/content), plugin tools are main-agent-only unless
  `sub_agent_visible=True`, no sandbox/marketplace.

## Guardrails

- Ask before changing global config, profiles, prompts or permissions.
- Prefer the smallest change: a profile entry or an identity note before a new
  skill or agent.
- Keep secrets in `$NOVA_HOME/.plugin-secrets.json`, never in `config.json` or
  committed files.
- After plugin or config changes, remind the user to open a new session (and
  restart the TUI if `tui.json` changed).
