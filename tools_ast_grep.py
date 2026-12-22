"""AST-aware search/replace helpers wrapping the external ``sg`` CLI (stdlib only).

Kept dependency-free so the slim repo's test suite can exercise it without
Nova or novakit installed. The Nova-facing tool functions live in plugin.py
and load this module by path (see ``_load_ast_grep`` there).
"""

from __future__ import annotations

import json
import shutil

CLI_LANGUAGES: tuple[str, ...] = (
    "bash",
    "c",
    "cpp",
    "csharp",
    "css",
    "elixir",
    "go",
    "haskell",
    "html",
    "java",
    "javascript",
    "json",
    "kotlin",
    "lua",
    "nix",
    "php",
    "python",
    "ruby",
    "rust",
    "scala",
    "solidity",
    "swift",
    "typescript",
    "tsx",
    "yaml",
)

MAX_MATCHES = 500
MAX_OUTPUT_BYTES = 1 * 1024 * 1024
TIMEOUT_SECONDS = 60

SEARCH_SCHEMA = {
    "type": "object",
    "properties": {
        "pattern": {
            "type": "string",
            "description": "AST pattern with meta-variables ($VAR, $$$).",
        },
        "lang": {"type": "string", "description": "Target language."},
        "paths": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Paths to search (default: ['.'])",
        },
        "globs": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Include/exclude globs (prefix ! to exclude)",
        },
        "context": {
            "type": "number",
            "description": "Context lines around match",
        },
    },
    "required": ["pattern", "lang"],
}

REPLACE_SCHEMA = {
    "type": "object",
    "properties": {
        "pattern": {"type": "string", "description": "AST pattern to match"},
        "rewrite": {
            "type": "string",
            "description": "Replacement pattern (can use $VAR from pattern)",
        },
        "lang": {"type": "string", "description": "Target language."},
        "paths": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Paths to search",
        },
        "globs": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Include/exclude globs",
        },
        "dryRun": {
            "type": "boolean",
            "description": "Preview changes without applying (default: true)",
        },
    },
    "required": ["pattern", "rewrite", "lang"],
}


def find_sg() -> str | None:
    """Return the resolved ``sg``/``ast-grep`` binary path, or None.

    Returns:
        Binary path when found on PATH, else None.
    """
    return shutil.which("sg") or shutil.which("ast-grep")


def build_args(
    pattern: str,
    lang: str,
    rewrite: str | None = None,
    context: int = 0,
    globs: list[str] | None = None,
    paths: list[str] | None = None,
    replace: bool = False,
    update_all: bool = False,
    sg: str = "sg",
) -> list[str]:
    """Build the ``sg run`` argv for a search or rewrite.

    Args:
        pattern: AST pattern with meta-variables.
        lang: Target language identifier.
        rewrite: Replacement pattern (replace mode only).
        context: Context lines around each match (search only).
        globs: Include/exclude globs passed as repeated ``--globs``.
        paths: Paths to search; defaults to ``["."]``.
        replace: When True, add ``-r <rewrite>``.
        update_all: When True with replace, add ``--update-all``.
        sg: Binary path or name (first argv element).

    Returns:
        Argv list ready for ``subprocess.run``.
    """
    args = [sg, "run", "-p", pattern, "--lang", lang]
    # --json conflicts with --update-all (ast-grep applies nothing when both
    # are given), so an applying replace runs without the JSON flag.
    if not (replace and update_all):
        args.append("--json=compact")
    if replace and rewrite is not None:
        args += ["-r", rewrite]
        if update_all:
            args.append("--update-all")
    if context and context > 0:
        args += ["-C", str(context)]
    for glob in globs or []:
        args += ["--globs", glob]
    args += paths if paths else ["."]
    return args


def parse_matches(stdout: str) -> list[dict]:
    """Parse ``--json=compact`` stdout into a match list.

    Args:
        stdout: Raw stdout text from ``sg run --json=compact``.

    Returns:
        List of match dicts; [] for empty or non-JSON output.
    """
    text = stdout.strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return []
    if isinstance(data, list):
        return [m for m in data if isinstance(m, dict)]
    if isinstance(data, dict):
        nested = data.get("matches")
        if isinstance(nested, list):
            return [m for m in nested if isinstance(m, dict)]
    return []


