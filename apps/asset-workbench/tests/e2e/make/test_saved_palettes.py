"""Saved palettes on the page (canvas 2026-11-16, LA): generate's palette fold fills its colours
from one and saves the colours it shows as one, the colour box lists them, and settings ›
palettes imports, renames and removes one."""

from __future__ import annotations

import json
import re

import pytest
from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_stage, seed_prompts

FOX = [
    {"hex": "#e8c4aa", "name": "skin"},
    {"hex": "#be281e", "name": "coat"},
    {"hex": "#281e32"},
]


def _palette_fold(page, workbench):
    """Generate's palette fold, open and switched on."""
    choose_pipeline(workbench)
    seed_prompts(workbench, 2)
    open_stage(page, workbench, "generate")
    page.get_by_role("button", name=re.compile(r"^palette\s+off")).click()
    panel = page.get_by_role("group", name="palette")
    panel.get_by_text("use a palette").click()
    return panel


@pytest.mark.allow_problems  # the name taken is refused on purpose, and checked below
def test_a_saved_palette_fills_the_fold_and_the_colours_shown_are_saved_as_one(workbench, page):
    status, _ = post_json(workbench.base, "/palettes/save", {"name": "fox girl", "colours": FOX})
    assert status == 200
    panel = _palette_fold(page, workbench)

    panel.get_by_role("button", name="saved palettes").click()
    page.get_by_role("menuitem", name=re.compile(r"^fox girl")).click()
    expect(panel.get_by_text("3 colours", exact=True)).to_be_visible()
    expect(panel.get_by_role("button", name=re.compile(r"^colour \d"))).to_have_count(3)
    expect(panel.get_by_role("button", name="colour 2 #be281e")).to_be_visible()

    # One colour off, and the two left kept as a palette of their own.
    panel.locator(".palette-colour").nth(2).hover()  # its × shows while pointed at
    panel.get_by_role("button", name="remove colour 3").click()
    panel.get_by_role("button", name="saved palettes").click()
    page.get_by_role("menuitem", name="save these colours…").click()
    dialog = page.get_by_role("dialog", name="save as a palette")
    dialog.get_by_label("palette name").fill("fox girl")
    dialog.get_by_role("button", name="save", exact=True).click()
    # A name another palette has is refused, and the dialog stays for another.
    expect(page.get_by_text("a palette is already called fox girl")).to_be_visible()
    dialog.get_by_label("palette name").fill("fox, two colours")
    dialog.get_by_role("button", name="save", exact=True).click()
    expect(dialog).to_have_count(0)

    kept = {p["name"]: p for p in get_json(workbench.base, "/palettes.json")["palettes"]}
    assert [c["hex"] for c in kept["fox, two colours"]["colours"]] == ["#e8c4aa", "#be281e"]
    assert kept["fox, two colours"]["made_from"] == "generate"
    assert [p.split(" ", 1)[0] + " " + p.rsplit("/", 1)[-1] for p in page.problems] == ["409 save"]


def test_the_colour_box_lists_the_saved_palettes_and_a_chip_takes_its_colour(workbench, page):
    post_json(workbench.base, "/palettes/save", {"name": "fox girl", "colours": FOX})
    panel = _palette_fold(page, workbench)
    panel.get_by_role("button", name="add a colour").click()
    panel.get_by_role("button", name="colour 1 #808080").click()

    picker = page.get_by_role("dialog", name="colour 1")
    saved = picker.get_by_role("group", name="saved palettes")
    expect(saved).to_be_visible()
    fox = saved.get_by_role("group", name="fox girl")
    expect(fox.locator(".color-chip")).to_have_count(3)
    expect(fox.get_by_role("button", name="#be281e")).to_have_attribute("title", "coat #be281e")

    fox.get_by_role("button", name="#be281e").click()
    expect(panel.get_by_role("button", name="colour 1 #be281e")).to_be_visible()


def test_with_no_palette_saved_the_colour_box_shows_no_such_section(workbench, page):
    panel = _palette_fold(page, workbench)
    panel.get_by_role("button", name="add a colour").click()
    panel.get_by_role("button", name="colour 1 #808080").click()
    picker = page.get_by_role("dialog", name="colour 1")
    expect(picker.get_by_role("slider", name="saturation and value")).to_be_visible()
    expect(picker.get_by_role("group", name="saved palettes")).to_have_count(0)


def test_settings_lists_the_palettes_and_imports_renames_and_removes_one(workbench, page):
    page.goto(f"{workbench.base}/#/settings/palettes")
    dialog = page.locator(".dialog.settings.large")
    expect(dialog.get_by_text("no saved palettes yet")).to_be_visible()

    extracted = {"name": "fox-girl", "colors": [{"hex": c["hex"]} for c in FOX]}
    dialog.get_by_label("a palette file to import").set_input_files(
        files=[
            {
                "name": "fox-girl.json",
                "mimeType": "application/json",
                "buffer": json.dumps(extracted).encode(),
            }
        ]
    )
    rows = dialog.get_by_role("group", name="saved palettes")
    expect(rows.get_by_text("fox-girl", exact=True)).to_be_visible()
    expect(rows.get_by_text("3 colours · extract-palette: fox-girl.json")).to_be_visible()

    rows.get_by_role("button", name="rename fox-girl").click()
    asked = page.get_by_role("dialog", name="rename the palette")
    asked.get_by_label("palette name").fill("vixen")
    asked.get_by_role("button", name="rename", exact=True).click()
    expect(rows.get_by_text("vixen", exact=True)).to_be_visible()

    rows.get_by_role("button", name="remove vixen").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove palette").click()
    expect(dialog.get_by_text("no saved palettes yet")).to_be_visible()
    assert get_json(workbench.base, "/palettes.json") == {"palettes": []}
