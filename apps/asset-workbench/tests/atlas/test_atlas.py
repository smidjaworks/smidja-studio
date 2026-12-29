"""The design atlas's capture: every state in states.py, frozen as markup into AW_ATLAS_OUT.

Not a test of the app: skipped unless AW_ATLAS_OUT names a folder (tests/conftest.py), and run by
hand, `python scripts/docker_tests.py --out out/atlas apps/asset-workbench tests/atlas` from the
root. `AW_ATLAS_ONLY=board-filled,edit-filled` captures only those. scripts/design-atlas.py turns
the folder into the canvas. See tests/atlas/README.md.
"""

from __future__ import annotations

import base64
import json
import os
import re
import traceback
from pathlib import Path

import pytest
from conftest import features_on, get_bytes, make_character, post_json
from e2e.conftest import settle
from export.test_godot_sync import _approved_idle, _godot, _open
from export.test_sound_export import _used_door
from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from stand_in_voice import speaking

from atlas.effects import fill_effects
from atlas.seed import fill, fill_cut_outs
from atlas.states import STATES, State
from atlas.voices import Speaks, fill_voices, forget_characters

FREEZE = (Path(__file__).parent / "freeze.js").read_text(encoding="utf-8")
STYLES = {"style.css": "/style.css", "build-ui.css": "/build-ui/style.css"}
EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp",
              "image/svg+xml": "svg"}  # fmt: skip

# Counts the page's requests still out, as the smoke test does, so a state is frozen once drawn.
COUNT_FETCHES = """
window.__inFlight = 0;
const fetchOnce = window.fetch;
window.fetch = (...args) => {
  window.__inFlight += 1;
  return fetchOnce(...args).finally(() => { window.__inFlight -= 1; });
};
"""
# A lazy picture out of sight never loads; only what is on screen must be in.
DRAWN = (
    "window.__inFlight === 0 && Array.from(document.images).every(i => i.complete"
    " || i.loading === 'lazy' || !i.getBoundingClientRect().height)"
)
BUSY = (
    "document.querySelectorAll('.loading, .loading-line, .loading-slot, [aria-busy=true]').length"
)


def wanted(scene: str) -> list[State]:
    only = {name for name in os.environ.get("AW_ATLAS_ONLY", "").split(",") if name}
    return [s for s in STATES if s.scene == scene and (not only or s.id in only)]


def out_folder() -> Path:
    return Path(os.environ["AW_ATLAS_OUT"])


@pytest.mark.allow_problems
def test_landing(bare_workbench, page):
    capture_all(bare_workbench, page, wanted("landing"))


@pytest.mark.allow_problems
def test_empty(workbench, page):
    capture_all(workbench, page, wanted("empty"))


@pytest.mark.allow_problems
def test_filled(workbench, page):
    states = wanted("filled")
    ids = fill(workbench, page) if states else {}
    capture_all(workbench, page, states, ids)


@pytest.mark.allow_problems
def test_voices(workbench, page, monkeypatch):
    empty, states = wanted("voices-empty"), wanted("voices")
    features_on(workbench.base, "voices")
    monkeypatch.setattr("atlas.voices.SERVER", speaking(monkeypatch, Speaks()))
    if empty:
        make_character(workbench.base, "Ember")
        capture_all(workbench, page, empty)
        forget_characters(workbench.base)
    ids = fill_voices(workbench.base) if states else {}
    capture_all(workbench, page, states, ids)


@pytest.mark.allow_problems
def test_effects(workbench, page, monkeypatch):
    empty, states = wanted("effects-empty"), wanted("effects")
    features_on(workbench.base, "voices", "sound-effects")
    monkeypatch.setattr("atlas.voices.SERVER", speaking(monkeypatch, Speaks()))
    if empty:
        capture_all(workbench, page, empty)
    ids = fill_effects(workbench.base) if states else {}
    capture_all(workbench, page, states, ids)


@pytest.mark.allow_problems
def test_cut_outs(workbench, page):
    states = wanted("cut-outs")
    ids = fill_cut_outs(workbench) if states else {}
    capture_all(workbench, page, states, ids)


@pytest.mark.allow_problems
def test_godot(bare_workbench, page, tmp_path, monkeypatch):
    states = wanted("godot")
    if states:
        folder = _godot(tmp_path)
        _open(bare_workbench, folder)
        _approved_idle(bare_workbench, tmp_path, folder / "smidja")
        speaking(monkeypatch)
        features_on(bare_workbench.base, "voices", "sound-effects")
        post_json(bare_workbench.base, "/catalog/export/godot", {})
        # One changed in Godot and one gone, so the table has something to say.
        (folder / "art/moss_imp/idle.tres").write_text("[resource]\n", encoding="utf-8")
        (folder / "art/assets.json").unlink()
        _used_door(bare_workbench)
    capture_all(bare_workbench, page, states)


