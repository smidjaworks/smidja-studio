"""Edit's selection rules as background's methods are (canvas Av9UErvhCUZhjEPSGzscG4, B and S2):
each rule a tile showing this frame with what the rule would take lit, with a hover card of what it
takes; the line under the tiles the chosen rule's help line with a link to its section; the "?" by
*pick by* the selection's section. A frame with no see-through pixel greys the tiles, its card
saying why; settings › appearance's *selection tiles show* draws the rules on a sprite instead."""

from __future__ import annotations

from functools import partial

from conftest import open_section
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art

GUIDE = "/guide/docs/app-edit.html"
CUT_ART = partial(painted_art, background=(0, 0, 0, 0))


def open_selection(workbench, page, tmp_path, make=CUT_ART):
    import_set(workbench, tmp_path, make, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    open_section(panel, "selection")
    return panel


def rule_tile(panel, rule):
    return panel.get_by_role("group", name="pick by").get_by_role("button", name=rule, exact=True)


def test_the_rule_line_follows_the_rule_and_opens_its_section(workbench, page, tmp_path):
    panel = open_selection(workbench, page, tmp_path)
    section = panel.locator(".selection-section")
    expect(section.get_by_text("Band takes the sprite's edge", exact=False)).to_be_visible()

    rule_tile(panel, "outside").click()
    expect(section.get_by_text("Band takes the sprite's edge", exact=False)).to_have_count(0)
    expect(section.get_by_text("Outside takes the see-through pixels", exact=False)).to_be_visible()

    section.get_by_role("button", name="read more in the guide →").click()
    frame = page.get_by_role("dialog", name="the guide").locator("iframe.guide-frame")
    expect(frame).to_have_attribute("src", GUIDE + "#outside")


def test_a_rule_tile_shows_the_frame_and_its_take_with_a_hover_card(workbench, page, tmp_path):
    panel = open_selection(workbench, page, tmp_path)
    tile = rule_tile(panel, "mismatch")
    assert tile.get_attribute("title") is None
    # The frame small and dimmed, the take as a mask over it, on every tile.
    expect(panel.locator(".selection-section .rule-thumb img")).to_have_count(3)
    expect(panel.locator(".selection-section .rule-take")).to_have_count(3)
    expect(tile).not_to_have_attribute("aria-disabled", "true")

    tile.hover()
    card = page.get_by_role("tooltip")
    expect(card.locator(".help-pop-title")).to_have_text("mismatch")
    expect(card).to_contain_text("Mismatch takes the edge pixels that look unlike")
    expect(card.locator(".help-pop-note")).to_have_count(0)
    page.mouse.move(0, 0)
    expect(card).to_have_count(0)

    panel.get_by_role("button", name="about pick by").click()
    tip = page.get_by_role("dialog", name="pick by")
    expect(tip).to_contain_text("Selects pixels by a rule instead of by hand")
    tip.get_by_role("button", name="read more in the guide →").click()
    frame = page.get_by_role("dialog", name="the guide").locator("iframe.guide-frame")
    expect(frame).to_have_attribute("src", GUIDE + "#selection")


def test_a_frame_with_no_see_through_pixel_greys_the_tiles_and_says_why(workbench, page, tmp_path):
    panel = open_selection(workbench, page, tmp_path, make=painted_art)  # on white: nothing cut yet
    tile = rule_tile(panel, "band")
    expect(tile).to_have_attribute("aria-disabled", "true")
    tile.hover()
    card = page.get_by_role("tooltip")
    expect(card.locator(".help-pop-note.warn")).to_contain_text("no see-through pixels")


def test_selection_tiles_show_in_settings_switches_the_tiles_picture(workbench, page, tmp_path):
    panel = open_selection(workbench, page, tmp_path)
    expect(panel.locator(".selection-section .rule-thumb img")).to_have_count(3)
    expect(panel.locator(".selection-section svg.rule-glyph")).to_have_count(0)

    page.get_by_title("settings", exact=True).click()
    settings = page.locator(".dialog.settings.page")
    settings.get_by_role("tab", name="appearance").click()
    expect(settings.get_by_role("button", name="about selection tiles show")).to_be_visible()
    choice = settings.get_by_role("group", name="selection tiles show")
    expect(choice.get_by_role("button", name="your frame")).to_have_attribute(
        "aria-pressed", "true"
    )
    choice.get_by_role("button", name="the rule").click()
    settings.locator(".dialog-footer").get_by_role("button", name="close").click()
    expect(settings).to_have_count(0)

    expect(panel.locator(".selection-section svg.rule-glyph")).to_have_count(3)
    expect(panel.locator(".selection-section .rule-thumb img")).to_have_count(0)
    # Remembered: a reload keeps the rules' pictures.
    page.reload()
    open_section(page.locator(".edit-panel"), "selection")
    expect(page.locator(".edit-panel .selection-section svg.rule-glyph")).to_have_count(3)
