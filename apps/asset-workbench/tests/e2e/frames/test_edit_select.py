"""Edit's selection, as in Photoshop: the section's rules pick the sprite's edge (a band, the pixels unlike
the one further in, or the ring outside it), the magic wand a colour region and the lasso a loop; shift
adds and alt takes away; one action works on what is held, Del erases it, ctrl+d or the chip's ✕ drops it,
and while it is held every tool paints inside it."""

from __future__ import annotations

from conftest import open_section
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage

SIDE = 16
CLEAR = (0, 0, 0, 0)
OUTLINE = (40, 28, 52, 255)
FILL = (214, 120, 70, 255)
FRINGE = (96, 200, 90, 255)
RED = (255, 59, 48, 255)  # the colour the page starts with


def sprite(n):
    """An 8x8 square drawn with a dark outline round an orange fill, and a green column of fringe on its
    right: x 4-12, y 4-11 opaque, so its edge is a 9x8 rectangle's."""
    image = Image.new("RGBA", (SIDE, SIDE), CLEAR)
    for y in range(4, 12):
        for x in range(4, 12):
            image.putpixel((x, y), OUTLINE if x in (4, 11) or y in (4, 11) else FILL)
        image.putpixel((12, y), FRINGE)
    return image


def open_selection(workbench, page, tmp_path, count=1):
    import_set(workbench, tmp_path, sprite, count=count, name="imp", prefix="sq")
    open_stage(page, workbench, "edit")
    page.wait_for_function(
        f"document.querySelector('canvas.pixels') && document.querySelector('canvas.pixels').width === {SIDE}"
    )
    panel = page.locator(".edit-panel")
    open_section(panel, "selection")
    return panel


