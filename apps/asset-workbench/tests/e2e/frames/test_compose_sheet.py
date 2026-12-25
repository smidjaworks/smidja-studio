"""Compose on the saved sheet: the base is one of its animations, at that animation's timing, and
another set's sheet animation is a layer that keeps its own."""

from __future__ import annotations

import re

from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import open_set_tab, open_stage
from e2e.frames.test_animate_seam import dot_set, dot_sheet


def store(workbench, name, **knobs):
    status, stored = post_json(
        workbench.base, "/build/animate/save", {"name": name, "knobs": knobs}
    )
    assert status == 200, stored


def test_compose_rides_a_sheet_animation_and_adds_another_sheets_animation(
    workbench, page, tmp_path
):
    dot_sheet(workbench, tmp_path, [20, 40, 60], "sword")
    store(workbench, "swing", fps=10)
    dot_sheet(workbench, tmp_path, [20, 30, 40, 50], "hero")
    store(workbench, "walk", fps=8)
    store(workbench, "idle", fps=4, frames=[0, 1])

    open_stage(page, workbench, "compose")
    base = page.get_by_role("combobox", name=re.compile(r"^on hero ›"))
    expect(base).to_contain_text("walk")
    expect(page.locator(".compose-timing")).to_contain_text("walk's own · 4 · 8 fps · loops")
    expect(page.get_by_role("spinbutton", name="fps")).to_have_count(0)

    page.get_by_role("button", name="+ layer", exact=True).click()
    expect(page.get_by_role("tab", name="sheets")).to_have_attribute("aria-selected", "true")
    swords = page.get_by_role("group", name="sword")
    swords.get_by_role("option", name=re.compile(r"^swing")).click()
    expect(page.locator(".cs-foot")).to_contain_text("sword › swing: its own frames and timing")
    page.locator(".cs-foot").get_by_role("button", name="add layer").click()
    swing = page.locator(".layer-row").filter(has_text="swing")
    expect(swing.locator(".layer-pick")).to_have_attribute("title", "sword › swing")
    expect(page.locator(".compose-inspector")).to_contain_text("it plays at its own milliseconds")

    base.click()
    page.get_by_role("option", name=re.compile(r"^idle")).click()
    expect(page.locator(".layer-row.base")).to_contain_text("hero › idle · 2")
    expect(page.locator(".compose-timing")).to_contain_text("idle's own · 2 · 4 fps")


def test_compose_without_a_sheet_sends_you_back_to_the_sheet(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [20, 40], "bare")
    open_stage(page, workbench, "compose")
    note = page.get_by_role("note").filter(has_text="a scene is made on a sheet")
    expect(note).to_be_visible()
    note.get_by_role("button", name="back to the sheet").click()
    expect(page.get_by_role("button", name=re.compile(r"^save sheet"))).to_be_visible()


def test_a_held_position_plays_longer_in_the_scene_only(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [20, 30, 40, 50], "hero")
    store(workbench, "walk", fps=8)

    open_stage(page, workbench, "compose")
    # A gif keeps hundredths of a second: 125 ms plays 130.
    expect(page.locator(".compose .stage-head")).to_contain_text("4 positions · 520 ms")
    field = page.get_by_role("textbox", name="position 1 plays")
    expect(field).to_have_attribute("placeholder", "125")
    field.fill("400")
    expect(page.locator(".tl-hold.on")).to_have_text("400 ms")
    expect(page.locator(".compose .stage-head")).to_contain_text("4 positions · 790 ms")
    expect(page.locator(".compose-timing")).to_contain_text("1 position held here")
    # The sheet's own animation keeps its timing.
    expect(page.locator(".compose-timing")).to_contain_text("walk's own · 4 · 8 fps")

    page.locator(".tl-hold").nth(2).click()
    page.keyboard.press("h")
    expect(page.locator(".tl-hold.on")).to_have_count(2)
    expect(page.locator(".tl-hold").nth(2)).to_have_text("250 ms")
    page.keyboard.press("Shift+H")
    expect(page.locator(".tl-hold.on")).to_have_count(1)
    page.keyboard.press("Control+z")
    expect(page.locator(".tl-hold.on")).to_have_count(2)


def test_a_layer_still_to_be_sent_goes_before_another_set_opens(workbench, page, tmp_path):
    """The layers are sent a moment after a change: with another set opened in that moment, they
    were once written into that set's scene."""
    dot_sheet(workbench, tmp_path, [20, 40, 60], "sword")
    store(workbench, "swing", fps=10)
    dot_sheet(workbench, tmp_path, [20, 30, 40, 50], "hero")
    store(workbench, "walk", fps=8)

    open_stage(page, workbench, "compose")
    page.get_by_role("button", name="+ layer", exact=True).click()
    page.get_by_role("group", name="sword").get_by_role(
        "option", name=re.compile(r"^swing")
    ).click()
    sent = []
    page.on("request", lambda one: sent.append((one.method, one.url)))
    page.locator(".cs-foot").get_by_role("button", name="add layer").click()
    open_set_tab(page, "sword")

    changes = [url.rsplit("/build/", 1)[-1] for method, url in sent if method in ("PUT", "POST")]
    assert changes.index("compose/layers") < changes.index("frames/open"), changes
    scenes = workbench.project / "out" / "compose"
    assert (scenes / "hero.json").is_file() and not (scenes / "sword.json").exists()
