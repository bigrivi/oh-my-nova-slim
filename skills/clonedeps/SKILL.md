---
name: clonedeps
description: Clone small dependency source repos into an ignored local workspace so lanes can inspect library internals. Use when debugging SDK/framework source; not for ordinary API docs questions.
---

# clonedeps

Clone a small set of dependency source repos into an ignored local workspace
so lanes can inspect library internals. Use when debugging framework/SDK
behavior from source, or when the user asks to inspect dependency internals.
Never for ordinary API or docs questions — plain `read`/`grep` on the
installed package, or an `explorer` recon lane, is enough there.

## Flow

1. **Reuse existing clones first**: check the manifest
   (`clonedeps.json` beside the repos dir, if a previous run left one) and
   whether each listed path still exists. Reuse what satisfies the task;
   only plan new clones for what is missing or stale.
2. **Plan small via recon**: dispatch one `explorer` lane
   (`delegate_to_agent`) to read the current repo (purpose, architecture,
   integration points) and recommend at most 3 strong repos whose source
   would beat docs — each with name, URL, suggested ref, why the source
   helps, and caveats. Skip tiny utilities, transitive deps, and dev-only
   tools unless directly relevant. If nothing clearly needs cloning, stop
   and say so. (If Nova provides a dedicated research agent beyond the
   roster, it may take this lane; otherwise `explorer` is the fallback.)
3. **Verify and confirm**: check refs with `shell`
   (`git ls-remote <url> <ref>`), prefer pinned tags or SHAs, accept only
   HTTPS repo URLs (reject `file://`, SSH, local paths, credential-bearing
   or private URLs unless the user explicitly approves). Present dependency,
   URL, ref, reason, and caveats, and confirm before cloning over the
   network unless the user already asked to clone immediately.
4. **Clone into an ignored workspace**: create one folder per source repo
   under a single ignored directory (e.g. `clonedeps/repos/<owner>__<name>/`,
   added to `.gitignore` in a marked block; if Nova provides a managed
   scratch/state dir, prefer it, otherwise a repo-local ignored dir).
   Derive the folder from owner/repo name, clone without submodules,
   prefer shallow fetch, never run install/build/test scripts from clones.
5. **Record and register**: write the manifest (`clonedeps.json`: name,
   resolved version, URL, ref, path, one-line reason) for the successful
   clones only, and note the clone paths in the repo root `AGENTS.md` (one
   line per repo: path, ref, why useful) so future lanes find them. Clones
   are read-only — lanes never edit them.

## Forbidden

- Dependency dumps: cloning more than a handful of repos, or anything docs
   answer faster than source.
- Cloning before verifying the ref and getting user confirmation.
- Committing cloned sources: only the small manifest is committable, never
   the repos dir.
- Editing cloned dependency sources as part of the task.