def shown(page):
    """Every pixel of the frame on the canvas, by (x, y)."""
    data = page.evaluate(
        f"() => Array.from(document.querySelector('canvas.pixels').getContext('2d').getImageData(0, 0, {SIDE}, {SIDE}).data)"
    )
    return {(i % SIDE, i // SIDE): tuple(data[i * 4 : i * 4 + 4]) for i in range(SIDE * SIDE)}


def select(panel, mode, width=1, keep=None):
    panel.get_by_role("group", name="pick by").get_by_role("button", name=mode, exact=True).click()
    panel.get_by_label("width").fill(str(width))
    if keep is not None:
        panel.get_by_label("keep outline colour").set_checked(keep)
    button = panel.get_by_role("button", name=f"select by {mode}")
    expect(button).to_contain_text("applies to this frame")
    button.click()


def chip(page):
    """The canvas chip's count; the chip's ✕ is its other button."""
    return page.locator(".hud-chip.selected button").first


def at(page, x, y):
    """Where on screen the middle of pixel (x, y) of the frame is."""
    box = page.locator("canvas.pixels").bounding_box()
    return box["x"] + (x + 0.5) * box["width"] / SIDE, box["y"] + (y + 0.5) * box["height"] / SIDE


def tool(page, key, name):
    page.evaluate(
        "document.activeElement && document.activeElement.blur()"
    )  # a key typed into a field is the field's
    page.keyboard.press(key)
    expect(page.locator(".edit-options .tool-name")).to_have_text(name)


def loop(page, corners, modifier=None):
    """A lasso drag through `corners` (frame pixels) and back to the first."""
    if modifier:
        page.keyboard.down(modifier)
    page.mouse.move(*at(page, *corners[0]))
    page.mouse.down()
    for corner in corners[1:] + corners[:1]:
        page.mouse.move(*at(page, *corner), steps=6)
    page.mouse.up()
    if modifier:
        page.keyboard.up(modifier)


def ants(page):
    return page.locator(".selection-ants path.ants-over")


def test_the_band_is_the_sprites_edge_as_wide_as_asked(workbench, page, tmp_path):
    panel = open_selection(workbench, page, tmp_path)
    select(panel, "band", 1)
    expect(chip(page)).to_have_text("30 px selected")
    select(panel, "band", 2)
    expect(chip(page)).to_have_text("52 px selected")
    # The selection tab says it on hover, and its dot is lit while pixels are held.
    tab = panel.get_by_role("tab", name="selection", exact=True)
    expect(tab).to_have_attribute("title", "52 px · band · pixels selected on this frame")
    expect(tab.locator(".ptabs-dot.info")).to_have_count(1)
    page.keyboard.press("Escape")
    expect(chip(page)).to_have_count(0)


def test_mismatch_keeping_the_outline_colour_takes_the_fringe_and_erase_clears_it_undoably(
    workbench, page, tmp_path
):
    panel = open_selection(workbench, page, tmp_path)
    # Unlike the pixel further in: the dark outline is always unlike the fill, so it is taken too.
    select(panel, "mismatch", 1, keep=False)
    expect(chip(page)).to_have_text("24 px selected")
    # Kept out, the outline's colour leaves the fringe beside it; its two corners have nothing further in.
    select(panel, "mismatch", 1, keep=True)
    expect(chip(page)).to_have_text("6 px selected")
    expect(panel.locator(".selection-keep .panel-meta")).to_have_text("#281c34")
    # Its tallest, the section still leaves the panel without a scrollbar.
    assert panel.evaluate("el => el.scrollHeight <= el.clientHeight + 1")

    before = shown(page)
    page.keyboard.press("Delete")
    after = shown(page)
    gone = {p for p in before if before[p] != after[p]}
    assert gone == {(12, y) for y in range(5, 11)}
    assert all(after[p][3] == 0 for p in gone)

    page.keyboard.press("Control+z")
    assert shown(page) == before


def test_fill_on_the_outside_ring_draws_a_new_outline_and_darker_shades_the_band(
    workbench, page, tmp_path
):
    panel = open_selection(workbench, page, tmp_path)
    select(panel, "outside", 1)
    expect(chip(page)).to_have_text("34 px selected")
    panel.get_by_role("button", name="fill", exact=True).click()
    now = shown(page)
    assert now[(3, 6)] == RED and now[(13, 6)] == RED and now[(6, 3)] == RED
    assert now[(3, 3)] == CLEAR  # a corner is not a 4-neighbour of the sprite
    assert now[(6, 6)] == FILL

    select(panel, "band", 1)
    # The ring just drawn is the sprite's edge now.
    expect(chip(page)).to_have_text("34 px selected")
    panel.get_by_role("button", name="darker").click()
    darker = shown(page)
    assert darker[(3, 6)][0] < RED[0] and darker[(3, 6)][3] == 255
    assert darker[(4, 6)] == OUTLINE  # one step in: not selected


def test_while_a_selection_is_held_the_tools_paint_inside_it_only_and_anywhere_without_one(
    workbench, page, tmp_path
):
    panel = open_selection(workbench, page, tmp_path)
    select(panel, "mismatch", 1, keep=True)
    tool(page, "p", "pencil")
    page.mouse.click(*at(page, 7, 7))  # the fill, not selected
    page.mouse.click(*at(page, 12, 7))  # the fringe, selected
    now = shown(page)
    assert now[(7, 7)] == FILL
    assert now[(12, 7)] == RED

    page.keyboard.press("Control+d")
    expect(chip(page)).to_have_count(0)
    page.mouse.click(*at(page, 7, 7))
    assert shown(page)[(7, 7)] == RED


def test_the_selection_stays_through_other_tools_and_a_colour_and_the_chips_x_drops_it(
    workbench, page, tmp_path
):
    panel = open_selection(workbench, page, tmp_path)
    select(panel, "band", 1)
    expect(ants(page)).to_have_count(1)
    for key, name in (
        ("b", "restore brush"),
        ("c", "colour brush"),
        ("p", "pencil"),
        ("i", "picker"),
    ):
        tool(page, key, name)
        expect(chip(page)).to_have_text("30 px selected")
        expect(ants(page)).to_have_count(1)

    page.locator(".hud-chip.selected button.deselect").click()
    expect(chip(page)).to_have_count(0)
    expect(ants(page)).to_have_count(0)
    tab = panel.get_by_role("tab", name="selection", exact=True)
    expect(tab).to_have_attribute("title", "none · band 1px")
    expect(tab.locator(".ptabs-dot")).to_have_count(0)


def test_the_magic_wand_selects_a_colour_region_shift_adds_alt_takes_and_del_erases_it(
    workbench, page, tmp_path
):
    open_selection(workbench, page, tmp_path)
    tool(page, "w", "magic wand")
    page.mouse.click(*at(page, 12, 7))
    expect(chip(page)).to_have_text("8 px selected")  # the fringe column
    page.keyboard.down("Shift")
    page.mouse.click(*at(page, 4, 7))
    page.keyboard.up("Shift")
    expect(chip(page)).to_have_text("36 px selected")  # and the outline ring: 8 + 28
    page.keyboard.down("Alt")
    page.mouse.click(*at(page, 12, 7))
    page.keyboard.up("Alt")
    expect(chip(page)).to_have_text("28 px selected")
    # A click on see-through picks nothing, so a new selection there drops what was held.
    page.mouse.click(*at(page, 1, 1))
    expect(chip(page)).to_have_count(0)

    page.mouse.click(*at(page, 12, 7))
    page.keyboard.press("Delete")
    now = shown(page)
    assert all(now[(12, y)] == CLEAR for y in range(4, 12))
    assert now[(11, 7)] == OUTLINE


def test_the_lasso_selects_what_its_loop_encloses_and_arrows_nudge_it(workbench, page, tmp_path):
    open_selection(workbench, page, tmp_path)
    tool(page, "l", "lasso")
    loop(page, [(6, 6), (10, 6), (10, 10), (6, 10)])
    expect(chip(page)).to_have_text("16 px selected")  # the centres from 6.5 to 9.5 each way
    loop(page, [(1, 1), (3, 1), (3, 3), (1, 3)], "Shift")
    expect(chip(page)).to_have_text("20 px selected")
    loop(page, [(6, 6), (8, 6), (8, 8), (6, 8)], "Alt")
    expect(chip(page)).to_have_text("16 px selected")

    page.keyboard.press("Control+Shift+I")
    expect(chip(page)).to_have_text(f"{SIDE * SIDE - 16} px selected")
    page.keyboard.press("Control+Shift+I")
    first = ants(page).get_attribute("d")
    page.keyboard.press("ArrowRight")
    expect(chip(page)).to_have_text("16 px selected")
    expect(
        page.locator(".hud-chip", has_text="frame 1 / 1")
    ).to_be_visible()  # it moved the selection, not the frame
    assert ants(page).get_attribute("d") != first


def test_alt_with_the_colour_brush_picks_a_colour(workbench, page, tmp_path):
    open_selection(workbench, page, tmp_path)
    tool(page, "c", "colour brush")
    page.keyboard.down("Alt")
    expect(page.locator(".edit-options .tool-name")).to_have_text("picker")
    page.mouse.click(*at(page, 12, 7))
    page.keyboard.up("Alt")
    expect(page.locator(".edit-options .tool-name")).to_have_text("colour brush")
    page.mouse.click(*at(page, 7, 7))
    assert shown(page)[(7, 7)] == FRINGE


def test_a_selection_is_made_and_used_on_every_checked_frame(workbench, page, tmp_path):
    panel = open_selection(workbench, page, tmp_path, count=2)
    page.keyboard.press("Control+a")
    panel.get_by_role("group", name="pick by").get_by_role(
        "button", name="mismatch", exact=True
    ).click()
    button = panel.get_by_role("button", name="select by mismatch")
    expect(button).to_contain_text("applies to 2 frames")
    button.click()
    expect(chip(page)).to_have_text("6 px selected")
    page.keyboard.press("Delete")
    page.keyboard.press("ArrowRight")
    expect(page.locator(".hud-chip", has_text="frame 2 / 2")).to_be_visible()
    expect(chip(page)).to_have_text("6 px selected")
    page.wait_for_function(
        "document.querySelector('canvas.pixels').getContext('2d').getImageData(12, 7, 1, 1).data[3] === 0"
    )
    assert shown(page)[(7, 7)] == FILL
