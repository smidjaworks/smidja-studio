"""The page's modules import one way: vendor -> lib -> ui -> state -> shared -> stages
and panels -> app.tsx and its parts under app/ (docs/spec/preact-structure.md). A module that imports upward, or a
stage that imports a panel, is how a tidy layout turns back into a tangle, and nothing
else would notice: esbuild compiles one module at a time and never follows an import."""

from __future__ import annotations

import posixpath
import re
from pathlib import PurePosixPath

from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import module_source, page_modules

RANK = {
    "vendor": 0,
    "lib": 1,
    "ui": 2,
    "state": 3,
    "shared": 4,
    "stages": 5,
    "panels": 5,
    "app.js": 6,
    "app": 6,
}
IMPORT = re.compile(r'(?:from\s+|import\s*\(\s*)["\'](\.{1,2}/[^"\']+)["\']')


def layer(path: str) -> str | None:
    parts = PurePosixPath(path).parts
    if len(parts) == 1:
        return "app.js" if path in ("app.js", "app.ts", "app.tsx") else None
    return parts[0] if parts[0] in RANK else None


def modules() -> dict[str, list[str]]:
    found = {}
    for file in page_modules():
        name = file.relative_to(STATIC).as_posix()
        text = file.read_text(encoding="utf-8")
        found[name] = [
            posixpath.normpath(posixpath.join(posixpath.dirname(name), target))
            for target in IMPORT.findall(text)
        ]
    return found


def test_every_module_sits_in_a_known_layer_or_is_the_entry():
    for name in modules():
        assert layer(name) is not None, f"{name} is outside every layer"


def test_no_module_imports_a_layer_above_its_own():
    wrong = [
        f"{name} ({layer(name)}) imports {target} ({layer(target)})"
        for name, targets in modules().items()
        for target in targets
        if RANK[layer(target)] > RANK[layer(name)]
    ]
    assert wrong == []


def test_stages_and_panels_never_import_each_other():
    wrong = [
        f"{name} imports {target}"
        for name, targets in modules().items()
        for target in targets
        if {layer(name), layer(target)} == {"stages", "panels"}
    ]
    assert wrong == []


def test_every_relative_import_points_at_a_file_that_exists():
    missing = [
        f"{name} imports {target}"
        for name, targets in modules().items()
        for target in targets
        if module_source(STATIC, target) is None
    ]
    assert missing == []
