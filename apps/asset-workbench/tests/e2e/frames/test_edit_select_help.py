"""Edit's selection rules in the guide's words, as background's methods are: each rule a tile with
a hover card of what it takes, the line under the tiles the chosen rule's help line with a link to
its section, and the "?" by *pick by* the selection's section."""

from __future__ import annotations

from conftest import open_section
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art

GUIDE = "/guide/docs/app-edit.html"


def open_selection(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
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


def test_a_rule_tile_s_hover_card_says_what_it_takes_and_the_caption_s_help_opens_selection(
    workbench, page, tmp_path
):
    panel = open_selection(workbench, page, tmp_path)
    tile = rule_tile(panel, "mismatch")
    assert tile.get_attribute("title") is None
    expect(tile.locator("svg.rule-glyph")).to_have_count(1)

    tile.hover()
    card = page.get_by_role("tooltip")
    expect(card.locator(".help-pop-title")).to_have_text("mismatch")
    expect(card).to_contain_text("Mismatch takes the edge pixels that look unlike")
    page.mouse.move(0, 0)
    expect(card).to_have_count(0)

    panel.get_by_role("button", name="about pick by").click()
    tip = page.get_by_role("dialog", name="pick by")
    expect(tip).to_contain_text("Selects pixels by a rule instead of by hand")
    tip.get_by_role("button", name="read more in the guide →").click()
    frame = page.get_by_role("dialog", name="the guide").locator("iframe.guide-frame")
    expect(frame).to_have_attribute("src", GUIDE + "#selection")
