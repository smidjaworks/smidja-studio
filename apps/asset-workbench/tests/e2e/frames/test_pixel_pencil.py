"""Edit's pixel tools: the pencil lays down whole pixels, the picker takes a colour, and the pixel grid,
real size and readout let a person see which pixel that is."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage

BLUE = (32, 96, 192, 255)
RED = (255, 59, 48, 255)  # the colour the pencil starts with
SIDE = 16


def blue_set(workbench, tmp_path):
    """A few small frames of one flat colour, so a painted pixel can be told from what was there."""
    import_set(
        workbench,
        tmp_path,
        lambda n: Image.new("RGBA", (SIDE, SIDE), BLUE),
        count=2,
        name="imp",
        prefix="px",
    )


def open_pencil(workbench, page, tmp_path):
    blue_set(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(page.locator(".edit-viewport canvas.pixels")).to_be_visible()
    page.wait_for_function(
        "document.querySelector('canvas.pixels') && document.querySelector('canvas.pixels').width === 16"
    )
    page.keyboard.press("p")
    expect(page.locator(".edit-options .tool-name")).to_have_text("pencil")


def centre(page, x, y):
    """Where on screen the middle of pixel (x, y) of the frame is."""
    box = page.locator("canvas.pixels").bounding_box()
    return box["x"] + (x + 0.5) * box["width"] / SIDE, box["y"] + (y + 0.5) * box["height"] / SIDE


def pixel(page, x, y):
    return tuple(
        page.evaluate(
            "([x, y]) => Array.from(document.querySelector('canvas.pixels').getContext('2d').getImageData(x, y, 1, 1).data)",
            [x, y],
        )
    )


def painted(page):
    """Every pixel of the frame that is not the flat blue it began as."""
    data = page.evaluate(
        "() => Array.from(document.querySelector('canvas.pixels').getContext('2d').getImageData(0, 0, 16, 16).data)"
    )
    return {
        (i % SIDE, i // SIDE): tuple(data[i * 4 : i * 4 + 4])
        for i in range(SIDE * SIDE)
        if tuple(data[i * 4 : i * 4 + 4]) != BLUE
    }


def line_between(a, b):
    """The pixels of a straight line, ends included (Bresenham), as a second opinion on the page's."""
    (x, y), (x1, y1) = a, b
    dx, dy = abs(x1 - x), -abs(y1 - y)
    sx, sy = (1 if x < x1 else -1), (1 if y < y1 else -1)
    err, out = dx + dy, []
    while True:
        out.append((x, y))
        if (x, y) == (x1, y1):
            return out
        e2 = 2 * err
        if e2 >= dy:
            err, x = err + dy, x + sx
        if e2 <= dx:
            err, y = err + dx, y + sy


def test_the_pencil_paints_exactly_one_pixel_and_undo_takes_it_back(workbench, page, tmp_path):
    open_pencil(workbench, page, tmp_path)
    page.mouse.click(*centre(page, 5, 6))
    assert painted(page) == {(5, 6): RED}

    page.keyboard.press("Control+z")
    assert painted(page) == {}
    page.keyboard.press("Control+Shift+z")
    assert painted(page) == {(5, 6): RED}


def test_a_fast_drag_is_a_straight_line_with_no_gaps(workbench, page, tmp_path):
    open_pencil(workbench, page, tmp_path)
    page.mouse.move(*centre(page, 1, 1))
    page.mouse.down()
    page.mouse.move(
        *centre(page, 14, 9), steps=1
    )  # one jump: the line between is the pencil's to fill
    page.mouse.up()
    assert set(painted(page)) == set(line_between((1, 1), (14, 9)))

    page.keyboard.press("Control+z")  # the whole stroke is one step
    assert painted(page) == {}


def test_a_right_drag_erases_and_a_size_of_two_covers_a_square(workbench, page, tmp_path):
    open_pencil(workbench, page, tmp_path)
    # A still right click is the frame's menu, and erases nothing.
    page.mouse.click(*centre(page, 3, 3), button="right")
    expect(page.get_by_role("menu", name="frame menu")).to_be_visible()
    assert painted(page) == {}
    page.keyboard.press("Escape")
    expect(page.get_by_role("menu")).to_have_count(0)

    page.mouse.move(*centre(page, 3, 3))
    page.mouse.down(button="right")
    page.mouse.move(*centre(page, 5, 3), steps=4)
    page.mouse.up(button="right")
    assert painted(page) == {(3, 3): (0, 0, 0, 0), (4, 3): (0, 0, 0, 0), (5, 3): (0, 0, 0, 0)}
    expect(page.get_by_role("menu")).to_have_count(0)

    page.locator(".edit-options .pills button", has_text=re.compile(r"^2$")).click()
    page.mouse.click(*centre(page, 8, 8))
    assert {p for p, c in painted(page).items() if c == RED} == {(8, 8), (9, 8), (8, 9), (9, 9)}

    page.locator(".edit-options .pills button", has_text="erase").click()
    page.mouse.click(*centre(page, 8, 8))
    assert {p for p, c in painted(page).items() if c == (0, 0, 0, 0)} >= {
        (8, 8),
        (9, 8),
        (8, 9),
        (9, 9),
    }


def test_the_square_brackets_step_the_pencils_size_and_stop_at_its_ends(workbench, page, tmp_path):
    open_pencil(workbench, page, tmp_path)
    page.keyboard.press("]")
    page.mouse.click(*centre(page, 2, 2))
    assert set(painted(page)) == {(2, 2), (3, 2), (2, 3), (3, 3)}

    for _ in range(5):
        page.keyboard.press("]")
    page.mouse.click(*centre(page, 9, 9))  # four wide reaches one pixel up and left
    assert {(x, y) for x, y in painted(page) if x >= 8} == {
        (x, y) for x in range(8, 12) for y in range(8, 12)
    }

    for _ in range(5):
        page.keyboard.press("[")
    page.mouse.click(*centre(page, 5, 13))
    assert {(x, y) for x, y in painted(page) if y >= 13} == {(5, 13)}


