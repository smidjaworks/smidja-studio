"""The page's .ts/.tsx modules compile to the .js the server serves (ui/pagebuild.py): a module
is one kind or the other, the output is checked against its sources by a manifest, the server
serves a compiled module where no .js is, and without esbuild a stale page stops the server with
words rather than a blank page. tests/conftest.py compiles once before the run."""

from __future__ import annotations

import json

import pytest
from conftest import get_bytes, raw_status

from asset_workbench.ui import pagebuild
from asset_workbench.ui.pagebuild import (
    RECIPE,
    STATIC,
    PageNotBuilt,
    digest,
    module_source,
    output_name,
    page_modules,
    stale,
)


def test_no_module_is_both_js_and_typescript():
    stems: dict[str, list[str]] = {}
    for path in page_modules():
        rel = path.relative_to(STATIC).as_posix()
        stems.setdefault(rel.rsplit(".", 1)[0], []).append(rel)
    both = sorted(names for names in stems.values() if len(names) > 1)
    assert both == []


def test_the_compiled_page_is_up_to_date():
    assert stale() == []


def test_an_import_of_a_js_path_reaches_the_typescript_source():
    assert module_source(STATIC, "ui/toggles.js") == STATIC / "ui" / "toggles.tsx"
    assert module_source(STATIC, "lib/i18n.js") == STATIC / "lib" / "i18n.ts"
    assert module_source(STATIC, "lib/nav.js") == STATIC / "lib" / "nav.js"
    assert module_source(STATIC, "ui/no_such_module.js") is None
    assert output_name("ui/toggles.tsx") == "ui/toggles.js"


def _tree(tmp_path, sources: dict[str, str], made: dict[str, str] | None):
    static, compiled = tmp_path / "static", tmp_path / "compiled"
    for name, text in sources.items():
        (static / name).parent.mkdir(parents=True, exist_ok=True)
        (static / name).write_text(text, encoding="utf-8")
    compiled.mkdir()
    if made is not None:
        for name in made:
            (compiled / output_name(name)).parent.mkdir(parents=True, exist_ok=True)
            (compiled / output_name(name)).write_text("//", encoding="utf-8")
        manifest = {"recipe": RECIPE, "sources": made}
        (compiled / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return static, compiled


def test_stale_says_what_moved(tmp_path):
    static, compiled = _tree(tmp_path, {"ui/a.tsx": "x", "lib/b.ts": "y", "c.js": "z"}, None)
    assert stale(static, compiled) == ["nothing is compiled yet"]

    kept = {"ui/a.tsx": digest(static / "ui/a.tsx"), "lib/b.ts": digest(static / "lib/b.ts")}
    static, compiled = _tree(tmp_path / "fresh", {"ui/a.tsx": "x", "lib/b.ts": "y"}, kept)
    assert stale(static, compiled) == []

    (static / "ui/a.tsx").write_text("changed", encoding="utf-8")
    (static / "new.ts").write_text("new", encoding="utf-8")
    (compiled / "lib/b.js").unlink()
    assert stale(static, compiled) == [
        "new.ts is new",
        "lib/b.js is missing",
        "ui/a.tsx changed",
    ]


def test_a_declaration_and_vendor_are_not_page_modules(tmp_path):
    static, _ = _tree(
        tmp_path,
        {"ui/a.tsx": "", "types.d.ts": "", "vendor/x.module.js": "", "vendor/x.module.d.ts": ""},
        None,
    )
    assert [p.relative_to(static).as_posix() for p in page_modules(static)] == ["ui/a.tsx"]


def test_without_esbuild_a_stale_page_stops_the_server_with_words(monkeypatch):
    monkeypatch.setattr(pagebuild, "stale", lambda: ["ui/toggles.tsx changed"])
    monkeypatch.setattr(pagebuild, "esbuild_command", lambda: None)
    with pytest.raises(PageNotBuilt, match=r"task workbench:page.*ui/toggles\.tsx changed"):
        pagebuild.ensure_built()


def test_the_server_serves_a_compiled_module_at_its_js_path(workbench):
    body, content_type = get_bytes(workbench.base, "/ui/toggles.js")
    assert content_type.startswith("text/javascript")
    assert 'from "preact/jsx-runtime"' in body.decode("utf-8")
    body, _ = get_bytes(workbench.base, "/vendor/jsx-runtime.module.js")
    assert b'from"preact"' in body
    assert raw_status(workbench.base, "/ui/no_such_module.js") == 404
