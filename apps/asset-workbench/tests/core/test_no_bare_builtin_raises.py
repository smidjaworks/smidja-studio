"""The server says no with a code: a request it refuses raises a ``Refusal`` (``Invalid``,
``Missing``, ...), never a bare builtin, which now answers a 500 (``web/errors.py``,
docs/spec/errors.md). A builtin raise stays only in a pydantic validator (pydantic turns it into
a coded 400) or where it is listed below, each with why it is not a refusal."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.guard

ROOT = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"
BUILTINS = {"KeyError", "ValueError", "TypeError", "IndexError", "LookupError"}
VALIDATORS = {"field_validator", "model_validator", "validator", "root_validator"}

# (file under src/asset_workbench, function): why its builtin raise is not a refusal.
ALLOWED: dict[tuple[str, str], str] = {
    ("features/core/prune.py", "rule"): "a rule registered wrongly; fails at import, a bug",
    ("features/core/prune.py", "prune"): "a rule that reaches outside the project; a bug, stops it",
    ("jobs/lines.py", "add"): "a line named twice at start-up; a bug",
    ("recipes/runs.py", "_step"): "caught by the run, which records the step as failed",
    ("server.py", "serve_studio"): "the command line's own argument, before any server runs",
    ("services/llm_service.py", "model"): "a use the code names, not the page; a bug",
    ("services/settings_service.py", "put"): "a key the code names, not the page; a bug",
}


def _is_validator(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for deco in fn.decorator_list:
        target = deco.func if isinstance(deco, ast.Call) else deco
        name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
        if name in VALIDATORS:
            return True
    return False


def _raised(node: ast.Raise) -> str | None:
    exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
    return exc.id if isinstance(exc, ast.Name) and exc.id in BUILTINS else None


def _bare_raises(path: Path) -> list[tuple[str, int, str]]:
    found: list[tuple[str, int, str]] = []

    def walk(node: ast.AST, within: ast.FunctionDef | ast.AsyncFunctionDef | None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                walk(child, child)
                continue
            kind = _raised(child) if isinstance(child, ast.Raise) else None
            if kind and (within is None or not _is_validator(within)):
                found.append((within.name if within else "<module>", child.lineno, kind))
            walk(child, within)

    walk(ast.parse(path.read_text(encoding="utf-8")), None)
    return found


def test_the_server_raises_no_bare_builtin_where_it_means_a_refusal():
    problems = []
    used = set()
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        for function, line, kind in _bare_raises(path):
            if (rel, function) in ALLOWED:
                used.add((rel, function))
                continue
            problems.append(f"{rel}:{line} {function}() raises {kind}; raise Invalid/Missing/...")
    assert not problems, "\n".join(problems)
    assert not set(ALLOWED) - used, f"allowed but no longer raising: {set(ALLOWED) - used}"
