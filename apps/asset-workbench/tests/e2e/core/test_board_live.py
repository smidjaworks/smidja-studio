"""What is live on a board (board prototyping canvas 2026-11-13, M1): a picture that points at a
library animation or sheet is drawn playing, on one clock the head's *animate* switch stops. The
sheet and the gif are real, saved by the sheet step from a frame set drawn here, so the page
decodes them."""

from __future__ import annotations

import re

from conftest import choose, get_json, post_json, put_json, save_animation
from playwright.sync_api import expect

from e2e.catalog.test_catalog_playing import drawn, figure
from e2e.conftest import eventually, import_set, step
from e2e.core.test_board_place import _saved


def _kept(workbench, tmp_path) -> dict[str, str]:
    """A sheet with two animations ("anim", "slow") and a gif of the first, kept in the library:
    their library ids by kind."""
    import_set(workbench, tmp_path, figure(20), count=4, name="walker", prefix="f")
    assert post_json(workbench.base, "/build/frames/open", {"name": "walker"})[0] == 200
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    assert save_animation(workbench.base)[0] == 200
    slow = {"name": "slow", "knobs": {"fps": 4}}
    assert post_json(workbench.base, "/build/animate/save", slow)[0] == 200
    return {e["kind"]: e["id"] for e in get_json(workbench.base, "/library.json")["entries"]}


def _picture(workbench, library_id, item_id, x, times=4, **place):
    """A library entry as a board picture, `times` its frame's size."""
    _, made = post_json(workbench.base, "/board/picture", {"library_id": library_id})
    frame = {"x": x, "y": 120, "w": made["w"] * times, "h": made["h"] * times}
    return {
        "id": item_id,
        "kind": "picture",
        **frame,
        **place,
        "source": made["source"],
        "name": item_id,
    }


# How many different pictures each sprite shows over half a second, once the page has settled.
SHOWN = """async () => {
  const sprites = [...document.querySelectorAll('.bd-live canvas')];
  const seen = sprites.map(() => new Set());
  await new Promise((done) => setTimeout(done, 250));
  const end = performance.now() + 500;
  while (performance.now() < end) {
    sprites.forEach((sprite, at) => seen[at].add(sprite.toDataURL()));
    await new Promise(requestAnimationFrame);
  }
  return seen.map((pictures) => pictures.size);
}"""


def test_a_sheet_and_an_animation_play_on_the_board_and_the_heads_switch_stops_them(
    workbench, page, tmp_path
):
    kept = _kept(workbench, tmp_path)
    items = [
        _picture(workbench, kept["sheet"], "sheet", 120),
        _picture(workbench, kept["animation"], "gif", 320),
        # Out of the window, and too small to see moving: neither is read or played.
        _picture(workbench, kept["sheet"], "far", 9000),
        _picture(workbench, kept["animation"], "tiny", 520, times=1),
    ]
    assert put_json(workbench.base, "/board/board.json", {"items": items, "edges": []})[0] == 200

    page.goto(workbench.base + "/#/board")
    sprites = page.locator(".bd-picture .bd-live canvas")
    expect(sprites).to_have_count(2)
    expect(page.locator(".bd-live.playing")).to_have_count(2)
    for name in ("sheet", "gif"):
        sprite = page.locator(f'[data-id="{name}"] canvas')
        first = drawn(sprite)
        eventually(lambda sprite=sprite, first=first: drawn(sprite) != first)
        expect(page.locator(f'[data-id="{name}"] .bd-caption')).to_have_text(name)
    for name in ("far", "tiny"):
        expect(page.locator(f'[data-id="{name}"] .bd-live img')).to_have_count(1)

    # The head's switch stops every one of them, on one frame.
    switch = page.locator(".page-head .switch").filter(has_text="animate")
    expect(switch.locator("input")).to_be_checked()
    switch.click()
    expect(switch.locator("input")).not_to_be_checked()
    expect(page.locator(".bd-live.playing")).to_have_count(0)
    assert page.evaluate(SHOWN) == [1, 1]

    # It is remembered, and turned on again they play.
    page.reload()
    switch = page.locator(".page-head .switch").filter(has_text="animate")
    expect(switch.locator("input")).not_to_be_checked()
    expect(page.locator(".bd-picture .bd-live canvas")).to_have_count(2)
    switch.click()
    expect(page.locator(".bd-live.playing")).to_have_count(2)
    assert all(count > 1 for count in page.evaluate(SHOWN))


def test_an_animation_is_put_on_the_board_from_assets_and_its_bar_says_what_it_shows(
    workbench, page, tmp_path
):
    _kept(workbench, tmp_path)
    page.goto(workbench.base + "/#/board")
    # A board with nothing that plays has no switch.
    expect(page.locator(".page-head .switch")).to_have_count(0)

    # The picture dialog offers the sheet and the animation; each lands as what it is.
    for at in (0, 1):
        page.get_by_role("toolbar", name="add to the board").get_by_role(
            "button", name="pictures…"
        ).click()
        dialog = page.get_by_role("dialog", name="a picture for the board")
        expect(dialog.locator(".ptile")).to_have_count(2)
        dialog.locator(".ptile .ptile-pick").nth(at).dblclick()
        expect(dialog).to_have_count(0)
        expect(page.locator(".bd-picture .bd-live canvas")).to_have_count(at + 1)
    board = _saved(workbench.base, lambda b: len(b["items"]) == 2)
    by_media = {item["source"]["media"]: item for item in board["items"]}
    assert sorted(by_media) == ["animation", "sheet"]
    # One 12 × 22 frame, grown by a whole number until it can be seen: not the whole sheet.
    assert (by_media["sheet"]["w"], by_media["sheet"]["h"]) == (60, 110)
    expect(page.locator(".page-head .switch").filter(has_text="animate")).to_be_visible()

    # The animation's bar says what it is.
    bar = page.locator(".bd-bar")
    page.locator(f'[data-id="{by_media["animation"]["id"]}"]').click()
    expect(bar).to_contain_text("animation · 4 frames")
    expect(bar.get_by_role("combobox")).to_have_count(0)

    # The sheet's bar chooses which of its animations it shows: kept, and one step of undo.
    sheet = by_media["sheet"]["id"]
    page.locator(f'[data-id="{sheet}"]').click()
    expect(bar).to_contain_text("sheet · 4 frames")
    choose(bar, "which of the sheet's animations it shows", "slow")

    def anim_of(board):
        return next(i for i in board["items"] if i["id"] == sheet)["source"].get("anim")

    _saved(workbench.base, lambda b: anim_of(b) == "slow")
    expect(page.locator(".layer-row.on")).to_contain_text("sheet · slow")
    page.locator(".bd-stage").focus()
    page.keyboard.press("Control+z")
    _saved(workbench.base, lambda b: anim_of(b) is None)

    # And the way to where it is changed: the set it was saved from, on the sheet step.
    page.locator(f'[data-id="{sheet}"]').click()
    bar.get_by_role("button", name=re.compile("open on its sheet")).click()
    expect(step(page, "sheet")).to_have_class(re.compile(r"\bon\b"))