def test_the_picker_and_alt_take_the_colour_of_the_pixel_under_the_pointer(
    workbench, page, tmp_path
):
    open_pencil(workbench, page, tmp_path)
    swatch = page.locator(".edit-options .color-box")
    expect(swatch).to_have_attribute("title", "#ff3b30")

    page.keyboard.press("i")
    expect(page.locator(".edit-options .tool-name")).to_have_text("picker")
    page.mouse.click(*centre(page, 2, 2))
    expect(swatch).to_have_attribute("title", "#2060c0")
    assert painted(page) == {}  # looking is not drawing

    page.keyboard.press("p")
    swatch.click()
    page.locator(".color-pop").get_by_label("hex").fill("#00ff00")
    page.keyboard.press("Escape")
    expect(swatch).to_have_attribute("title", "#00ff00")
    page.mouse.click(*centre(page, 4, 4))
    page.keyboard.down("Alt")
    page.mouse.click(*centre(page, 2, 2))
    page.keyboard.up("Alt")
    expect(swatch).to_have_attribute("title", "#2060c0")


def test_the_colour_picker_offers_the_frames_colours_sliders_and_the_last_ones_picked(
    workbench, page, tmp_path
):
    open_pencil(workbench, page, tmp_path)
    swatch = page.locator(".edit-options .color-box")
    swatch.click()
    pop = page.locator(".color-pop")
    expect(pop).to_be_visible()
    # The frame is one flat blue, so that is all "in this frame" offers.
    frame_colours = pop.locator(".color-side .color-chip")
    expect(frame_colours).to_have_count(1)
    frame_colours.first.click()
    expect(swatch).to_have_attribute("title", "#2060c0")
    expect(pop.get_by_label("hex")).to_have_value("#2060c0")

    # Value down by ten from the keyboard; its number follows, the hue stays.
    hue = pop.get_by_role("slider", name="hue", exact=True)
    before = hue.get_attribute("aria-valuenow")
    value = pop.get_by_role("slider", name="value", exact=True)
    value.focus()
    page.keyboard.press("Shift+ArrowDown")
    expect(pop.get_by_label("V", exact=True)).to_have_value("65")
    assert hue.get_attribute("aria-valuenow") == before

    # R/G/B sliders show the same colour as numbers.
    pop.get_by_role("button", name="RGB").click()
    expect(pop.get_by_role("slider", name="red")).to_be_visible()

    picked = swatch.get_attribute("title")
    page.keyboard.press("Escape")
    expect(pop).to_have_count(0)
    swatch.click()
    expect(page.locator(".color-pop > .color-chips .color-chip").first).to_have_attribute(
        "title", picked
    )


def test_the_picker_offers_the_shades_around_the_pointer_in_the_bar_and_a_tray(
    workbench, page, tmp_path
):
    def noisy(n):
        im = Image.new("RGBA", (SIDE, SIDE), BLUE)
        for i in range(
            12
        ):  # twelve blues a step apart along the top row, and one white far from them all
            im.putpixel((i, 0), (32, 96, 192 + i, 255))
        im.putpixel((15, 15), (255, 255, 255, 255))
        return im

    import_set(workbench, tmp_path, noisy, count=2, name="imp", prefix="px")
    open_stage(page, workbench, "edit")
    page.wait_for_function(
        "document.querySelector('canvas.pixels') && document.querySelector('canvas.pixels').width === 16"
    )
    page.keyboard.press("i")
    bar = page.locator(".edit-options")
    expect(bar.locator(".option-hint")).to_contain_text("point at a pixel")

    page.mouse.move(
        *centre(page, 5, 1)
    )  # the flat blue under the top row: the twelve near it, not the white
    expect(bar.locator(".shade-row > .shade-chip")).to_have_count(10)
    expect(bar.locator(".shade-more")).to_have_text(
        re.compile(r"\+2 more")
    )  # twelve shades, less the ten in the bar

    bar.locator(".shade-more").click()
    tray = page.locator(".shade-tray")
    expect(tray.locator(".shade-cell")).to_have_count(12)
    expect(tray.locator(".shade-chip.under")).to_have_count(1)

    tray.locator(".shade-cell").nth(5).locator(".shade-chip").click()
    expect(tray).to_have_count(0)
    expect(bar.locator(".color-box")).to_have_attribute(
        "title", "#2060c6"
    )  # lightest first, so the sixth is 203 - 5


def test_the_grid_shows_from_eight_times_and_the_real_size_and_the_readout(
    workbench, page, tmp_path
):
    open_pencil(workbench, page, tmp_path)
    grid = page.locator(".pixel-grid")
    zoom = page.locator(".edit-viewport .zoom-label")
    expect(grid).to_have_count(1)  # a small frame fits at a large zoom

    page.keyboard.press("#")
    expect(grid).to_have_count(0)
    page.locator(".zoom-box .gridtoggle").click()  # the zoom box's own switch
    expect(grid).to_have_count(1)

    page.mouse.move(*centre(page, 6, 8))
    expect(page.locator(".hud-chip.readout")).to_have_text(re.compile(r"x 6 · y 8 · 2060c0"))

    page.get_by_role("button", name="1:1").click()
    expect(zoom).to_have_text("100%")
    expect(grid).to_have_count(0)  # too small to tell the pixels apart

    page.keyboard.press("0")
    expect(grid).to_have_count(1)
    assert (
        int(zoom.inner_text().rstrip("%")) % 100 == 0
    )  # whole zooms, so every pixel is the same size
