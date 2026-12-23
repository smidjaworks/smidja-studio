"""The background colour's control (canvas 2026-12-23): settings' default, generate's knob, the
bar's, the dialogs', and make moves', where the picture's own is only shown."""

from __future__ import annotations

import re

from conftest import choose, chosen, get_json, post_json, seed_prompts
from make.test_source_images import _edit_pipeline
from PIL import ImageDraw
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    eventually,
    import_set,
    open_stage,
    painted_art,
    render_options,
    rendered,
)
from e2e.gallery.test_add_to_catalog import _gallery
from e2e.gallery.test_ask_bar import _ask, _how
from e2e.gallery.test_variant import _edit


def _asked(workbench) -> list[str | None]:
    """The background each render was asked for, in the order they are held."""
    images = get_json(workbench.base, "/generate/images.json")["images"]
    return [(image["params"].get("made_with") or {}).get("backdrop") for image in images]


def test_the_default_is_set_in_settings_and_a_colour_of_ones_own_is_kept(workbench, page):
    page.goto(f"{workbench.base}/#/settings/comfyui")
    row = page.locator(".set-row").filter(has_text="background colour for sprites")
    field = chosen(row, "background colour for sprites")
    expect(field).to_have_attribute("data-value", "magenta")
    choose(row, "background colour for sprites", "green")
    eventually(lambda: get_json(workbench.base, "/settings.json")["render_backdrop"] == "green")

    choose(row, "background colour for sprites", "another colour…")
    page.get_by_label("hex").fill("#12ab34")
    eventually(lambda: get_json(workbench.base, "/settings.json")["render_backdrop"] == "#12ab34")
    expect(field).to_have_attribute("data-value", "#12ab34")


def test_generate_starts_at_the_default_and_a_choice_is_the_tabs(workbench, page):
    post_json(workbench.base, "/settings", {"render_backdrop": "green"})
    choose_pipeline(workbench)
    seed_prompts(workbench, 1)
    open_stage(page, workbench, "generate")
    setup = page.get_by_role("region", name="what and how to render")
    expect(chosen(setup, "background")).to_have_attribute("data-value", "green")
    choose(setup, "background", "white")
    page.reload()
    expect(chosen(setup, "background")).to_have_attribute("data-value", "white")
    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ image")).click()
    # The writer answers with several prompts, and their images come in one by one.
    eventually(lambda: set(_asked(workbench)) == {"white"}, seconds=20)


def test_a_prompt_that_names_its_background_switches_the_choice_off(workbench, page):
    choose_pipeline(workbench)
    seed_prompts(workbench, 1)
    # Only one prompt: where some name none, the choice still holds for those.
    rows = get_json(workbench.base, "/prompts.json")["prompts"][:1]
    rows[0]["prompt"] = "a deer on a grey background"
    status, answer = post_json(workbench.base, "/prompts/edit", {"prompts": rows})
    assert status == 200, answer
    open_stage(page, workbench, "generate")
    setup = page.get_by_role("region", name="what and how to render")
    expect(chosen(setup, "background")).to_be_disabled()
    expect(setup).to_contain_text("the prompt names its own background")


def test_the_bar_asks_for_the_default(workbench, page, tmp_path):
    _edit_pipeline(workbench, tmp_path)
    _gallery(workbench, page)
    bar = _ask(page, 0)
    panel = _how(page, bar)
    expect(chosen(panel, "background")).to_have_attribute("data-value", "magenta")
    bar.get_by_role("textbox").fill("holding a staff")
    bar.get_by_role("textbox").press("Enter")
    eventually(lambda: "magenta" in _asked(workbench), seconds=20)


def test_a_preset_that_changes_a_part_keeps_the_background_until_one_is_chosen(
    workbench, page, tmp_path
):
    _edit_pipeline(workbench, tmp_path)
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=generate")
    dialog, _ = _edit(page)
    options = render_options(dialog)
    presets = dialog.get_by_role("group", name="presets")
    expect(chosen(options, "background")).to_have_attribute("data-value", "magenta")
    presets.get_by_role("button", name=re.compile("^change a colour")).click()
    expect(chosen(options, "background")).to_have_attribute("data-value", "none")
    choose(options, "background", "green")
    presets.get_by_role("button", name="fix hands").click()
    expect(chosen(options, "background")).to_have_attribute("data-value", "green")


def _shaded(n: int, background=(254, 51, 229, 255), edge=(200, 90, 190, 255)):
    """Art on a colour as a model paints it: near the one asked for, and its last pixel off it."""
    art = painted_art(n, background=background)
    ImageDraw.Draw(art).rectangle((0, 0, art.width - 1, art.height - 1), outline=edge)
    return art


def test_a_frame_on_a_shaded_magenta_offers_the_settings_that_clear_it(workbench, page, tmp_path):
    import_set(workbench, tmp_path, _shaded, count=1)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    offer = panel.get_by_role("button", name="use settings for this background")
    expect(panel.get_by_text("the background is #fe33e5")).to_be_visible()
    offer.click()
    expect(offer).to_have_count(0)
    expect(panel.get_by_role("slider", name="tolerance", exact=True)).to_have_value("48")
    expect(panel.get_by_role("checkbox", name="despill faded edges")).to_be_checked()


def test_a_frame_on_white_is_offered_nothing(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=1)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    expect(panel.get_by_role("slider", name="tolerance", exact=True)).to_be_visible()
    expect(panel.get_by_role("button", name="use settings for this background")).to_have_count(0)
