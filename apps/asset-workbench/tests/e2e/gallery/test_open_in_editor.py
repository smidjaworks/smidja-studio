"""Opening an image in another program from the gallery, its viewer, the library and a pick
frame, and the settings that say which programs are offered. The programs are fakes: the
launcher writes down what it was asked to start."""

from __future__ import annotations

import re

from conftest import make_folder, post_json
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, eventually, open_assets, open_stage, rendered


def _gallery(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)


def _open_in(tile):
    return tile.get_by_role("button", name="open in another program")


def test_a_tile_opens_a_copy_in_the_editor_chosen_from_its_list(workbench, page):
    _gallery(workbench, page)
    tile = page.locator(".gallery-tile").nth(1)
    _open_in(tile).click()
    # Each editor's two-letter mark is drawn in front of its name; the menu only opens.
    expect(page.get_by_role("menuitem")).to_have_text(
        [re.compile("Aseprite$"), re.compile("Photoshop$")]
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
        "Photoshop.exe",
        "Photoshop.exe",
    ]


def test_with_one_editor_found_the_icon_opens_it_and_make_character_is_in_the_item_menu(
    workbench, page
):
    workbench.editors.found.pop("photoshop")
    workbench.editors.service.scan()
    _gallery(workbench, page)

    tile = page.locator(".gallery-tile").first
    tile.locator(".item-menu button").click()
    expect(page.get_by_role("menuitem")).to_have_text(
        [
            "a variant…",
            "edit with a pipeline…",
            "change view…",
            "make moves…",
            "recolour…",
            "add to the catalog…",
            "drop",
            "remove…",
        ]
    )
    page.keyboard.press("Escape")
    tile.get_by_role("button", name="open a copy in Aseprite").click()

    expect(page.get_by_text("opened a copy in Aseprite")).to_be_visible()
    assert len(workbench.editors.launched) == 1


def test_with_no_editor_found_there_is_no_icon_and_the_item_menu_still_offers_make_character(
    workbench, page
):
    workbench.editors.found.clear()
    workbench.editors.service.scan()
    _gallery(workbench, page)
    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".open-in")).to_have_count(0)
    tile.locator(".item-menu button").click()

    expect(page.get_by_role("menuitem")).to_have_text(
        [
            "a variant…",
            "edit with a pipeline…",
            "change view…",
            "make moves…",
            "recolour…",
            "add to the catalog…",
            "drop",
            "remove…",
        ]
    )


def test_the_viewer_has_the_same_choice_in_its_foot(workbench, page):
    _gallery(workbench, page)
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    foot = page.locator(".lbx-head")

    foot.get_by_role("button", name="open in").click()
    page.get_by_role("menuitem", name="Aseprite").click()

    expect(page.get_by_text("opened a copy in Aseprite")).to_be_visible()
    assert len(workbench.editors.launched) == 1
    expect(page.locator(".lbx-scrim")).to_be_visible()


def test_a_pick_frame_has_the_icon_and_pressing_it_neither_picks_nor_enlarges(
    workbench, page, tmp_path
):
    make_folder(tmp_path / "pics", ["a.png", "b.png", "c.png"])
    status, _ = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(tmp_path / "pics"), "name": "pics"},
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
    dialog = page.locator(".dialog.settings.large")
    dialog.get_by_role("tab", name="programs").click()
    return dialog


def test_settings_lists_what_was_found_and_a_detect_picks_up_a_later_install(workbench, page):
    workbench.editors.found.pop("photoshop")
    workbench.editors.service.scan()
    _gallery(workbench, page)
    dialog = _programs_tab(page)
    rows = dialog.locator(".prog-row")
    expect(rows).to_have_count(6)
    expect(rows.nth(0)).to_contain_text("Aseprite")
    expect(rows.nth(0).get_by_role("checkbox")).to_have_count(1)  # found: a switch for offering it
    expect(rows.nth(2)).to_contain_text("Photoshop")
    expect(rows.nth(2)).to_contain_text("not found")

    workbench.editors.found["photoshop"] = workbench.editors.programs / "Photoshop.exe"
    # Detecting one program looks for that one only.
    dialog.get_by_role("button", name="more for Photoshop").click()
    page.get_by_role("menuitem", name="detect again").click()

    expect(page.get_by_text("Photoshop: found")).to_be_visible()
    expect(rows.nth(2)).not_to_contain_text("not found")


def test_a_detect_that_finds_nothing_says_the_program_is_still_not_there(workbench, page):
    workbench.editors.found.pop("photoshop")
    workbench.editors.service.scan()
    _gallery(workbench, page)
    dialog = _programs_tab(page)

    dialog.get_by_role("button", name="more for Photoshop").click()
    page.get_by_role("menuitem", name="detect again").click()

    expect(page.get_by_text("Photoshop: not found")).to_be_visible()
    expect(dialog.locator(".prog-row").nth(2)).to_contain_text("still not in the usual places")


def test_a_path_typed_for_a_missing_editor_makes_it_available(workbench, page):
    workbench.editors.found.pop("photoshop")
    workbench.editors.service.scan()
    _gallery(workbench, page)
    dialog = _programs_tab(page)

    dialog.get_by_role("button", name="more for Photoshop").click()
    page.get_by_role("menuitem", name="choose its program…").click()
    dialog.get_by_label("Photoshop program path").fill(
        str(workbench.editors.programs / "Photoshop.exe")
    )
    dialog.get_by_role("button", name="use this program").click()

    expect(dialog.locator(".prog-row").nth(2)).not_to_contain_text("not found")
    dialog.locator(".dialog-footer .btn").click()
    _open_in(page.locator(".gallery-tile").first).click()
    expect(page.get_by_role("menuitem", name="Photoshop")).to_be_visible()


def test_an_editor_switched_off_in_settings_leaves_the_list(workbench, page):
    _gallery(workbench, page)
    dialog = _programs_tab(page)
    # Clip Studio Paint was not found, so only Aseprite and Photoshop have a switch.
    dialog.locator("label.switch").nth(1).click()
    expect(
        dialog.get_by_role("checkbox", name="offer Photoshop in the open-in menus")
    ).not_to_be_checked()
    dialog.locator(".dialog-footer .btn").click()

    # Only Aseprite is left, so the icon opens it straight away.
    expect(
        page.locator(".gallery-tile").first.get_by_role("button", name="open a copy in Aseprite")
    ).to_be_visible()
