"""One animate block on the sheet and the scene (canvas MLVWGWDS26dGAm4NevsYAT, U + V1): the view row
under each player (speed, zoom, onion skin, pixel grid, behind), the hold of the position in view on
both, and the scene's what plays, loop seam and preview file, the sheet's own."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_set, dot_sheet
from e2e.frames.test_compose_layers_strip import add, settled
from e2e.frames.test_compose_sheet import store


def zoom_to(bar, label):
    button = bar.get_by_role("group", name="zoom").get_by_role("button", name=label)
    button.click()
    expect(button).to_have_attribute("aria-pressed", "true")


def width_of(locator):
    """The width a picture is drawn at, as its style says."""
    return float(re.search(r"width: ([\d.]+)px", locator.get_attribute("style")).group(1))


def test_the_sheets_player_has_the_view_row_and_holds_a_position(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(6)], "slide")
    open_stage(page, workbench, "animate")
    bar = page.locator(".player").get_by_role("toolbar", name="playback")
    for group in ("speed", "zoom", "behind"):
        expect(bar.get_by_role("group", name=group)).to_be_visible()
    bar.get_by_role("group", name="speed").get_by_role("button", name="2×").click()
    expect(
        bar.get_by_role("group", name="speed").get_by_role("button", name="2×")
    ).to_have_attribute("aria-pressed", "true")

    # Zoom: 2× draws the frame twice as wide as 1×.
    picture = page.locator(".player .anim-pic")
    zoom_to(bar, "1×")
    one = width_of(picture)
    zoom_to(bar, "2×")
    expect(picture).to_have_attribute("style", re.compile(rf"width: {one * 2:g}px"))

    # Behind dark, and the onion skin: the frame before, under the one in view.
    bar.get_by_role("group", name="behind").get_by_role("button", name="dark").click()
    expect(page.locator(".player .checker")).to_have_class(re.compile(r"anim-behind-dark"))
    panel = page.get_by_role("group", name="what plays", exact=True)
    expect(page.locator(".anim-onion")).to_have_count(0)
    bar.get_by_text("onion skin").click()
    # A click on what plays pauses there (and takes the focus off the switch, for the keys).
    panel.locator(".seq-seg").nth(2).click()
    expect(page.locator(".player .count")).to_have_text("3 / 6")
    expect(page.locator(".anim-onion")).to_have_count(1)

    # The hold of the position in view writes the holds knob, counted from 1.
    holds = page.get_by_label("holds", exact=True)
    field = page.get_by_role("textbox", name="position 3 plays")
    expect(field).to_have_attribute("placeholder", "83")
    page.keyboard.press("h")
    expect(holds).to_have_value("3=166")
    expect(field).to_have_value("166")
    page.keyboard.press("Shift+H")
    expect(holds).to_have_value("")
    field.fill("400")
    expect(holds).to_have_value("3=400")
    expect(page.locator(".anim-sum")).to_contain_text("6 played")


def test_the_scene_plays_as_the_sheet_does(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    store(workbench, "glide", fps=10)
    open_stage(page, workbench, "compose")

    # The view row, with what a drag does at its end.
    bar = page.locator(".compose-main").get_by_role("toolbar", name="playback")
    for group in ("speed", "zoom", "behind", "what dragging on the preview does"):
        expect(bar.get_by_role("group", name=group)).to_be_visible()
    box = page.locator(".cp-box")
    zoom_to(bar, "1×")
    one = width_of(box)
    zoom_to(bar, "2×")
    expect(box).to_have_attribute("style", re.compile(rf"width: {one * 2:g}px"))

    # What plays, the sheet's timeline, over the scene's own rows.
    panel = page.get_by_role("group", name="what plays", exact=True)
    expect(panel.locator(".seq-seg")).to_have_count(8)
    expect(panel.locator(".seq-caption")).to_contain_text("8 played · 800 ms")
    panel.locator(".seq-seg").nth(3).click()
    expect(bar.locator(".count")).to_have_text("4 / 8")

    # Onion skin: the position before, faintly under the one in view.
    expect(page.locator(".cp-onion")).to_have_count(0)
    bar.get_by_text("onion skin").click()
    expect(page.locator(".cp-onion")).to_have_count(1)

    # A held position is marked on what plays.
    field = page.get_by_role("textbox", name="position 4 plays")
    field.fill("300")
    expect(panel.locator(".seq-seg.held")).to_have_count(1)
    expect(panel.locator(".seq-caption")).to_contain_text("8 played · 1000 ms")

    # The loop jumps from the last position back to the first: the sheet's seam card.
    card = page.get_by_role("group", name="loop seam")
    expect(card).to_contain_text("position 8 to 1")
    expect(card.get_by_role("button", name="play there and back")).to_have_count(0)
    card.get_by_role("button", name="show the seam").click()
    expect(bar.locator(".count")).to_have_text("8 / 8")
    card.get_by_role("button", name="it is fine").click()
    expect(card).to_have_count(0)

    # The preview file's knobs are the sheet's: a gif's colours too.
    page.locator(".compose-file summary").click()
    expect(page.get_by_role("textbox", name="colors")).to_be_visible()
    expect(
        page.locator(".compose-file").get_by_role("button", name=re.compile("^write"))
    ).to_have_count(0)


def test_the_scenes_inspector_counts_positions_from_1(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [30, 60], "spark")
    dot_sheet(workbench, tmp_path, [30, 40, 50], "hero")
    store(workbench, "walk", fps=8)
    open_stage(page, workbench, "compose")
    add(page, "spark")

    inspector = page.locator(".compose-inspector")
    expect(page.get_by_role("button", name="position 1: follows the hand")).to_be_visible()
    inspector.get_by_role("button", name="once", exact=True).click()
    start = inspector.get_by_role("textbox", name="from position")
    expect(start).to_have_value("1")
    start.fill("2")
    settled(page, workbench, lambda layers: bool(layers) and layers[0].get("at") == 1)

    inspector.get_by_role("button", name="pin", exact=True).click()
    shows = inspector.get_by_role("combobox", name="position 1 shows")
    expect(shows).to_contain_text("frame 1")
