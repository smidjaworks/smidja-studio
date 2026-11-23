"""Edit's background removal is the set's next version (canvas RpGRbqPZ, B2; sets and characters
canvas 2026-11-22, A1): keyed on the page and saved as edit saves, the version saying what made it,
the set staying open. A new set made from it is the "…" beside the button: *save as a new set…*,
under a name asked for."""

from __future__ import annotations

from pathlib import Path

from conftest import get_json, method_tile, post_json, save_as_new_set
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art


def test_the_removal_is_the_sets_next_version_and_the_set_stays_open(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    panel.get_by_role("group", name="method").wait_for()
    # No *save as* row any more: the button says the version it saves.
    expect(panel.get_by_role("group", name="save as")).to_have_count(0)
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
    assert answer["version"]["mark"] == "nobg"
    with Image.open(sorted(Path(answer["output"]).glob("*.png"))[0]) as keyed:
        used = {v for v, n in enumerate(keyed.getchannel("A").histogram()) if n}
    assert used == {0, 255}

    # No new set: deer is still open, at its new version, and the next removal would be v3.
    expect(page.locator(".toast", has_text="background removed, saved as v2")).to_be_visible()
    expect(page.locator(".setbar-from")).to_have_count(0)
    expect(remove).to_contain_text("save v3")
    # The key is on the frame, one step undo takes back.
    expect(page.locator(".film-tile").first.locator(".keyed-mark")).to_be_visible()
    # The version select names the version's kind in a small tag.
    page.locator(".setbar-version [role=combobox]").click()
    expect(page.locator(".dd-list .chip.mark", has_text="nobg")).to_be_visible()


def test_save_as_a_new_set_asks_a_name_and_opens_the_set_made(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    panel.get_by_role("group", name="method").wait_for()
    remove = panel.get_by_role("button", name="remove background")

    dialog = save_as_new_set(page, remove)
    expect(dialog.get_by_role("textbox")).to_have_value("deer-nobg")
    dialog.get_by_role("textbox").fill("deer clean")
    with page.expect_response("**/build/frames/derive") as made:
        dialog.get_by_role("button", name="make the set").click()
    sent = made.value.request.post_data_json
    assert sent["op"] == "remove-background" and sent["into"] == "set"
    assert sent["name"] == "deer clean"
    assert made.value.json()["name"] == "deer clean"
    expect(dialog).to_have_count(0)
    expect(page.locator(".setbar-from")).to_have_text("↩ from deer")


def test_a_set_made_the_old_way_is_offered_once_to_fold_into_its_source(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    knobs = {"method": "smooth", "color": "#ffffff"}
    status, made = post_json(
        workbench.base,
        "/build/frames/derive",
        {"op": "remove-background", "knobs": knobs, "into": "set", "name": "deer-nobg"},
    )
    assert status == 200, made
    open_stage(page, workbench, "edit")
    band = page.locator(".fold-band")
    expect(band).to_contain_text("deer-nobg was made from deer as a set of its own")
    with page.expect_response("**/build/frames/sets/deer-nobg/fold") as folded:
        band.get_by_role("button", name="fold into deer as v2").click()
    assert folded.value.json()["folded"]["version"]["n"] == 2
    expect(band).to_have_count(0)
    expect(page.locator(".toast", has_text="deer-nobg is v2 of deer now")).to_be_visible()
    state = get_json(workbench.base, "/build/state.json")
    assert state["active"] == "deer" and state["versions"]["current"] == 2
    assert [s["name"] for s in state["sets"]] == ["deer"]
