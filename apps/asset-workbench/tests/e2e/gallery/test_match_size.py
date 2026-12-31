"""Match size (TODO canvas 2026-11-18-b, S1 S2 S4): the edit page of one picture brings its
character to a reference picture's height or the catalog character's standing height, laid on as
it is kept; the assets' selection matches several pictures to one reference at once. Each picture
keeps its canvas and its feet."""

from __future__ import annotations

import base64
import io
import json

import pytest
from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets
from e2e.gallery.test_quick_turn import _library

BODY = (200, 110, 50, 255)


def figure(height: int) -> Image.Image:
    """A figure ``height`` tall, 20 wide, standing on row 90 of a transparent 96 x 96 picture."""
    image = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    for y in range(90 - height, 90):
        for x in range(38, 58):
            image.putpixel((x, y), BODY)
    return image


def imported(workbench, heights: dict[str, int]) -> dict[str, str]:
    """The pictures imported, by name: their ids."""
    files = []
    for name, height in heights.items():
        out = io.BytesIO()
        figure(height).save(out, "PNG")
        files.append({"name": f"{name}.png", "data": base64.b64encode(out.getvalue()).decode()})
    status, answer = post_json(workbench.base, "/assets/import", {"files": files})
    assert status == 200, answer
    return {f["name"].removesuffix(".png"): f["id"] for f in answer["files"]}


def height_of(entry: dict) -> tuple[int, int, int]:
    """The character's height in a kept picture, the row its feet stand on, and its canvas's height."""
    with Image.open(entry["file"]) as picture:
        box = picture.getchannel("A").getbbox()
        return box[3] - box[1], box[3], picture.height


def edited(workbench, label: str) -> dict:
    eventually(lambda: any(e["label"] == label for e in _library(workbench)))
    return next(e for e in _library(workbench) if e["label"] == label)


def open_editor(page, workbench, library_id: str):
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench, f"state=all&sort=oldest&edit={library_id}")
    single = page.locator(".edit-page.single")
    expect(single).to_be_visible()
    return single


def test_the_editor_matches_the_picture_to_a_reference_chosen_from_the_assets(workbench, page):
    ids = imported(workbench, {"zoomed": 64, "small": 40})
    single = open_editor(page, workbench, ids["zoomed"])

    single.locator(".single-bar").get_by_role("button", name="match size to…").click()
    dialog = page.get_by_role("dialog", name="match size to another picture")
    expect(dialog.locator(".dialog-header")).to_contain_text("match zoomed to another picture")
    # the reference is an empty slot on the stage until it is chosen; nothing to match yet
    slot = dialog.locator(".dialog-stage .match-slot")
    expect(slot).to_contain_text("this picture is of no catalog character")
    expect(dialog.get_by_role("button", name="match size", exact=True)).to_be_disabled()
    slot.get_by_role("button", name="choose from assets…").click()
    picker = page.get_by_role("dialog", name="choose the reference")
    expect(picker.locator(".ptile")).to_have_count(1)  # the picture being matched is not offered
    picker.locator(".ptile-pick").click()

    # a tool (D21): this picture and the reference stand on the stage, the slot now filled
    stage = dialog.locator(".dialog-stage")
    expect(stage.locator(".match-fig")).to_have_count(2)
    expect(stage).to_contain_text("this picture · 64 px tall, becomes 40 px")
    expect(stage).to_contain_text("the reference · small · 40 px tall")
    expect(stage.get_by_role("button", name="choose another…")).to_be_visible()
    side = dialog.locator(".two-pane-side")
    expect(side.locator(".facts")).to_contain_text("64 px tall")
    expect(side.locator(".facts")).to_contain_text("40 px tall")
    expect(side.locator(".facts")).to_contain_text("×0.63")
    expect(dialog.locator(".dialog-footer")).to_contain_text(
        "its character becomes as tall as the reference's when the picture is saved"
    )
    dialog.get_by_role("button", name="match size", exact=True).click()

    expect(dialog).to_have_count(0)
    expect(single.locator(".single-bar")).to_contain_text(
        "matched to the reference's 40 px as it is kept"
    )
    single.get_by_role("button", name="save as a new asset").click()
    expect(page.get_by_text("kept as a new asset")).to_be_visible()
    assert height_of(edited(workbench, "zoomed · edited")) == (40, 90, 96)


REFUSED = json.dumps({"code": "internal", "message": "the picture is locked", "params": {}})


# The refused measure is provoked on purpose.
@pytest.mark.allow_problems
def test_a_failed_measure_says_so_in_the_dialog_and_measures_again(workbench, page):
    ids = imported(workbench, {"zoomed": 64})
    single = open_editor(page, workbench, ids["zoomed"])
    page.route(
        "**/assets/picture/measure",
        lambda route: route.fulfill(status=500, content_type="application/json", body=REFUSED),
    )
    single.locator(".single-bar").get_by_role("button", name="match size to…").click()
    dialog = page.get_by_role("dialog", name="match size to another picture")
    failed = dialog.get_by_role("alert").filter(has_text="could not measure the pictures")
    expect(failed).to_contain_text("the picture is locked")
    expect(dialog.get_by_text("measuring the character…")).to_have_count(0)
    expect(page.locator(".toast.error")).to_have_count(0)

    page.unroute("**/assets/picture/measure")
    failed.get_by_role("button", name="try again").click()
    expect(dialog.locator(".dialog-stage")).to_contain_text(
        "this picture is of no catalog character"
    )


