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
    expect(page.locator(".film-tile").first.locator(".has-work")).to_be_visible()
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


def made_the_old_way(base: str) -> None:
    """``deer-nobg``, a set of its own made from the open set by a background removal, open."""
    knobs = {"method": "smooth", "color": "#ffffff"}
    status, made = post_json(
        base,
        "/build/frames/derive",
        {"op": "remove-background", "knobs": knobs, "into": "set", "name": "deer-nobg"},
    )
    assert status == 200, made


def is_fold(response) -> bool:
    """The fold itself, not the question of what it would leave (the same address, read)."""
    return response.request.method == "POST" and response.url.endswith("/sets/deer-nobg/fold")


def test_a_set_made_the_old_way_is_offered_once_to_fold_into_its_source(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    made_the_old_way(workbench.base)
    open_stage(page, workbench, "edit")
    band = page.locator(".fold-band")
    expect(band).to_contain_text("deer-nobg was made from deer as a set of its own")
    with page.expect_response(is_fold) as folded:
        band.get_by_role("button", name="fold into deer as v2").click()
    assert folded.value.json()["folded"]["version"]["n"] == 2
    expect(band).to_have_count(0)
    expect(page.locator(".toast", has_text="deer-nobg is v2 of deer now")).to_be_visible()
    state = get_json(workbench.base, "/build/state.json")
    assert state["active"] == "deer" and state["versions"]["current"] == 2
    assert [s["name"] for s in state["sets"]] == ["deer"]


def test_a_fold_that_would_lose_hand_work_or_a_scene_asks_first(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    made_the_old_way(workbench.base)
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0]})[0] == 200
    key = {"key": {"method": "smooth", "color": "#ffffff"}}
    kept = post_json(workbench.base, "/build/edit/work", {"frames": {"0": key}})
    assert kept[0] == 200, kept
    compose = workbench.project / "out" / "compose"
    compose.mkdir(parents=True, exist_ok=True)
    for name in ("deer", "deer-nobg"):
        (compose / f"{name}.json").write_text('{"layers": [{"set": "torch"}]}', encoding="utf-8")
    # The sheet place: no edit page to keep or drop hand work of its own meanwhile.
    open_stage(page, workbench, "pack")

    # Its two versions are two of deer's, and the button says so.
    fold = page.locator(".fold-band").get_by_role("button", name="fold into deer as v2–v3")
    fold.click()
    dialog = page.get_by_role("alertdialog", name="fold deer-nobg into deer?")
    goes = dialog.get_by_role("table", name="what goes with it")
    expect(goes.get_by_role("row")).to_have_count(2)
    expect(goes).to_contain_text("frames with hand work not saved")
    expect(goes).to_contain_text("composed scene")
    dialog.get_by_role("button", name="cancel").click()
    expect(dialog).to_have_count(0)
    assert (workbench.project / "frames" / "deer-nobg").is_dir()

    fold.click()
    with page.expect_response(is_fold) as folded:
        dialog.get_by_role("button", name="fold into deer as v2–v3").click()
    assert folded.value.json()["folded"]["versions"] == [2, 3]
    expect(page.locator(".toast", has_text="deer-nobg is v2–v3 of deer now")).to_be_visible()
    expect(page.locator(".fold-band")).to_have_count(0)
