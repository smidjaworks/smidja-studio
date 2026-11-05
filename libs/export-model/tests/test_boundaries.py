"""An adapter is pure and knows nothing of its host: the model and every ``libs/export-*`` import
the standard library, export_model and themselves, nothing else."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

LIBS = Path(__file__).resolve().parents[2]
SOURCES = sorted(LIBS.glob("export-*/src/export_*"))


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


def test_the_model_and_its_adapters_are_found():
    assert {p.name for p in SOURCES} >= {
        "export_model",
        "export_godot",
        "export_tiled",
        "export_json",
    }


@pytest.mark.parametrize("package", SOURCES, ids=lambda p: p.name)
def test_an_adapter_imports_only_the_standard_library_and_the_model(package):
    allowed = set(sys.stdlib_module_names) | {"export_model", package.name}
    strangers = {
        f"{path.relative_to(package).as_posix()}: {name}"
        for path in package.rglob("*.py")
        for name in _imports(path) - allowed
    }
    assert not strangers, f"an export lib may not import {sorted(strangers)}"
