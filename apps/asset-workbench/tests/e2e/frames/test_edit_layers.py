"""Edit's layers strip (canvas 2026-10-25, B2): one layout for the whole set, left of the picture.
A new layer is painted on, hidden and shown, soloed, merged down and deleted, each one undo step;
the eraser takes a spot out of every paint layer; a reload and a save keep the layout."""

from __future__ import annotations

import re

from conftest import get_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import page_until
from e2e.frames.test_edit_tools import open_edit, pick
from e2e.frames.test_edit_work import CLEAR, kept, reopen, save
from e2e.frames.test_pixel_pencil import BLUE, RED, centre, pixel


def rows(page, *names):
    """The strip's rows read `names`, top first (waited for: merging loads the set first)."""
    expect(page.locator(".layers-list .layer-name")).to_have_text(list(names))


def row(page, name):
    return page.locator(".layer-row", has=page.locator(".layer-name", has_text=name))


def dot(page, x=8, y=8):
    """One red pixel with the pencil, on whatever layer is painted on."""
    pick(page, "p", "pencil")
    page.mouse.click(*centre(page, x, y))


def settled(page, workbench, check):
    """The layout and the frames sent to the server: the work it keeps passes ``check``."""

    def holds():
        work = get_json(workbench.base, "/build/edit/work.json")
        return work["frames"] and work["layout"] and check(work["layout"]["layers"])

    page_until(page, holds, 10)
    kept(page)


def test_a_new_layer_is_painted_on_hidden_shown_and_each_step_undoes(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    rows(page, "paint", "cut", "source")
    expect(row(page, "paint")).to_have_class(re.compile(r"^layer-row on( reorder-item)? *$"))

    page.get_by_role("button", name="new paint layer").click()
    rows(page, "layer 1", "paint", "cut", "source")
    expect(row(page, "layer 1")).to_have_class(re.compile(r"^layer-row on( reorder-item)? *$"))

    dot(page)
    assert pixel(page, 8, 8) == RED
    expect(row(page, "layer 1").locator(".layer-kind")).to_have_text("pixels · on 1")

    row(page, "layer 1").get_by_role("button", name="hide layer 1").click()
    assert pixel(page, 8, 8) == BLUE
    expect(page.locator(".hud-chip.layer-note.warn")).to_contain_text("layer 1 is hidden")

    page.keyboard.press("Control+z")  # the hide
    assert pixel(page, 8, 8) == RED
    page.keyboard.press("Control+z")  # the dot
    assert pixel(page, 8, 8) == BLUE
    page.keyboard.press("Control+z")  # the new layer
    rows(page, "paint", "cut", "source")
    page.keyboard.press("Control+Shift+z")
    rows(page, "layer 1", "paint", "cut", "source")


def test_the_eraser_takes_a_spot_out_of_every_paint_layer(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    dot(page)  # on "paint"
    page.get_by_role("button", name="new paint layer").click()
    dot(page)  # on "layer 1"
    row(page, "layer 1").get_by_role("button", name="hide layer 1").click()
    assert pixel(page, 8, 8) == RED  # the one on paint shows

    pick(page, "e", "eraser")
    page.mouse.click(*centre(page, 8, 8))
    assert pixel(page, 8, 8) == CLEAR
    row(page, "layer 1").get_by_role("button", name="show layer 1").click()
    assert pixel(page, 8, 8) == CLEAR


def test_solo_merge_down_and_delete(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    page.get_by_role("button", name="new paint layer").click()
    dot(page, 3, 3)

    # alt+click the eye: that layer alone, the source and the rest hidden.
    row(page, "layer 1").get_by_role("button", name="hide layer 1").click(modifiers=["Alt"])
    expect(page.locator(".hud-chip.layer-note")).to_contain_text("showing only layer 1")
    assert pixel(page, 3, 3) == RED and pixel(page, 8, 8) == CLEAR
    page.locator(".hud-chip.layer-note").get_by_role("button", name="show all").click()
    assert pixel(page, 8, 8) == BLUE

    page.get_by_role("button", name="merge").click()
    rows(page, "paint", "cut", "source")
    assert pixel(page, 3, 3) == RED
    page.keyboard.press("Control+z")
    rows(page, "layer 1", "paint", "cut", "source")

    row(page, "layer 1").click(button="right")
    page.get_by_role("menuitem", name="remove layer").click()
    rows(page, "paint", "cut", "source")
    assert pixel(page, 3, 3) == BLUE
    page.keyboard.press("Control+z")
    assert pixel(page, 3, 3) == RED

    # The set keeps one paint layer and one mask.
    row(page, "cut").click(button="right")
    expect(page.get_by_role("menuitem", name="remove layer")).to_have_attribute(
        "aria-disabled", "true"
    )


def test_a_reload_and_a_save_keep_the_layout(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    page.get_by_role("button", name="new paint layer").click()
    dot(page, 4, 4)
    row(page, "layer 1").locator(".layer-pick").dblclick()
    page.get_by_role("textbox", name="layer name").fill("shine")
    page.keyboard.press("Enter")
    rows(page, "shine", "paint", "cut", "source")
    settled(page, workbench, lambda layers: any(layer["name"] == "shine" for layer in layers))

    reopen(page)
    rows(page, "shine", "paint", "cut", "source")
    assert pixel(page, 4, 4) == RED

    row(page, "shine").get_by_role("button", name="hide shine").click()
    settled(
        page,
        workbench,
        lambda layers: any(l["name"] == "shine" and l.get("visible") is False for l in layers),
    )
    output = save(page)
    with Image.open(sorted(output.glob("*.png"))[0]) as opened:
        assert opened.convert("RGBA").getpixel((4, 4)) == BLUE
