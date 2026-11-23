"""Edit's background removal saved as (canvas RpGRbqPZ, B2): the set's next version by default,
keyed on the page and saved as edit saves, the version saying what made it, the set staying
open; or a new set made from it, as before. The choice is kept."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import method_tile, save_as
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art


def test_the_removal_is_the_sets_next_version_and_the_set_stays_open(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    panel.get_by_role("group", name="method").wait_for()
    expect(save_as(panel, "v2 of deer")).to_have_attribute("aria-pressed", "true")
    remove = panel.get_by_role("button", name="remove background")
    expect(remove).to_contain_text("remove background · save v2")
    expect(remove).to_contain_text("from this frame")

    method_tile(panel, "pixel").click()
    with page.expect_response("**/build/edit/save") as saved:
        remove.click()
    assert saved.value.status == 200
    sent = saved.value.request.post_data_json
    assert sent["made"]["op"] == "remove-background" and sent["made"]["knobs"]["method"] == "pixel"
    assert sent["frames"]["0"]["source"]["op"] == "remove-background"
    answer = saved.value.json()
    assert answer["version"]["n"] == 2
    assert answer["version"]["what"] == "background removed · pixel"
    with Image.open(sorted(Path(answer["output"]).glob("*.png"))[0]) as keyed:
        used = {v for v, n in enumerate(keyed.getchannel("A").histogram()) if n}
    assert used == {0, 255}

    # No new set: deer is still open, at its new version, and the next removal would be v3.
    expect(page.locator(".toast", has_text="background removed, saved as v2")).to_be_visible()
    expect(page.locator(".setbar-from")).to_have_count(0)
    expect(remove).to_contain_text("save v3")
    expect(save_as(panel, "v3 of deer")).to_have_attribute("aria-pressed", "true")
    # The key is on the frame, one step undo takes back.
    expect(page.locator(".film-tile").first.locator(".keyed-mark")).to_be_visible()


def test_a_long_set_name_is_cut_and_never_runs_over_a_new_set(workbench, page, tmp_path):
    name = "fox-noble-scared-and-running-away-nobg"
    import_set(workbench, tmp_path, painted_art, count=2, name=name)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    panel.get_by_role("group", name="method").wait_for()
    version = save_as(panel, f"v2 of {name}")
    expect(version).to_have_attribute("title", f"v2 of {name}")
    words = version.locator(".seg-clip")
    assert words.evaluate("e => e.scrollWidth > e.clientWidth")  # cut, with an ellipsis
    words_box, new_set = words.bounding_box(), save_as(panel, "a new set").bounding_box()
    assert words_box and new_set
    assert words_box["x"] + words_box["width"] <= new_set["x"]


def test_a_new_set_is_made_as_before_and_the_choice_is_kept(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    panel.get_by_role("group", name="method").wait_for()

    save_as(panel, "a new set").click()
    remove = panel.get_by_role("button", name="remove background")
    expect(remove).to_contain_text("remove background · new set")
    with page.expect_response("**/build/frames/derive") as made:
        remove.click()
    assert made.value.json()["name"] == "deer-nobg"
    expect(page.locator(".setbar-from")).to_have_text("↩ from deer")

    page.reload()
    panel.get_by_role("group", name="method").wait_for()
    expect(save_as(panel, "a new set")).to_have_attribute("aria-pressed", "true")
    expect(save_as(panel, re.compile(r"^v\d+ of deer-nobg$"))).to_have_attribute(
        "aria-pressed", "false"
    )
