"""sprite-workbench's pages are served beside this app but share no package with it, so a few
modules are copies: the key layers (lib/keys.js) and the general controls. Both copies of
the key layers share one stack through `window`, and the controls must look and behave alike,
so the copies are kept the same here, apart from where their imports point."""

from __future__ import annotations

import re
from pathlib import Path

import sprite_workbench

from asset_workbench.web.routes.static import STATIC

SPRITE = Path(sprite_workbench.__file__).parent / "ui" / "static"
IMPORT_FROM = re.compile(r'(from\s+)"[^"]*"')

# this app's module -> sprite-workbench's copy
COPIES = {
    "lib/keys.js": "keys.js",
    "ui/components.js": "controls.js",
}


def body(path: Path) -> str:
    return IMPORT_FROM.sub(r'\1"…"', path.read_text(encoding="utf-8").replace("\r\n", "\n"))


def test_each_copy_matches_its_original_but_for_import_paths():
    for ours, theirs in COPIES.items():
        assert body(STATIC / ours) == body(SPRITE / theirs), f"{theirs} has drifted from {ours}"
