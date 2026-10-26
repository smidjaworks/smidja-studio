"""The page's import map makes sprite-workbench's pages share a few modules.

sprite-workbench's pages import `../banner.js`, `./vendor/hooks.module.js` and
so on; served under /build-ui/ those are different URLs from this app's own,
which would make a second copy of Preact and a second banner context. The
import map points them at this app's files instead, and that is only safe while
the two copies are the same file. These tests fail the day one of them moves.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from asset_workbench.web.routes.build_ui import SPRITE_STATIC
from asset_workbench.web.routes.static import STATIC


def import_map() -> dict[str, str]:
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    block = re.search(r'<script type="importmap">(.*?)</script>', html, re.S)
    return json.loads(block.group(1))["imports"]


def remapped() -> dict[str, str]:
    return {k: v for k, v in import_map().items() if k.startswith("/build-ui/")}


def _same_code(theirs: Path, ours: Path) -> bool:
    """Byte-identical, except for the folder part of a module's relative imports
    (./html.js and ./vendor/x.js there, ../lib/html.js and ../vendor/x.js here):
    where a file lives is the only difference allowed."""
    pattern = re.compile(rb'from "\.{1,2}/(?:(?:lib|ui|vendor)/)*')
    unify = lambda path: pattern.sub(b'from "', path.read_bytes())
    return unify(theirs) == unify(ours)


def test_there_is_something_remapped():
    assert set(remapped()) == {
        "/build-ui/vendor/preact.module.js",
        "/build-ui/vendor/hooks.module.js",
        "/build-ui/vendor/htm.module.js",
        "/build-ui/html.js",
        "/build-ui/banner.js",
        "/build-ui/icons.js",
        "/build-ui/i18n.js",
        "/build-ui/empty.js",
    }


def test_each_remapped_module_exists_in_both_apps_and_is_the_same_file():
    for key, target in remapped().items():
        theirs = SPRITE_STATIC / key.removeprefix("/build-ui/")
        ours = STATIC / target.lstrip("/")
        assert theirs.is_file(), f"sprite-workbench has no {key}"
        assert ours.is_file(), f"asset-workbench has no {target}"
        assert _same_code(theirs, ours), (
            f"{key} and {target} differ; the import map would hide that"
        )


def test_the_build_base_is_set_before_any_module_loads():
    html = (STATIC / "index.html").read_text(encoding="utf-8")

    assert html.index("SPRITE_BUILD_BASE") < html.index('type="module"')
    assert 'window.SPRITE_BUILD_BASE = "/build"' in html


def test_every_stage_page_build_js_loads_exists_in_sprite_workbench():
    source = (STATIC / "stages" / "build" / "build.js").read_text(encoding="utf-8")
    urls = re.findall(r'"(/build-ui/[^"]+\.js)"', source)

    assert len(urls) == 4  # pick, edit, sheet (pack.js, with its animations), compose
    for url in urls:
        assert (SPRITE_STATIC / url.removeprefix("/build-ui/")).is_file(), url
