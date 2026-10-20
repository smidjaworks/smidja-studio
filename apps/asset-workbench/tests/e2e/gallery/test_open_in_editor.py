"""Opening an image in another program from the gallery, its viewer, the library and a pick
frame, and the settings that say which programs are offered. The programs are fakes: the
launcher writes down what it was asked to start."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from conftest import make_folder, post_json
from e2e.conftest import PICK_THUMBS, eventually, open_stage, rendered


def _gallery(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_stage(page, workbench, "gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)


def _open_in(tile):
    return tile.get_by_role("button", name="open in another program")


def test_a_tile_opens_a_copy_in_the_editor_chosen_from_its_list(workbench, page):
    _gallery(workbench, page)
    tile = page.locator(".gallery-tile").nth(1)
    _open_in(tile).click()
    # Each editor's two-letter mark is drawn in front of its name.
    expect(page.get_by_role("menuitem")).to_have_text(
        [re.compile("Aseprite$"), re.compile("Photoshop$"), "make character…", "manage programs in settings…", "delete"]
    )

    page.get_by_role("menuitem", name="Photoshop").click()

    expect(page.get_by_text("opened a copy in Photoshop")).to_be_visible()
    (argv,) = workbench.editors.launched
    assert argv[0].endswith("Photoshop.exe") and argv[1].endswith(".png")
    # The icon is about the editor: it did not pick the tile under it.
    expect(tile).not_to_have_class(re.compile(r"\bpicked\b"))


def test_the_editor_used_last_is_where_the_list_opens_so_enter_repeats_it(workbench, page):
    _gallery(workbench, page)
    tiles = page.locator(".gallery-tile")
    _open_in(tiles.nth(0)).click()
    page.get_by_role("menuitem", name="Photoshop").click()

    _open_in(tiles.nth(2)).click()
    page.keyboard.press("Enter")

    expect(page.get_by_role("menuitem")).to_have_count(0)
    eventually(lambda: len(workbench.editors.launched) == 2)
    assert [a[0].rsplit("\\", 1)[-1].rsplit("/", 1)[-1] for a in workbench.editors.launched] == [
        "Photoshop.exe", "Photoshop.exe",
    ]


def test_with_one_editor_found_the_list_holds_it_beside_make_character(workbench, page):
    workbench.editors.found.pop("photoshop")
    post_json(workbench.base, "/editors/scan", {})
    _gallery(workbench, page)

    _open_in(page.locator(".gallery-tile").first).click()
    expect(page.get_by_role("menuitem")).to_have_text(
        [re.compile("Aseprite$"), "make character…", "manage programs in settings…", "delete"]
    )
    page.get_by_role("menuitem", name="Aseprite").click()

    expect(page.get_by_text("opened a copy in Aseprite")).to_be_visible()
    assert len(workbench.editors.launched) == 1


def test_with_no_editor_found_the_icon_still_offers_make_character_and_no_program(workbench, page):
    workbench.editors.found.clear()
    post_json(workbench.base, "/editors/scan", {})
    _gallery(workbench, page)
    expect(page.locator(".gallery-tile").first.get_by_role("button", name="delete this render")).to_be_visible()

    _open_in(page.locator(".gallery-tile").first).click()

    expect(page.get_by_role("menuitem")).to_have_text(["make character…", "delete"])


def test_the_viewer_has_the_same_choice_in_its_foot(workbench, page):
    _gallery(workbench, page)
    page.locator(".gallery-tile").first.get_by_role("button", name="enlarge and show details").click()
    foot = page.locator(".lbx-head")

    foot.get_by_role("button", name="open in").click()
    page.get_by_role("menuitem", name="Aseprite").click()

    expect(page.get_by_text("opened a copy in Aseprite")).to_be_visible()
    assert len(workbench.editors.launched) == 1
    expect(page.locator(".lbx-scrim")).to_be_visible()


def test_a_pick_frame_has_the_icon_and_pressing_it_neither_picks_nor_enlarges(workbench, page, tmp_path):
    make_folder(tmp_path / "pics", ["a.png", "b.png", "c.png"])
    status, _ = post_json(
        workbench.base, "/build/frames/import", {"source": "folder", "path": str(tmp_path / "pics"), "name": "pics"}
    )
    assert status == 200
    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(3)
    cell = page.locator(".grid .cell").nth(1)
    selected_before = page.locator(".grid .cell.selected").count()

    cell.hover()
    # A double click on the icon is not a double click on the frame under it.
    _open_in(cell).dblclick()
    expect(page.locator(".lightbox")).to_have_count(0)
    if not page.get_by_role("menuitem").count():
        _open_in(cell).click()
    page.get_by_role("menuitem", name="Aseprite").click()

    expect(page.get_by_text("opened a copy in Aseprite").first).to_be_visible()
    assert page.locator(".grid .cell.selected").count() == selected_before
    expect(page.locator(".lightbox")).to_have_count(0)
    assert "frame_001-" in workbench.editors.launched[0][1]


def _programs_tab(page):
    page.get_by_role("button", name="settings").click()
    dialog = page.locator(".dialog")
    dialog.get_by_role("tab", name="programs").click()
    return dialog


def test_settings_lists_what_was_found_and_a_detect_picks_up_a_later_install(workbench, page):
    workbench.editors.found.pop("photoshop")
    post_json(workbench.base, "/editors/scan", {})
    _gallery(workbench, page)
    dialog = _programs_tab(page)
    rows = dialog.locator(".editor-row")
    expect(rows).to_have_count(6)
    expect(rows.nth(0)).to_contain_text("Aseprite")
    expect(rows.nth(0)).to_contain_text("found")
    expect(rows.nth(2)).to_contain_text("Photoshop")
    expect(rows.nth(2)).to_contain_text("not found")

    workbench.editors.found["photoshop"] = workbench.editors.programs / "Photoshop.exe"
    # Detecting one program looks for that one only.
    dialog.get_by_role("button", name="detect Photoshop").click()

    expect(page.get_by_text("Photoshop: found")).to_be_visible()
    expect(rows.nth(2)).not_to_contain_text("not found")


def test_a_detect_that_finds_nothing_says_the_program_is_still_not_there(workbench, page):
    workbench.editors.found.pop("photoshop")
    post_json(workbench.base, "/editors/scan", {})
    _gallery(workbench, page)
    dialog = _programs_tab(page)

    dialog.get_by_role("button", name="detect Photoshop").click()

    expect(page.get_by_text("Photoshop: not found")).to_be_visible()
    expect(dialog.locator(".editor-row").nth(2)).to_contain_text("still not in the usual places")


def test_a_path_typed_for_a_missing_editor_makes_it_available(workbench, page):
    workbench.editors.found.pop("photoshop")
    post_json(workbench.base, "/editors/scan", {})
    _gallery(workbench, page)
    dialog = _programs_tab(page)

    dialog.get_by_label("Photoshop program path").fill(str(workbench.editors.programs / "Photoshop.exe"))
    dialog.locator("form.editor-set", has=page.get_by_label("Photoshop program path")).get_by_role("button", name="use").click()

    expect(dialog.locator(".editor-row").nth(2)).not_to_contain_text("not found")
    dialog.locator(".dialog-footer").get_by_role("button", name="close").click()
    _open_in(page.locator(".gallery-tile").first).click()
    expect(page.get_by_role("menuitem", name="Photoshop")).to_be_visible()


def test_an_editor_switched_off_in_settings_leaves_the_list(workbench, page):
    _gallery(workbench, page)
    dialog = _programs_tab(page)
    # Clip Studio Paint was not found, so only Aseprite and Photoshop have a switch.
    dialog.locator("label.switch").nth(1).click()
    expect(dialog.get_by_role("checkbox", name="show").nth(1)).not_to_be_checked()
    dialog.locator(".dialog-footer").get_by_role("button", name="close").click()

    # Only Aseprite is left, with make character beside it.
    _open_in(page.locator(".gallery-tile").first).click()
    expect(page.get_by_role("menuitem")).to_have_text(
        [re.compile("Aseprite$"), "make character…", "manage programs in settings…", "delete"]
    )


def test_the_list_ends_with_a_way_to_the_editors_in_settings(workbench, page):
    _gallery(workbench, page)
    _open_in(page.locator(".gallery-tile").first).click()
    page.get_by_role("menuitem", name="manage programs in settings…").click()
    # It opens on the programs tab, whatever tab was looked at last, and there is nothing to save.
    dialog = page.locator(".dialog")
    expect(dialog.get_by_role("tab", name="programs")).to_have_attribute("aria-selected", "true")
    expect(dialog.locator(".editor-row")).to_have_count(6)
    expect(dialog.get_by_role("button", name="save", exact=True)).to_have_count(0)
