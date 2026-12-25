"""scripts/new-revision.py (`task workbench:revision`): the number a new schema revision is given
and the ruff that formats it. Writing one is not run here: it lands in the package."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]


def _load():
    file = REPO / "scripts" / "new-revision.py"
    spec = importlib.util.spec_from_file_location("new_revision", file)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_revision_is_numbered_after_the_last_one(tmp_path):
    script = _load()
    assert script.next_number(tmp_path) == "0001"

    for name in ("0001_schema.py", "0009_indexes.py", "__init__.py"):
        (tmp_path / name).write_text("", encoding="utf-8")

    assert script.next_number(tmp_path) == "0010"


def test_it_is_formatted_by_the_pinned_ruff():
    assert re.fullmatch(r"ruff@\d+\.\d+\.\d+", _load().ruff())
