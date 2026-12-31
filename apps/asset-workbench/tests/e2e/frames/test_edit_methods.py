"""Background removal on edit: the method picker shows each method's knobs, pixel keys hard,
and the frames keyed can be a new set made from the open one (*save as a new set…*), which stays
as it was; the set's next version is the button's own (test_edit_bg_save_as.py)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import method_tile, save_as_new_set
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, page_until, painted_art


def files_of(folder: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in folder.iterdir()}


def test_the_method_picker_swaps_the_knobs_and_pixel_keys_on_the_grid_into_a_new_set(
    workbench, page, tmp_path
):
    source = import_set(workbench, tmp_path, painted_art, count=2) / "deer"
    before = files_of(source)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    expect(method_tile(panel, "smooth")).to_have_attribute("aria-pressed", "true")
    # Each tile shows the frame keyed its way without being asked: checker alone has no picture.
    expect(panel.locator(".seg-tile-thumb img")).to_have_count(4)
    expect(panel.get_by_text("edge feather")).to_be_visible()
    expect(panel.get_by_text("pixel grid")).to_have_count(0)

    # outline keys no colour and reads no tolerance: its own two knobs instead.
    method_tile(panel, "outline").click()
    expect(panel.get_by_text("colour key")).to_have_count(0)
    expect(panel.get_by_text("tolerance")).to_have_count(0)
    expect(panel.get_by_text("outline darkness")).to_be_visible()
    method_tile(panel, "halo").click()
    expect(panel.get_by_text("halo width")).to_be_visible()
    expect(panel.get_by_text("colour key")).to_be_visible()

    method_tile(panel, "pixel").click()
    expect(panel.get_by_text("edge feather")).to_have_count(0)
    expect(panel.get_by_text("despill faded edges")).to_have_count(0)
    expect(
        panel.get_by_text("Pixel is for pixel art on a flat colour", exact=False)
    ).to_be_visible()
    # The pixel grid waits behind "more", with the knobs seldom touched.
    panel.get_by_role("button", name=re.compile(r"^more ·")).click()
    panel.locator(".pills button", has_text="auto").last.click()

    remove = panel.get_by_role("button", name="remove background")
    expect(remove).to_contain_text("from this frame")
    dialog = save_as_new_set(page, remove)
    with page.expect_response("**/build/frames/derive") as answer:
        dialog.get_by_role("button", name="make the set").click()
    assert answer.value.status == 200
    sent = answer.value.request.post_data_json
    assert sent["op"] == "remove-background" and sent["indices"] == [0] and sent["into"] == "set"
    assert sent["knobs"]["method"] == "pixel" and sent["knobs"]["grid"] == "auto"
    built = answer.value.json()
    assert built["name"] == "deer-nobg"
    with Image.open(Path(built["path"]) / built["frames"][0]["file"]) as keyed:
        used = {v for v, n in enumerate(keyed.getchannel("A").histogram()) if n}
    assert used == {0, 255}
    # The new set is open on edit, and the one it was made from is untouched.
    expect(page.locator(".setbar-from")).to_have_text("↩ from deer")
    expect(page.locator(".toast", has_text="made deer-nobg from deer")).to_be_visible()
    assert files_of(source) == before
    # Its frame is cut, so halo has no background to key there and is greyed.
    expect(method_tile(panel, "halo")).to_be_disabled()


def test_the_tiles_never_draw_a_picture_let_go_of_after_a_save(workbench, page, tmp_path):
    """A save makes the page busy and live again on the same frame and knobs: the tiles then show
    their names until the frame is keyed again, never a picture whose URL was revoked."""
    import_set(workbench, tmp_path, painted_art, count=1)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    pictures = panel.locator(".seg-tile-thumb img")
    expect(pictures).to_have_count(4)
    page.evaluate(
        """() => {
          window.brokenTiles = 0;
          document.addEventListener("error", (event) => {
            if (event.target.closest?.(".seg-tile-thumb")) window.brokenTiles += 1;
          }, true);
        }"""
    )
    first = pictures.first.get_attribute("src")
    box = page.locator("canvas.pixels").bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.3, box["y"] + box["height"] * 0.5)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.7, box["y"] + box["height"] * 0.5, steps=8)
    page.mouse.up()
    panel.locator(".panel-foot").get_by_role("button", name=re.compile(r"^save v\d")).click()
    expect(page.locator(".toast", has_text=re.compile(r"saved v\d"))).to_be_visible()
    expect(pictures.first).not_to_have_attribute("src", first)
    expect(pictures).to_have_count(4)
    assert page.evaluate("window.brokenTiles") == 0


@pytest.mark.allow_problems
def test_compare_shows_every_method_moves_them_together_and_uses_the_one_picked(
    workbench, page, tmp_path
):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    panel.get_by_role("group", name="method").wait_for()

    panel.get_by_role("button", name="compare methods").click()
    compare = page.locator(".compare")
    expect(compare).to_be_visible()
    expect(page.locator(".edit-viewport")).to_have_count(0)
    tiles = compare.locator(".compare-tile")
    expect(compare.locator('[data-variant="smooth"] img')).to_be_visible()
    expect(compare.locator('[data-variant="pixel-grid"] img')).to_be_visible()
    # The frames sit on flat white, so the checkerboard key leaves the grid and says why.
    expect(compare.locator(".compare-refused")).to_contain_text("not a checkerboard")
    expect(tiles).to_have_count(6)
    expect(compare.locator('[data-variant="checker"]')).to_have_count(0)
    expect(compare.locator('[data-variant="smooth"] .compare-stat')).to_contain_text("faded")
    expect(compare.locator('[data-variant="pixel"] .compare-stat')).not_to_contain_text("faded")

    # A wheel over one tile zooms them all: every picture keeps the same size and place.
    before = compare.locator(".zoom-label").inner_text()
    compare.locator('[data-variant="halo"] .compare-view').hover()
    page.mouse.wheel(0, -200)
    expect(compare.locator(".zoom-label")).not_to_have_text(before)
    styles = {
        compare.locator(f'[data-variant="{v}"] img').get_attribute("style")
        for v in ("smooth", "pixel", "halo")
    }
    assert len(styles) == 1

    # The one picked is used as the button would: the set's next version (A1).
    with page.expect_response("**/build/edit/save") as answer:
        compare.locator('[data-variant="pixel-grid"]').get_by_role(
            "button", name="use this"
        ).click()
    knobs = answer.value.request.post_data_json["made"]["knobs"]
    assert knobs["method"] == "pixel" and knobs["grid"] == "auto"
    expect(compare).to_have_count(0)
    expect(page.locator(".edit-viewport")).to_be_visible()
    expect(method_tile(panel, "pixel")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".setbar-from")).to_have_count(0)

    # Escape closes it as well.
    panel.get_by_role("button", name="compare methods").click()
    expect(compare).to_be_visible()
    expect(compare.locator('[data-variant="pixel-grid"]')).to_have_class("compare-tile on")
    page.keyboard.press("Escape")
    expect(compare).to_have_count(0)
    # The one refusal is the checkerboard key on a white sheet, named in the header.
    assert [p for p in page.problems if "method=checker" not in p] == []


def test_the_new_set_a_removal_opens_is_measured_without_a_stale_refusal(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=3)
    refused, measured = [], []
    page.on(
        "response", lambda r: "/build/edit/" in r.url and r.status == 409 and refused.append(r.url)
    )
    page.on("response", lambda r: r.url.endswith("/build/edit/size") and measured.append(r.status))
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    page.keyboard.press("Control+a")
    # A big set's stage comes back slowly: hold it past the survey's pause, as 26 large frames do.
    slow = []

    def late(route):
        if slow:
            page.wait_for_timeout(1500)
        route.continue_()

    page.route("**/build/state.json*", late)
    page.on("response", lambda r: r.url.endswith("/build/frames/derive") and slow.append(r.status))
    dialog = save_as_new_set(page, panel.get_by_role("button", name="remove background"))
    dialog.get_by_role("button", name="make the set").click()
    expect(page.locator(".setbar-from")).to_have_text("↩ from deer", timeout=15000)
    # The survey of the new set goes out after a pause; it must carry the new set's revision.
    measured.clear()
    page_until(page, lambda: measured, 10)
    assert refused == []
    assert 200 in measured
    expect(page.locator(".toast", has_text="have changed since this page opened")).to_have_count(0)
