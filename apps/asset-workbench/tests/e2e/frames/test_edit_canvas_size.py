"""Edit's canvas size tool (canvas 2026-12-23, A): room dragged or typed round the picture, or cut off
it, set on every frame of the set in one undo step with the anchors and the selection moved along; its
way in from the frame's menu, and the menu's *deselect*."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage

W, H = 32, 24
CLEAR = (0, 0, 0, 0)
WHITE = (255, 255, 255, 255)
RED = (230, 40, 40, 255)


def cutout(n):
    """A red block, x 8-15 and y 6-17, on nothing."""
    image = Image.new("RGBA", (W, H), CLEAR)
    image.paste(RED, (8, 6, 16, 18))
    return image


def on_white(n):
    image = Image.new("RGBA", (W, H), WHITE)
    image.paste(RED, (8, 6, 16, 18))
    return image


def open_edit(workbench, page, tmp_path, make=cutout, count=3):
    import_set(workbench, tmp_path, make, count=count, name="imp", prefix="cv")
    open_stage(page, workbench, "edit")
    size_is(page, W, H)


def size_is(page, w, h):
    page.wait_for_function(
        f"() => {{ const c = document.querySelector('canvas.pixels'); return c && c.width === {w} && c.height === {h}; }}"
    )


def pixel(page, x, y):
    return tuple(
        page.evaluate(
            "([x, y]) => Array.from(document.querySelector('canvas.pixels').getContext('2d').getImageData(x, y, 1, 1).data)",
            [x, y],
        )
    )


def pick_tool(page):
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.keyboard.press("s")
    expect(page.locator(".edit-options .tool-name")).to_have_text("canvas size")
    expect(page.locator(".canvas-box")).to_be_visible()


def field(page, label):
    return page.locator(".canvas-knobs").get_by_role("textbox", name=label, exact=True)


def on_screen(page, x, y):
    box = page.locator("canvas.pixels").bounding_box()
    return box["x"] + x * box["width"] / W, box["y"] + y * box["height"] / H


def drag(page, start, end):
    page.mouse.move(*on_screen(page, *start))
    page.mouse.down()
    page.mouse.move(*on_screen(page, *end), steps=4)
    page.mouse.up()


def test_an_edge_dragged_out_adds_room_on_every_frame_in_one_step(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick_tool(page)
    drag(page, (W, H / 2), (W + 6, H / 2))
    expect(page.locator('.canvas-gain[data-side="right"]')).to_have_text("+6")
    size_is(page, W, H)  # nothing changes until it is set
    page.keyboard.press("ArrowRight")  # the canvas is the set's: another frame keeps it waiting
    expect(page.locator('.canvas-gain[data-side="right"]')).to_have_text("+6")
    page.keyboard.press("Enter")
    size_is(page, W + 6, H)
    assert pixel(page, 8, 6) == RED and pixel(page, W + 5, 0) == CLEAR
    page.keyboard.press("ArrowLeft")
    size_is(page, W + 6, H)
    page.keyboard.press("Control+z")
    size_is(page, W, H)
    page.keyboard.press("ArrowRight")
    size_is(page, W, H)


def test_an_edge_dragged_in_cuts_and_alt_moves_both_sides(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick_tool(page)
    drag(page, (0, H / 2), (10, H / 2))
    left = page.locator('.canvas-gain[data-side="left"]')
    expect(left).to_have_text("−10")
    expect(left).to_have_class(re.compile("cut"))
    expect(page.locator(".canvas-cuts")).to_have_text("cuts the character on 3 of 3")
    page.keyboard.press("Escape")
    expect(left).to_have_count(0)

    page.keyboard.down("Alt")
    drag(page, (0, H / 2), (4, H / 2))
    page.keyboard.up("Alt")
    page.keyboard.press("Enter")
    size_is(page, W - 8, H)
    assert pixel(page, 4, 6) == RED and pixel(page, 3, 6) == CLEAR


def test_a_drag_inside_moves_the_canvas_over_the_picture(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick_tool(page)
    drag(page, (16, 12), (20, 12))
    expect(page.locator('.canvas-gain[data-side="right"]')).to_have_text("+4")
    page.keyboard.press("Enter")
    # The size is as it was, so nothing is left waiting either.
    expect(page.locator(".canvas-gain")).to_have_count(0)
    size_is(page, W, H)
    assert pixel(page, 4, 6) == RED and pixel(page, 12, 6) == CLEAR


def test_a_typed_size_is_shared_out_by_the_anchor(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick_tool(page)
    page.locator(".canvas-knobs").get_by_role("button", name="feet").click()
    field(page, "width").fill("40")
    field(page, "height").fill("32")
    expect(field(page, "top edge")).to_have_value("8")
    expect(field(page, "bottom edge")).to_have_value("0")
    expect(field(page, "left edge")).to_have_value("4")
    field(page, "left edge").fill("-")  # on the way to a number below 0
    expect(field(page, "left edge")).to_have_value("-")
    field(page, "left edge").fill("-2")
    field(page, "left edge").press("Enter")
    size_is(page, 34, 32)
    assert pixel(page, 6, 14) == RED and pixel(page, 5, 14) == CLEAR


def test_new_room_takes_the_backdrop_and_a_reload_brings_it_back(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path, make=on_white, count=2)
    pick_tool(page)
    expect(page.locator(".edit-options").get_by_role("button", name="backdrop")).to_have_attribute(
        "aria-pressed", "true"
    )
    page.get_by_role("button", name="+16 all round").click()
    page.locator(".edit-options").get_by_role("button", name="set the canvas on 2 frames").click()
    size_is(page, W + 32, H + 32)
    assert pixel(page, 0, 0) == WHITE and pixel(page, 24, 22) == RED
    expect(page.locator(".keep-note")).to_have_text(re.compile(r"^work kept · "))
    page.reload()
    size_is(page, W + 32, H + 32)
    assert pixel(page, 0, 0) == WHITE and pixel(page, 24, 22) == RED


def test_a_set_canvas_is_saved_on_every_frame(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick_tool(page)
    page.get_by_role("button", name="make it square").click()
    page.keyboard.press("Enter")
    size_is(page, W, W)
    with page.expect_response("**/build/edit/save") as saved:
        page.locator(".edit-panel").get_by_role("button", name=re.compile("^save v2")).click()
    answer = saved.value.json()
    assert answer["version"]["n"] == 2 and answer["written"] == 3
    size_is(page, W, W)


def test_the_frame_menu_opens_it_and_deselects(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    canvas = page.locator("canvas.pixels")
    canvas.click(button="right", position={"x": 5, "y": 5})
    page.get_by_role("menuitem", name="select the whole sprite").click()
    expect(page.locator(".hud-chip.selected")).to_be_visible()
    canvas.click(button="right", position={"x": 5, "y": 5})
    page.get_by_role("menuitem", name="deselect").click()
    expect(page.locator(".hud-chip.selected")).to_have_count(0)

    canvas.click(button="right", position={"x": 5, "y": 5})
    page.get_by_role("menuitem", name="canvas size").click()
    expect(page.locator(".canvas-box")).to_be_visible()
    expect(field(page, "width")).to_have_value(str(W))
    page.locator(".edit-panel").get_by_role("button", name="scale", exact=True).click()
    expect(page.locator(".canvas-box")).to_have_count(0)


def test_deselect_is_offered_when_only_another_frame_has_a_selection(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    canvas = page.locator("canvas.pixels")
    canvas.click(button="right", position={"x": 5, "y": 5})
    page.get_by_role("menuitem", name="select the whole sprite").click()
    page.keyboard.press("ArrowRight")
    expect(page.locator(".hud-chip.selected")).to_have_count(0)
    canvas.click(button="right", position={"x": 5, "y": 5})
    page.get_by_role("menuitem", name=re.compile("^deselect")).click()
    page.keyboard.press("ArrowLeft")
    expect(page.locator(".hud-chip.selected")).to_have_count(0)
