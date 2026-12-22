"""Tests for tools_ast_grep.py plus static checks on plugin.py registration.

Pure stdlib + pytest: tools_ast_grep.py is imported directly (no Nova or
novakit needed). plugin.py runs only inside the Nova process, so its tool
registration is asserted on source text.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_mod():
    spec = importlib.util.spec_from_file_location(
        "oh_my_nova_slim_tools_ast_grep_test", REPO_ROOT / "tools_ast_grep.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


mod = _load_mod()


def _match(path="a.py", line=0, text="x = 1", **extra):
    return {
        "file": path,
        "range": {
            "byteOffset": {"start": 0, "end": len(text)},
            "start": {"line": line, "column": 0},
            "end": {"line": line, "column": len(text)},
        },
        "lines": text,
        "text": text,
        "language": "python",
        **extra,
    }


def test_build_args_search_defaults() -> None:
    args = mod.build_args("print($X)", "python")
    assert args == ["sg", "run", "-p", "print($X)", "--lang", "python",
                    "--json=compact", "."]


def test_build_args_search_full() -> None:
    args = mod.build_args(
        "console.log($MSG)", "javascript", context=2,
        globs=["*.js", "!vendor/**"], paths=["src", "lib"], sg="/bin/sg",
    )
    assert args == ["/bin/sg", "run", "-p", "console.log($MSG)", "--lang",
                    "javascript", "--json=compact", "-C", "2",
                    "--globs", "*.js", "--globs", "!vendor/**", "src", "lib"]


def test_build_args_replace_dry_run_has_no_update_all() -> None:
    args = mod.build_args("console.log($MSG)", "javascript",
                          rewrite="logger.info($MSG)", replace=True)
    assert "-r" in args and "logger.info($MSG)" in args
    assert "--update-all" not in args
    assert "--json=compact" in args


def test_build_args_replace_applied_adds_update_all() -> None:
    args = mod.build_args("console.log($MSG)", "javascript",
                          rewrite="logger.info($MSG)", replace=True,
                          update_all=True, paths=["src"])
    assert "-r" in args and "--update-all" in args
    # --json conflicts with --update-all; applying must omit it.
    assert "--json=compact" not in args
    assert args[-1] == "src"


def test_parse_matches_valid_array() -> None:
    raw = json.dumps([_match(), _match(path="b.py")])
    out = mod.parse_matches(raw)
    assert len(out) == 2 and out[0]["file"] == "a.py"


def test_parse_matches_empty_and_bad_json() -> None:
    assert mod.parse_matches("") == []
    assert mod.parse_matches("   \n") == []
    assert mod.parse_matches("not json {{{") == []
    assert mod.parse_matches('{"a": 1}') == []


def test_format_search_groups_and_summary() -> None:
    matches = [_match(path="a.py", line=0, text="x = 1"),
               _match(path="a.py", line=4, text="y = 2"),
               _match(path="b.py", line=1, text="z = 3")]
    out = mod.format_search(matches)
    assert "\na.py:" in out and "\nb.py:" in out
    assert "1: x = 1" in out and "5: y = 2" in out and "2: z = 3" in out
    assert "Found 3 matches in 2 files" in out


def test_format_search_empty() -> None:
    assert mod.format_search([]) == "No matches found."


def test_format_replace_dry_run_and_applied() -> None:
    matches = [_match(text="console.log(a)", replacement="logger.info(a)")]
    dry = mod.format_replace(matches, True)
    assert "[DRY RUN]" in dry
    assert '"console.log(a)" -> "logger.info(a)"' in dry
    assert "To apply changes, run with dryRun=false" in dry
    applied = mod.format_replace(matches, False)
    assert "[APPLIED]" in applied
    assert "To apply changes" not in applied


def test_format_replace_empty() -> None:
    assert mod.format_replace([], True) == "No matches found for replacement."


def test_format_replace_missing_replacement() -> None:
    out = mod.format_replace([_match(text="x")], True)
    assert "[no replacement]" in out


def test_empty_hint_python_colon() -> None:
    hint = mod.get_empty_result_hint("def foo():", "python")
    assert hint is not None and "colon" in hint and '"def foo()"' in hint


def test_empty_hint_js_bare_function() -> None:
    hint = mod.get_empty_result_hint("function $NAME", "javascript")
    assert hint is not None and "params and body" in hint


def test_empty_hint_none() -> None:
    assert mod.get_empty_result_hint("print($X)", "python") is None


def test_truncation_over_500_matches() -> None:
    matches = [_match(path=f"f{i}.py", text="x") for i in range(501)]
    out = mod.format_search(matches)
    assert "Found 501 matches in 500 files" in out
    assert "output truncated: max_matches" in out


def test_cli_languages_cover_25() -> None:
    assert len(mod.CLI_LANGUAGES) == 25
    for lang in ("python", "typescript", "tsx", "javascript", "go", "rust",
                 "yaml", "bash", "solidity"):
        assert lang in mod.CLI_LANGUAGES


def test_plugin_py_registers_ast_grep_tools() -> None:
    text = (REPO_ROOT / "plugin.py").read_text(encoding="utf-8")
    for token in ("ast_grep_search", "ast_grep_replace", "register_tool",
                  "_load_ast_grep", "SEARCH_SCHEMA", "REPLACE_SCHEMA",
                  "update_all", "unsupported lang", "ast-grep not found"):
        assert token in text, f"plugin.py lacks {token}"