def test_the_editor_matches_the_picture_to_the_catalog_characters_standing_height(workbench, page):
    ids = imported(workbench, {"fox": 64})
    status, saved = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Fox", "standing_height": 48, "portrait": {"kind": "library", "ref": ids["fox"]}},
    )
    assert status == 200, saved
    single = open_editor(page, workbench, ids["fox"])

    single.locator(".single-bar").get_by_role("button", name="match size to…").click()
    dialog = page.get_by_role("dialog", name="match size to another picture")
    dialog.get_by_role("button", name="the standing height").click()
    expect(dialog).to_contain_text("Fox · stands 48 px")
    expect(dialog.locator(".facts")).to_contain_text("×0.75")
    dialog.get_by_role("button", name="match size", exact=True).click()

    expect(single.locator(".single-bar")).to_contain_text(
        "matched to Fox's standing 48 px as it is kept"
    )
    single.get_by_role("button", name="save as a new asset").click()
    expect(page.get_by_text("kept as a new asset")).to_be_visible()
    assert height_of(edited(workbench, "fox · edited")) == (48, 90, 96)


def test_the_selection_matches_several_pictures_to_one_reference(workbench, page):
    imported(workbench, {"near": 64, "nearer": 80, "far": 40})
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(3)
    for index in (0, 1):
        tiles.nth(index).locator(".thumb img").click(modifiers=["Control"])

    page.get_by_role("group", name="selected images").get_by_role("button", name="more").click()
    page.get_by_role("menuitem", name="match size to one picture…").click()
    # Two are matched in the bar; the dialog has the other ways.
    page.get_by_role("button", name="other ways…").click()
    dialog = page.get_by_role("dialog", name="match size to one picture")
    expect(dialog.locator(".match-table tbody tr")).to_have_count(2)
    dialog.get_by_role("button", name="choose from assets…").click()
    picker = page.get_by_role("dialog", name="choose the reference")
    expect(picker.locator(".ptile")).to_have_count(1)
    picker.locator(".ptile-pick").click()
    expect(dialog.locator(".match-table")).to_contain_text("×0.63")
    expect(dialog.locator(".match-table")).to_contain_text("×0.50")
    dialog.get_by_role("button", name="match 2 pictures · new assets").click()

    expect(page.get_by_text("matched 2 pictures")).to_be_visible()
    assert height_of(edited(workbench, "near · edited")) == (40, 90, 96)
    assert height_of(edited(workbench, "nearer · edited")) == (40, 90, 96)
    assert len(get_json(workbench.base, "/assets.json?rows=full&q=state%3Aall")["entries"]) == 5


def test_two_pictures_are_matched_in_the_bar_to_the_first_one_picked(workbench, page):
    imported(workbench, {"near": 64, "far": 40})
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    tiles.nth(1).locator(".thumb img").click()
    tiles.nth(0).locator(".thumb img").click(modifiers=["Control"])
    page.get_by_role("group", name="selected images").get_by_role("button", name="more").click()
    page.get_by_role("menuitem", name="match size to one picture…").click()

    bar = page.get_by_role("group", name="what to do with the selection")
    expect(bar).to_contain_text("far · 40 px")
    bar.get_by_role("button", name="make it 40 px").click()
    expect(page.get_by_text("matched 1 picture")).to_be_visible()
    expect(bar).to_have_count(0)
    assert height_of(edited(workbench, "near · edited")) == (40, 90, 96)
    assert page.problems == []


def test_the_anchor_is_a_grid_of_top_centre_and_feet(workbench, page):
    ids = imported(workbench, {"zoomed": 64, "small": 40})
    single = open_editor(page, workbench, ids["zoomed"])

    single.locator(".single-bar").get_by_role("button", name="match size to…").click()
    dialog = page.get_by_role("dialog", name="match size to another picture")
    dialog.get_by_role("button", name="choose from assets…").click()
    page.get_by_role("dialog", name="choose the reference").locator(".ptile-pick").click()

    grid = dialog.get_by_role("group", name="anchor")
    expect(grid.locator(".anchor-cell")).to_have_count(9)
    expect(grid.locator(".anchor-cell:enabled")).to_have_count(3)  # the top, the centre, the feet
    expect(grid.get_by_role("button", name="feet")).to_have_attribute("aria-pressed", "true")
    expect(dialog.locator(".anchor-grid-caption")).to_have_text("feet kept")
    grid.get_by_role("button", name="top").click()
    expect(grid.get_by_role("button", name="top")).to_have_attribute("aria-pressed", "true")
    expect(grid.get_by_role("button", name="feet")).to_have_attribute("aria-pressed", "false")
    expect(dialog.locator(".anchor-grid-caption")).to_have_text("top kept")
    dialog.get_by_role("button", name="match size", exact=True).click()

    expect(dialog).to_have_count(0)
    single.get_by_role("button", name="save as a new asset").click()
    expect(page.get_by_text("kept as a new asset")).to_be_visible()
    # the figure's top stays on row 26 where it was: 40 tall, it now stands on row 66
    assert height_of(edited(workbench, "zoomed · edited")) == (40, 66, 96)
