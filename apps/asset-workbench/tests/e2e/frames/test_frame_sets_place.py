"""The frame sets place: every project's sets, the set bar's way into it, and removing from it."""

from __future__ import annotations

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def two_sets(workbench, tmp_path):
    def plain(n):
        return Image.new("RGBA", (16, 12), (10 * n, 0, 0, 255))

    root = import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    import_set(workbench, tmp_path, plain, count=2, name="fox", prefix="g")
    return root


def test_manage_sets_opens_the_place_on_this_project_and_a_set_is_removed_from_there(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")

    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name="manage sets").click()

    expect(page.locator(".place-framesets")).to_have_attribute("aria-current", "page")
    expect(page.locator(".stage-title")).to_have_text("frame sets")
    cards = page.locator(".gallery-tile")
    expect(cards).to_have_count(2)
    expect(page.get_by_role("button", name="← back to")).to_be_visible()

    page.get_by_role("button", name="deer: open in pick or remove").click()
    page.get_by_role("menuitem", name="remove…").click()
    sheet = page.get_by_role("dialog", name="remove frame sets")
    expect(sheet).to_contain_text("Remove deer?")
    expect(sheet.get_by_role("row", name="frames 3")).to_be_visible()
    sheet.get_by_role("button", name="remove set").click()

    expect(sheet).to_have_count(0)
    expect(cards).to_have_count(1)
    assert not (root / "deer").exists() and (root / "fox").is_dir()


def test_selecting_several_removes_them_in_one_go(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()
    expect(page.locator(".gallery-tile")).to_have_count(2)

    # A ticked card's button is named "deselect", so the first untouched one is always first.
    for _ in range(2):
        page.get_by_role("button", name="select for bulk marks").first.click()
    page.get_by_role("button", name="remove 2").click()
    sheet = page.get_by_role("dialog", name="remove frame sets")
    expect(sheet).to_contain_text("Remove 2 frame sets?")
    sheet.get_by_role("button", name="remove 2 sets").click()

    expect(page.get_by_text("no frame sets yet")).to_be_visible()
    assert not (root / "deer").exists() and not (root / "fox").exists()


def test_the_keys_select_open_and_remove_as_in_the_library(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()
    expect(page.locator(".gallery-tile")).to_have_count(2)
    expect(page.locator(".key-hints")).to_contain_text("tile size")
    page.evaluate("document.activeElement.blur()")  # off the rail button the click left focused

    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    expect(page.get_by_role("complementary", name="about this frame set")).to_be_visible()
    page.keyboard.press("x")
    expect(page.get_by_role("group", name="selected frame sets")).to_contain_text("1 selected")
    page.keyboard.press("Escape")
    expect(page.get_by_role("group", name="selected frame sets")).to_have_count(0)

    page.keyboard.press("=")
    expect(page.locator(".gallery-grid.tiles-l")).to_have_count(1)

    page.keyboard.press("Delete")
    sheet = page.get_by_role("dialog", name="remove frame sets")
    sheet.get_by_role("button", name="remove set").click()
    expect(page.locator(".gallery-tile")).to_have_count(1)
    assert len([p for p in root.iterdir() if p.is_dir()]) == 1


def test_sort_by_size_puts_the_largest_first(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()
    names = page.locator(".gallery-tile .name")
    expect(names).to_have_text(["fox", "deer"])  # newest first: fox was imported last
    page.get_by_role("combobox", name="sort", exact=True).click()
    page.get_by_role("option", name="largest first").click()
    expect(names).to_have_text(["deer", "fox"])