def capture_all(
    workbench, page: Page, states: list[State], ids: dict[str, str] | None = None
) -> None:
    """Each state into its own folder; one that fails says why in error.txt, and the run goes on."""
    if not states:
        pytest.skip("no state of this scene asked for")
    page.add_init_script(COUNT_FETCHES)
    page.set_default_timeout(8000)  # a state that cannot be reached says so soon
    page.set_default_navigation_timeout(
        30000
    )  # a heavy place (edit, the editor) loads slowly under load
    save_styles(workbench.base)
    failed = []
    for state in states:
        folder = out_folder() / state.id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "error.txt").unlink(missing_ok=True)
        try:
            capture(workbench.base, page, state, folder, ids or {})
        except Exception:  # noqa: BLE001 -- one state's failure is written down, the rest go on
            (folder / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
            page.screenshot(path=str(folder / "failed.png"))
            failed.append(state.id)
    assert not failed, f"not captured: {failed} (see each folder's error.txt)"


def save_styles(base: str) -> None:
    styles = out_folder() / "_styles"
    styles.mkdir(parents=True, exist_ok=True)
    for name, path in STYLES.items():
        (styles / name).write_bytes(get_bytes(base, path)[0])


def use_theme(base: str, theme: str) -> None:
    values = {"theme": "light" if theme == "light" else "dusk", "dark_mode": theme == "dark"}
    post_json(base, "/preferences", {"values": values, "scope": "global"})


def capture(base: str, page: Page, state: State, folder: Path, ids: dict[str, str]) -> None:
    use_theme(base, state.theme)
    page.goto("about:blank")
    page.evaluate(
        "t => { try { localStorage.setItem('asset-workbench:theme', t) } catch {} }", state.theme
    )
    route = state.route.format(**ids)
    page.goto(f"{base}/{route}")
    page.locator(".shell, .landing, #app > *").first.wait_for()
    drawn(page)
    if state.act:
        state.act(page)
        drawn(page)
    frozen = page.evaluate(FREEZE)
    html = save_images(page, frozen["images"], folder)(frozen["html"])
    (folder / "dom.html").write_text(html, encoding="utf-8")
    page.screenshot(path=str(folder / "shot.png"))
    meta = {
        "id": state.id,
        "order": STATES.index(state),
        "page": state.page,
        "title": state.title,
        "route": route,
        "scene": state.scene,
        "theme": frozen["theme"],
        "root_style": frozen["rootStyle"],
        "body_class": frozen["bodyClass"],
        "viewport": page.viewport_size,
        "problems": [*frozen["problems"], *page.problems],
    }
    (folder / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    page.problems.clear()
    use_theme(base, "dusk")


def drawn(page: Page, seconds: float = 20.0) -> None:
    """Wait until nothing is out, every picture is in and no Loading shows, twice running
    (a lazy module or a second request often follows the first answer)."""
    calm = 0
    for _ in range(int(seconds / 0.3)):
        try:
            page.wait_for_function(DRAWN, timeout=5000)
        except PlaywrightTimeout:
            break  # something keeps loading (a clip, a poll): freeze what is there
        calm = calm + 1 if page.evaluate(BUSY) == 0 else 0
        if calm == 2:
            break
        page.wait_for_timeout(300)
    try:
        settle(page)
    except PlaywrightTimeout:
        pass  # a player that loops never settles: freeze it mid-play


def save_images(page: Page, urls: list[str], folder: Path):
    """Each picture's bytes into images/, and what puts their paths in place of the tokens."""
    images = folder / "images"
    images.mkdir(exist_ok=True)
    names = []
    for n, url in enumerate(urls):
        data, kind = fetch(page, url)
        name = f"{n}.{EXTENSIONS.get(kind, 'png')}"
        (images / name).write_bytes(data)
        names.append(f"images/{name}")
    return lambda html: re.sub(r"atlas-img:(\d+)", lambda m: names[int(m.group(1))], html)


def fetch(page: Page, url: str) -> tuple[bytes, str]:
    if url.startswith("data:"):
        head, _, payload = url.partition(",")
        kind = head[5:].split(";")[0]
        raw = base64.b64decode(payload) if ";base64" in head else payload.encode()
        return raw, kind
    answer = page.request.get(url)
    return answer.body(), answer.headers.get("content-type", "").split(";")[0]
