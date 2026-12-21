"""Edit's *with AI*: one switch takes the hand tools away and asks what should change; the new
frames stand in their frames' places unsaved, are compared, kept or left one by one, and the ones
used are the set's next version."""

from __future__ import annotations

import os
import re

from conftest import get_json
from make.test_source_images import _img2img
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def deer(workbench, tmp_path, count=3):
    def coloured(n):
        return Image.new("RGBA", (16, 12), (40 * n, 90, 200, 255))

    return import_set(workbench, tmp_path, coloured, count=count, name="deer", prefix="f")


def ways(page):
    return page.get_by_role("group", name="how you change the frames")


def bar(page, name="redraw with AI"):
    return page.get_by_role("group", name=name, exact=True)


def shot(page, name):
    """A picture of the page, when a folder for them is named (looking at it, not a check)."""
    folder = os.environ.get("AW_ATLAS_OUT")
    if folder:
        page.screenshot(path=f"{folder}/{name}.png")


def ask(page, words, scope=None):
    ways(page).get_by_role("button", name="with AI").click()
    if scope:
        bar(page).get_by_role("button", name=scope).click()
    bar(page).get_by_role("textbox").fill(words)
    bar(page).get_by_role("button", name=re.compile(r"^render \d")).click()


def test_with_ai_has_no_hand_tools_and_by_hand_has_them_back(workbench, page, tmp_path):
    deer(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(page.locator(".tool-rail")).to_be_visible()
    shot(page, "hand")

    ways(page).get_by_role("button", name="with AI").click()

    expect(bar(page)).to_be_visible()
    for gone in (".tool-rail", ".edit-panel", ".layers-strip"):
        expect(page.locator(gone)).to_have_count(0)
    page.locator(".film-tile").nth(1).click()
    page.keyboard.press("b")  # the brush's key does nothing here
    page.locator(".film-tile").nth(1).click(button="right")
    expect(page.get_by_role("menu", name="frame 2 menu")).to_be_visible()  # the strip is the same
    page.keyboard.press("Escape")
    bar(page).get_by_title("how it renders").click()
    expect(page.get_by_role("group", name="how it renders")).to_be_visible()
    shot(page, "ask")

    ways(page).get_by_role("button", name="by hand").click()
    expect(page.locator(".tool-rail")).to_be_visible()
    expect(bar(page)).to_have_count(0)


def test_every_frame_redrawn_is_compared_chosen_and_saved_as_the_next_version(
    workbench, page, tmp_path
):
    deer(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "edit")

    ask(page, "a red scarf", "all 3")

    chosen = bar(page, "the new frames")
    expect(chosen).to_contain_text("3 new frames")
    expect(page.locator(".film-tile.new")).to_have_count(3)
    expect(page.locator("img.redrawn")).to_be_visible()
    page.wait_for_function("document.querySelector('img.redrawn').complete")
    expect(page.locator(".toast", has_text="review")).to_have_count(0)  # the page says it itself
    shot(page, "choose")
    assert get_json(workbench.base, "/build/versions.json")["current"] == 1
    chosen.get_by_role("button", name="before").click()
    expect(page.locator("img.redrawn")).to_have_count(0)
    expect(page.locator(".film-tile.new")).to_have_count(0)
    chosen.get_by_role("button", name="after").click()
    chosen.get_by_role("checkbox", name="use frame 1").click()
    expect(page.locator(".film-tile.new")).to_have_count(2)

    # They wait while the frames are looked at by hand, and over a reload.
    ways(page).get_by_role("button", name="by hand").click()
    expect(ways(page)).to_contain_text("3 new")
    page.reload()
    ways(page).get_by_role("button", name="with AI").click()
    expect(page.locator(".film-tile.new")).to_have_count(2)

    chosen.get_by_role("button", name="use 2 frames · save v2").click()

    expect(
        page.locator(".toast", has_text="saved v2 of deer: redrawn · frames 2, 3")
    ).to_be_visible()
    expect(page.locator(".tool-rail")).to_be_visible()
    held = get_json(workbench.base, "/build/versions.json")
    assert held["current"] == 2 and held["versions"][0]["mark"] == "redraw"


def test_a_frame_is_asked_for_again_and_all_of_them_dropped(workbench, page, tmp_path):
    deer(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    ask(page, "a red scarf", "all 3")
    chosen = bar(page, "the new frames")
    expect(chosen).to_contain_text("3 new frames")

    chosen.get_by_role("button", name="frame 1 again").click()
    expect(chosen).to_contain_text("2 of 2")
    chosen.get_by_role("button", name="the one before").click()
    expect(chosen).to_contain_text("1 of 2")

    chosen.get_by_role("button", name="drop them").click()

    expect(bar(page).get_by_role("textbox")).to_have_value("a red scarf")
    expect(page.locator(".film-tile.new")).to_have_count(0)
    assert get_json(workbench.base, "/build/versions.json")["current"] == 1
    renders = get_json(workbench.base, "/generate/images.json")["images"]
    assert len([render for render in renders if render.get("edit")]) == 4
