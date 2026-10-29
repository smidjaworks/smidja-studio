"""sprite-workbench's pages are served beside this app but share no package with it, so a few
modules are copies: the key layers (lib/keys.js), the general controls, the grid's arrow keys, the
icons, the banner and the html tag.
Both copies of the key layers share one stack through `window`, and the controls must look and
behave alike, so the copies are kept the same here, apart from where their imports point. A
helper both have (folderName, plural) must do the same in each."""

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
    "lib/keymap.js": "keymap.js",
    "lib/knobs.js": "knobs.js",
    "ui/toggles.js": "toggles.js",
    "ui/tabs.js": "tabs.js",
    "ui/key_hints.js": "key_hints.js",
    "ui/anchored_list.js": "anchored_list.js",
    "ui/select.js": "select.js",
    "ui/query_input.js": "query_input.js",
    "ui/menus.js": "menus.js",
    "ui/fields.js": "fields.js",
    "ui/color_box.js": "color_box.js",
    "lib/gridnav.js": "gridnav.js",
    "ui/icons.js": "icons.js",
    "ui/banner.js": "banner.js",
    "lib/html.js": "html.js",
    "lib/i18n.js": "i18n.js",
    "ui/empty.js": "empty.js",
}

# helpers both format.js files have, which must read the same in each
SHARED_HELPERS = ("folderName", "plural")
# and the hooks both hooks.js files have
SHARED_HOOKS = ("useDebounced",)


def body(path: Path) -> str:
    return IMPORT_FROM.sub(r'\1"…"', path.read_text(encoding="utf-8").replace("\r\n", "\n"))


def test_each_copy_matches_its_original_but_for_import_paths():
    for ours, theirs in COPIES.items():
        assert body(STATIC / ours) == body(SPRITE / theirs), f"{theirs} has drifted from {ours}"


def _function(path: Path, name: str) -> str:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    found = re.search(rf"^export function {name}\(.*?^}}$", text, re.M | re.S)
    assert found, f"no {name} in {path.name}"
    return found.group(0)


def test_the_helpers_both_format_files_have_are_the_same():
    for name in SHARED_HELPERS:
        assert _function(STATIC / "lib/format.js", name) == _function(SPRITE / "format.js", name), (
            name
        )


def test_the_hooks_both_hooks_files_have_are_the_same():
    for name in SHARED_HOOKS:
        assert _function(STATIC / "lib/hooks.js", name) == _function(SPRITE / "hooks.js", name), (
            name
        )
