"""Edit's right-click menus (canvas 2026-10-25, B + D + E) and the colour picker's pipette (P2): the frame's
menu starts from the pixel under the press, a filmstrip tile's checks frames, an anchor mark's copies it to
other frames; the pipette takes a pixel's colour without leaving the tool in hand."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage

SIDE = 16
CLEAR = (0, 0, 0, 0)
OUTLINE = (40, 28, 52, 255)
FILL = (214, 120, 70, 255)


def sprite(n):
    """An 8x8 square: a dark outline round an orange fill, x and y 4-11."""
    image = Image.new("RGBA", (SIDE, SIDE), CLEAR)
    for y in range(4, 12):
        for x in range(4, 12):
            image.putpixel((x, y), OUTLINE if x in (4, 11) or y in (4, 11) else FILL)
    return image


def hexof(rgba):
    return "#" + "".join(f"{v:02x}" for v in rgba[:3])


def open_edit(workbench, page, tmp_path, count=3):
    import_set(workbench, tmp_path, sprite, count=count, name="imp", prefix="sq")
    open_stage(page, workbench, "edit")
    page.wait_for_function(
        f"document.querySelector('canvas.pixels') && document.querySelector('canvas.pixels').width === {SIDE}"
    )


def at(page, x, y):
    """Where on screen the middle of pixel (x, y) of the frame is."""
    box = page.locator("canvas.pixels").bounding_box()
    return box["x"] + (x + 0.5) * box["width"] / SIDE, box["y"] + (y + 0.5) * box["height"] / SIDE


def corner(page, x, y):
    """Where on screen the point (x, y) of the frame is: a mark sits on a pixel's corner."""
    box = page.locator("canvas.pixels").bounding_box()
    return box["x"] + x * box["width"] / SIDE, box["y"] + y * box["height"] / SIDE


