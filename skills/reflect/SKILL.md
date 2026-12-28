---
name: reflect
description: Review recent work for repeated workflow patterns and propose the smallest reusable skill, agent, prompt rule, config or playbook change.
---

# reflect

Review recent work, find repeated workflow patterns, and suggest the smallest
reusable improvement: a prompt rule, a skill, a custom agent, a profile/config
change, a project playbook, or no change at all.

Use when the user asks to learn from past sessions, improve recurring
workflows, or decide what should become reusable agent instructions. Do not use
it for ordinary implementation, one-off debugging, or speculative agent
creation without evidence.

## Evidence sources (in order)

1. The current conversation and explicit user instructions.
2. Project guidance and notes: `AGENTS.md`, `.nova/`, codemaps, plan notes.
3. Existing assets: `list_skills` / `load_skill`, the seeded agent identities
   under `$NOVA_HOME/agents/<key>/IDENTITY.md`, and the plugin roster
   (`$NOVA_HOME/plugins/oh-my-nova-slim/agents.json`).
4. Recent sessions: the `session_search` tool, or the `sessions` / `messages`
   tables in `$NOVA_HOME/nova.db` (read-only; use `shell` with `sqlite3` or
   `python3`). Never inspect unrelated personal files, credentials, or private
   messages.
5. External docs only when a proposed workflow depends on a third-party tool
   whose behavior needs confirmation.

## Workflow

1. **Inventory**: list existing skills, agents, prompts, profiles and project
   playbooks before proposing anything new. If an asset already covers the
   candidate, suggest extending it instead of duplicating it.
2. **Find repeats**: look for the same command sequence, the same review/setup/
   debug ritual, the same re-explained project rule, or repeated failures from
   a missing instruction or permission boundary. Strong candidates usually
   appear at least twice and have stable inputs, a clear output, and a clear
   stop condition.
3. **Score**: frequency, cost (time/context/tokens), risk, stability, and
   whether an existing asset already covers it.
4. **Choose the smallest useful form**: prompt/identity rule -> skill ->
   custom agent -> profile/config change -> project playbook -> skip. Avoid
   creating an agent when a rule or skill is enough.
5. **Propose before changing**: present a concise proposal and ask before
   editing prompts, identities, skills, agents, profiles or plugin files.
   Prefer narrow, append-only edits that preserve user settings.

## Output format

```text
Findings
- <workflow>: evidence, frequency/confidence, recommended form.

Recommended changes
- <asset/config/doc>: one-line purpose and why this is the smallest useful form.

Skipped
- <candidate>: why not worth packaging now.

Needs more evidence
- <candidate>: what would make it actionable.
```

If nothing qualifies, say: "No strong repeated workflow found. I would not add
or change any reusable assets yet."

## Guardrails

- Do not manufacture assets to justify the workflow; "create nothing" is a
  valid result.
- Do not create overlapping skills or agents; check the roster first.
- Do not silently change global config, prompts, permissions, or plugin files.
- Do not overfit to a single session unless the user explicitly asks for that
  reusable workflow.
- Do not use private or sensitive material as examples in generated assets.
- After changing an agent identity, skill or prompt, tell the user to **open a
  new session** (Nova freezes the prompt roster per session); after changing a
  plugin manifest or `tui.json`, a TUI restart (or `nova plugins reload` for
  backend plugins) may also be needed.
