"""Unit tests for edit_rescue.rescue_old_string (stdlib only)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from edit_rescue import rescue_old_string  # noqa: E402

CONTENT = "def add(a, b):\n    return a + b\n"


def test_exact_match_is_left_alone() -> None:
    assert rescue_old_string(CONTENT, "    return a + b\n") is None


def test_trailing_whitespace_drift_is_rescued() -> None:
    fixed = rescue_old_string(CONTENT, "    return a + b   \n")
    assert fixed == "    return a + b\n"


def test_indentation_drift_is_rescued() -> None:
    # More indentation than the file: not an exact substring, so edit would fail.
    fixed = rescue_old_string(CONTENT, "      return a + b")
    assert fixed == "    return a + b"


def test_single_line_trailing_space_is_rescued() -> None:
    fixed = rescue_old_string(CONTENT, "a + b ")
    assert fixed == "a + b"


def test_ambiguous_match_is_not_rescued() -> None:
    content = "x = 1\ny = 1\n"
    assert rescue_old_string(content, "1  ") is None


def test_no_match_returns_none() -> None:
    assert rescue_old_string(CONTENT, "def multiply(a, b):") is None


def test_crlf_content_is_rescued() -> None:
    content = "def add(a, b):\r\n    return a + b\r\n"
    fixed = rescue_old_string(content, "    return a + b  ")
    assert fixed is not None
    assert "return a + b" in fixed
    assert fixed in content