def shown(page):
    data = page.evaluate(
        f"() => Array.from(document.querySelector('canvas.pixels').getContext('2d').getImageData(0, 0, {SIDE}, {SIDE}).data)"
    )
    return {(i % SIDE, i // SIDE): tuple(data[i * 4 : i * 4 + 4]) for i in range(SIDE * SIDE)}


def tool(page, key, name):
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.keyboard.press(key)
    expect(page.locator(".edit-options .tool-name")).to_have_text(name)


def frame_menu(page, x, y):
    page.mouse.click(*at(page, x, y), button="right")
    menu = page.get_by_role("menu", name="frame menu")
    expect(menu).to_be_visible()
    return menu


def test_the_frame_menu_selects_the_colour_under_it_and_erases_the_selection(
    workbench, page, tmp_path
):
    open_edit(workbench, page, tmp_path)
    menu = frame_menu(page, 6, 6)
    expect(menu.locator(".ctx-head")).to_contain_text(hexof(FILL))
    expect(menu.locator(".ctx-head")).to_contain_text("x 6 · y 6")
    menu.get_by_role("menuitem", name="select this region").click()
    expect(page.get_by_role("menu")).to_have_count(0)
    expect(page.locator(".hud-chip.selected button").first).to_have_text(
        "36 px selected"
    )  # the 6x6 fill

    menu = frame_menu(page, 6, 6)
    menu.get_by_role("menuitem", name=re.compile("^erase the selection")).click()
    after = shown(page)
    assert all(after[(x, y)][3] == 0 for x in range(5, 11) for y in range(5, 11))
    assert after[(4, 4)] == OUTLINE

    page.keyboard.press("Control+z")
    assert shown(page)[(6, 6)] == FILL


def test_the_frame_menu_takes_a_colour_and_answers_its_keys(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    tool(page, "p", "pencil")
    menu = frame_menu(page, 4, 4)
    menu.press("ArrowDown")  # from "use as the colour" to the next
    menu.press("ArrowUp")
    menu.press("Enter")
    expect(page.locator(".edit-options .color-box")).to_have_attribute(
        "aria-label", f"colour {hexof(OUTLINE)}"
    )

    # Esc closes it and leaves the page as it was; nothing was painted by the right click.
    menu = frame_menu(page, 1, 1)
    expect(menu.locator(".ctx-head")).to_contain_text("see-through")
    expect(menu.get_by_role("menuitem", name="use as the colour")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(page.get_by_role("menu")).to_have_count(0)
    assert shown(page)[(1, 1)] == CLEAR


def test_a_filmstrip_tiles_menu_checks_from_it_to_the_end(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path, count=4)
    page.locator(".film-tile").nth(1).click(button="right")
    menu = page.get_by_role("menu", name="frame 2 menu")
    menu.get_by_role("menuitem", name="check 2 → 4").click()
    expect(page.locator(".film-count")).to_have_text("3 of 4 checked")

    page.locator(".film-tile").nth(2).click(button="right")
    page.get_by_role("menu", name="frame 3 menu").get_by_role(
        "menuitem", name="uncheck this frame"
    ).click()
    expect(page.locator(".film-count")).to_have_text("2 of 4 checked")

    # Every check's opposite (TODO 2026-12-22, 5), offered while any frame is checked.
    page.locator(".film-tile").nth(0).click(button="right")
    menu = page.get_by_role("menu", name="frame 1 menu")
    menu.get_by_role("menuitem", name="uncheck every frame").click()
    expect(page.locator(".film-count")).not_to_contain_text("checked")
    page.locator(".film-tile").nth(0).click(button="right")
    menu = page.get_by_role("menu", name="frame 1 menu")
    expect(menu.get_by_role("menuitem", name=re.compile("^check every frame"))).to_be_visible()
    expect(menu.get_by_role("menuitem", name="uncheck every frame")).to_have_count(0)


def test_an_anchor_marks_menu_copies_it_to_every_frame_and_deletes_it(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    tool(page, "a", "anchors")
    page.mouse.click(*at(page, 8, 8))
    chip = page.locator(".mark-chip.below")
    expect(chip).to_contain_text("pivot")
    x, y = (int(n) for n in re.findall(r"\d+", chip.inner_text())[:2])

    page.mouse.click(*corner(page, x, y), button="right")
    menu = page.get_by_role("menu", name="pivot menu")
    menu.get_by_role("menuitem", name="copy to every frame").click()
    expect(page.locator(".film-marks .has-anchors")).to_have_count(3)

    page.mouse.click(*corner(page, x, y), button="right")
    page.get_by_role("menu", name="pivot menu").get_by_role(
        "menuitem", name=re.compile("^remove")
    ).click()
    expect(page.locator(".film-marks .has-anchors")).to_have_count(2)
    page.keyboard.press("Control+z")  # with the anchors tool in hand, the marks' own undo
    expect(page.locator(".film-marks .has-anchors")).to_have_count(3)


def test_the_pipette_takes_a_pixels_colour_and_esc_puts_it_back(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    tool(page, "p", "pencil")
    swatch = page.locator(".edit-options .color-box")
    before = swatch.get_attribute("aria-label")
    swatch.click()
    pop = page.get_by_role("dialog", name="colour")
    pop.get_by_role("button", name="pick from the frame").click()
    expect(page.locator(".edit-viewport.sampling")).to_have_count(1)
    page.mouse.click(
        *at(page, 10, 10)
    )  # clear of the open picker, which hangs over the frame's top left
    expect(swatch).to_have_attribute("aria-label", f"colour {hexof(FILL)}")
    expect(pop).to_be_visible()  # it stays open on the colour taken
    expect(page.locator(".edit-viewport.sampling")).to_have_count(0)
    assert shown(page)[(10, 10)] == FILL  # the click took a colour and painted nothing
    expect(page.locator(".edit-options .tool-name")).to_have_text("pencil")

    pop.get_by_role("button", name="pick from the frame").click()
    page.mouse.move(*at(page, 11, 11))
    expect(pop.get_by_label("hex")).to_have_value(
        hexof(OUTLINE)
    )  # the picker shows the pixel under the pointer
    page.keyboard.press("Escape")
    expect(pop.get_by_label("hex")).to_have_value(hexof(FILL))
    expect(swatch).to_have_attribute("aria-label", f"colour {hexof(FILL)}")
    assert before != swatch.get_attribute("aria-label")
