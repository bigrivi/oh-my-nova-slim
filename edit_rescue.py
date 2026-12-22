"""Whitespace/indentation rescue for an `edit` call's oldString (stdlib only).

Kept dependency-free so the slim test suite can exercise it without Nova. The
Nova-facing hook lives in plugin.py and loads this module by path.
"""

from __future__ import annotations


def _rstrip_cmp(file_line: str, old_line: str) -> bool:
    return file_line.rstrip("\r\n").rstrip() == old_line.rstrip()


def _strip_cmp(file_line: str, old_line: str) -> bool:
    return file_line.strip() == old_line.strip()


def rescue_old_string(content: str, old_string: str) -> str | None:
    """Return the exact substring in *content* that *old_string* meant, or None.

    Returns None when *old_string* already matches exactly, when no unique
    candidate exists, or when several candidates make the rescue ambiguous.

    Args:
        content: Current file text.
        old_string: The exact-match string the edit tool was called with.

    Returns:
        An exact substring of *content* that should replace ``old_string`` in
        the edit arguments, or None when no safe rescue is possible.
    """
    if not old_string or old_string in content:
        return None

    old_lines = old_string.splitlines()
    content_lines = content.splitlines(keepends=True)
    width = len(old_lines)
    if width and width <= len(content_lines):
        for compare in (_rstrip_cmp, _strip_cmp):
            matches: list[str] = []
            for start in range(len(content_lines) - width + 1):
                window = content_lines[start : start + width]
                if all(compare(window[j], old_lines[j]) for j in range(width)):
                    candidate = "".join(window)
                    if not old_string.endswith("\n"):
                        candidate = candidate.rstrip("\r\n")
                    matches.append(candidate)
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                return None

    # Partial-line drift without a newline: keep leading whitespace, trim only
    # trailing whitespace, and require a unique occurrence.
    if "\n" not in old_string:
        candidate = old_string.rstrip()
        if candidate and candidate != old_string and content.count(candidate) == 1:
            return candidate
    return None
