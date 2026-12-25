"""Edit's tools, each through the record it is in tools/: the brushes, alt's restore, the magic wand,
the hand and the middle button, and the options bar following the tool in hand."""

from __future__ import annotations

from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_pixel_pencil import BLUE, RED, blue_set, centre, painted, pixel

CLEAR = (0, 0, 0, 0)


def open_edit(workbench, page, tmp_path):
    blue_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(page.locator(".edit-viewport canvas.pixels")).to_be_visible()
    page.wait_for_function(
        "document.querySelector('canvas.pixels') && document.querySelector('canvas.pixels').width === 16"
    )


def pick(page, key, name):
    page.keyboard.press(key)
    expect(page.locator(".edit-options .tool-name")).to_have_text(name)


def frame_left(page):
    return page.locator(".frame-wrap").evaluate("el => el.style.left")


def test_the_rail_keeps_its_order_and_separators_and_each_tool_brings_its_options(
    workbench, page, tmp_path
):
    open_edit(workbench, page, tmp_path)
    rail = page.locator(".tool-rail")
    keys = rail.locator(".tool").evaluate_all(
        "els => els.map((el) => /\\((\\w)\\)/.exec(el.title)[1].toUpperCase()).join('')"
    )
    assert keys == "HBECWLPIATS"
    assert rail.inner_text().strip() == ""  # the keys are the tooltips', not on the rail
    expect(rail.locator(".rail-sep")).to_have_count(4)

    options = page.locator(".edit-options")
    pick(page, "e", "eraser")
    expect(options.get_by_text("hardness")).to_be_visible()
    expect(options.locator(".color-box")).to_have_count(0)
    pick(page, "c", "colour brush")
    expect(options.locator(".color-box")).to_have_count(1)
    pick(page, "w", "magic wand")
    expect(options.get_by_text("contiguous")).to_be_visible()
    pick(page, "l", "lasso")
    expect(options.get_by_role("button", name="add", exact=True)).to_be_visible()
    pick(page, "a", "anchors")
    # Where a mark lands is the panel's *work on*, never a word of the tool's own.
    expect(options.get_by_text("apply to")).to_have_count(0)
    pick(page, "h", "hand")
    # What a tool does is said at the window's foot.
    expect(page.locator(".status-bar")).to_contain_text("hand: drag to move the frame")


def test_the_eraser_clears_alt_restores_and_each_stroke_is_one_undo_step(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick(page, "e", "eraser")
    page.mouse.click(*centre(page, 8, 8))
    assert pixel(page, 8, 8) == CLEAR

    page.keyboard.down("Alt")
    expect(page.locator(".edit-options .tool-name")).to_have_text("restore brush")
    page.mouse.click(*centre(page, 8, 8))
    page.keyboard.up("Alt")
    expect(page.locator(".edit-options .tool-name")).to_have_text("eraser")
    assert pixel(page, 8, 8) == BLUE

    page.keyboard.press("Control+z")  # the restore
    assert pixel(page, 8, 8) == CLEAR
    page.keyboard.press("Control+z")  # the erase
    assert painted(page) == {}


def test_alt_held_as_the_window_loses_the_focus_is_let_go(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick(page, "e", "eraser")
    page.keyboard.down("Alt")
    expect(page.locator(".edit-options .tool-name")).to_have_text("restore brush")

    # Alt+Tab: the keyup goes to the other window, this one only hears that it lost the focus.
    page.evaluate("window.dispatchEvent(new Event('blur'))")
    expect(page.locator(".edit-options .tool-name")).to_have_text("eraser")
    page.keyboard.up("Alt")


def test_a_slider_just_used_leaves_the_page_its_keys_and_keeps_its_arrows(
    workbench, page, tmp_path
):
    open_edit(workbench, page, tmp_path)
    pick(page, "e", "eraser")
    page.mouse.click(*centre(page, 8, 8))
    assert pixel(page, 8, 8) == CLEAR

    size = page.locator(".edit-options").get_by_role("slider", name="size")
    size.click()
    expect(size).to_be_focused()
    before = float(size.input_value())
    page.keyboard.press("ArrowRight")
    assert float(size.input_value()) > before

    page.keyboard.press("Control+z")
    assert painted(page) == {}
    pick(page, "h", "hand")


def test_the_colour_brush_paints_in_the_swatch_colour(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick(page, "c", "colour brush")
    page.mouse.click(*centre(page, 8, 8))
    assert pixel(page, 8, 8) == RED


def test_the_eraser_and_the_restore_brush_take_colour_brush_paint_away_too(
    workbench, page, tmp_path
):
    open_edit(workbench, page, tmp_path)
    pick(page, "c", "colour brush")
    page.mouse.click(*centre(page, 8, 8))
    assert pixel(page, 8, 8) == RED

    pick(page, "e", "eraser")
    page.mouse.click(*centre(page, 8, 8))
    assert pixel(page, 8, 8) == CLEAR
    page.keyboard.press("Control+z")
    assert pixel(page, 8, 8) == RED

    pick(page, "b", "restore brush")
    page.mouse.click(*centre(page, 8, 8))
    assert pixel(page, 8, 8) == BLUE


def test_the_magic_wand_selects_the_flat_region_it_is_clicked_on_and_del_clears_it(
    workbench, page, tmp_path
):
    open_edit(workbench, page, tmp_path)
    pick(page, "w", "magic wand")
    page.mouse.click(*centre(page, 3, 3))
    assert painted(page) == {}
    page.keyboard.press("Delete")
    assert set(painted(page).values()) == {CLEAR}
    assert len(painted(page)) == 16 * 16

    page.keyboard.press("Control+z")
    assert painted(page) == {}


def test_the_hand_and_the_middle_button_pan_without_touching_a_pixel(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick(page, "h", "hand")
    x, y = centre(page, 8, 8)
    before = frame_left(page)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 40, y + 10, steps=3)
    page.mouse.up()
    assert frame_left(page) != before

    pick(page, "e", "eraser")
    x, y = centre(page, 8, 8)
    before = frame_left(page)
    page.mouse.move(x, y)
    page.mouse.down(button="middle")
    page.mouse.move(x - 30, y, steps=3)
    page.mouse.up(button="middle")
    assert frame_left(page) != before
    assert painted(page) == {}