def _start_line(match: dict) -> int:
    try:
        return int(match["range"]["start"]["line"]) + 1
    except (KeyError, TypeError, ValueError):
        return 1


def _one_line(text: str) -> str:
    return str(text).replace("\n", "\\n")


def format_search(matches: list[dict], truncated: str | None = None) -> str:
    """Format search matches grouped by file with a summary line.

    Args:
        matches: Full match list (sliced to MAX_MATCHES internally).
        truncated: Optional truncation reason override.

    Returns:
        Human-readable result text.
    """
    if not matches:
        return "No matches found."
    reason = truncated or (None if len(matches) <= MAX_MATCHES else "max_matches")
    shown = matches[:MAX_MATCHES]
    by_file: dict[str, list[dict]] = {}
    for match in shown:
        by_file.setdefault(str(match.get("file", "?")), []).append(match)
    lines: list[str] = []
    for path, grouped in by_file.items():
        lines.append(f"\n{path}:")
        for match in grouped:
            text = str(match.get("text", ""))
            if len(text) > 100:
                text = text[:100] + "..."
            lines.append(f"  {_start_line(match)}: {_one_line(text)}")
    summary = f"Found {len(matches)} matches in {len(by_file)} files"
    if reason:
        lines.append(f"\n{summary} (output truncated: {reason})")
    else:
        lines.append(f"\n{summary}")
    return "\n".join(lines)


def format_replace(
    matches: list[dict], dry_run: bool, truncated: str | None = None
) -> str:
    """Format replace matches grouped by file with a mode-tagged summary.

    Args:
        matches: Full match list (sliced to MAX_MATCHES internally).
        dry_run: True for preview mode, False for applied mode.
        truncated: Optional truncation reason override.

    Returns:
        Human-readable result text.
    """
    if not matches:
        return "No matches found for replacement."
    reason = truncated or (None if len(matches) <= MAX_MATCHES else "max_matches")
    shown = matches[:MAX_MATCHES]
    mode = "[DRY RUN]" if dry_run else "[APPLIED]"
    by_file: dict[str, list[dict]] = {}
    for match in shown:
        by_file.setdefault(str(match.get("file", "?")), []).append(match)
    lines: list[str] = []
    for path, grouped in by_file.items():
        lines.append(f"\n{path}:")
        for match in grouped:
            original = str(match.get("text", ""))
            if len(original) > 60:
                original = original[:60] + "..."
            replacement = match.get("replacement")
            if not isinstance(replacement, str):
                replacement = "[no replacement]"
            elif len(replacement) > 60:
                replacement = replacement[:60] + "..."
            lines.append(
                f'  {_start_line(match)}: "{_one_line(original)}"'
                f' -> "{_one_line(replacement)}"'
            )
    summary = f"{mode} {len(matches)} replacements in {len(by_file)} files"
    lines.append(f"\n{summary}")
    if reason:
        lines.append(f"(output truncated: {reason})")
    if dry_run:
        lines.append("\nTo apply changes, run with dryRun=false")
    return "\n".join(lines)


def get_empty_result_hint(pattern: str, lang: str) -> str | None:
    """Suggest a fixed pattern for common empty-result mistakes.

    Args:
        pattern: The pattern that produced no matches.
        lang: Target language identifier.

    Returns:
        Hint text, or None when no known mistake applies.
    """
    src = pattern.strip()
    if lang == "python":
        if src.startswith("class ") and src.endswith(":"):
            return f'Hint: Remove trailing colon. Try: "{src[:-1]}"'
        if (src.startswith("def ") or src.startswith("async def ")) and src.endswith(
            ":"
        ):
            return f'Hint: Remove trailing colon. Try: "{src[:-1]}"'
    if lang in ("javascript", "typescript", "tsx"):
        import re

        if re.match(r"^(export\s+)?(async\s+)?function\s+\$[A-Z_]+\s*$", src, re.I):
            return 'Hint: Function patterns need params and body. Try "function $NAME($$$) { $$$ }"'
    return None
