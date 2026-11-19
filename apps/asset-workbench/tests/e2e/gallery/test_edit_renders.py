"""Edit… on renders, saying what to change (canvas G2; TODO canvas 2026-11-18, E1): chosen
pictures through a pipeline that takes a picture, with an instruction; what comes back lands in the gallery as `<label> · edited`, linked
to the render it was made from. The dialog shows no results (gaps canvas 6B): they wait in assets,
to review, under a band that names what they were made from. The fake ComfyUI answers every edit."""

from __future__ import annotations

import re

from conftest import get_json
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.conftest import render_options, reopen
from e2e.gallery.test_add_to_catalog import _gallery


def test_two_chosen_renders_are_edited_from_the_selection_bar(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(0).click()
    page.locator(".gallery-tile").nth(1).click()
    page.get_by_role("group", name="selected images").get_by_role("button", name="more").click()
    page.get_by_role("menuitem", name="edit…").click()

    dialog = page.get_by_role("dialog", name="edit 2 renders with a pipeline")
    # Only a pipeline that takes a picture is offered.
    expect(dialog.get_by_role("button", name="render 8 edits")).to_be_disabled()
    dialog.get_by_role("button", name="seen from behind").click()
    expect(dialog.get_by_label("instruction")).to_have_value(re.compile("seen from behind"))
    render_options(dialog).get_by_role("group", name="seeds each").get_by_role(
        "button", name="2"
    ).click()
    dialog.get_by_role("button", name="render 4 edits").click()

    expect(dialog).to_have_count(0)
    # Once the renders are ready, the toast's button leads to the results: assets, to review, one
    # group under its band. (Opened while they render, assets lists what had landed by then.)
    reopen(page, "see the edits…", said="the renders are ready")
    expect(page).to_have_url(re.compile(r"#/assets\?.*state=to_review"))
    band = page.locator(".source-group")
    expect(band.locator(".gallery-tile")).to_have_count(4, timeout=20000)
    expect(band.locator(".group-head")).to_contain_text("edits of 2 pictures")
    expect(band.locator(".group-head")).to_contain_text("seen from behind")
    expect(dialog).to_have_count(0)
    images = get_json(workbench.base, "/generate/images.json")["images"]
    edits = [i for i in images if "edited" in (i.get("tags") or [])]
    assert len(edits) == 4
    assert all(i["label"].endswith(" · edited") for i in edits)
    assert len({i["edit"]["image"] for i in edits}) == 2


def test_one_render_is_edited_from_its_menu_starting_from_its_seed(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(2).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="edit…").click()

    dialog = page.get_by_role("dialog", name="edit 1 render with a pipeline")
    same = render_options(dialog).get_by_role("checkbox", name=re.compile("start from its seed"))
    expect(same).to_be_checked()
    seed = int(re.search(r"\((\d+)\)", same.locator("xpath=..").inner_text()).group(1))
    dialog.get_by_label("instruction").fill("the same character holding a staff")
    render_options(dialog).get_by_role("group", name="seeds").get_by_role(
        "button", name="1"
    ).click()
    dialog.get_by_role("button", name="render 1 edit").click()

    reopen(page, "see the edits…", said="the renders are ready")
    band = page.locator(".source-group")
    expect(band.locator(".gallery-tile")).to_have_count(1, timeout=20000)
    expect(band.locator(".group-head")).to_contain_text("the same character holding a staff")
    images = get_json(workbench.base, "/generate/images.json")["images"]
    (edit,) = [i for i in images if "edited" in (i.get("tags") or [])]
    assert edit["seed"] == seed
    assert edit["edit"]["instruction"] == "the same character holding a staff"

    # Again, with changes: the dialog on the same picture, its words filled in to change.
    again = band.get_by_role("button", name="again, with changes…")
    expect(again).to_be_enabled()
    again.click()
    expect(dialog.get_by_label("instruction")).to_have_value("the same character holding a staff")
