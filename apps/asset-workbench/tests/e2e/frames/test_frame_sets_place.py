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

    page.get_by_role("button", name="remove deer").click()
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
