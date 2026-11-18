"""The edit page of one picture (TODO canvas 2026-11-16 (2), EA): the viewer's "edit…" opens the
frame editor on the picture alone, its turn row flips it, and "save as a new asset" keeps it and
goes back to the assets; the working set it made is gone again."""

from __future__ import annotations

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import eventually
from e2e.gallery.test_quick_turn import _imported, _library


def test_edit_opens_the_editor_on_the_picture_and_a_flip_is_kept_as_a_new_asset(workbench, page):
    viewer = _imported(workbench, page)
    viewer.get_by_role("region", name="change it · make from it").get_by_role(
        "button", name="open in the editor →"
    ).click()

    expect(viewer).to_have_count(0)
    expect(page.locator(".picture-edit-title")).to_have_text("edit fox")
    single = page.locator(".edit-page.single")
    expect(single).to_be_visible()
    expect(page.locator(".build-scope .filmstrip")).to_have_count(0)
    turn = single.locator(".single-bar").get_by_role("group", name="turn")
    turn.get_by_role("button", name="turn right").click()
    single.get_by_role("button", name="save as a new asset").click()

    expect(page.get_by_text("kept as a new asset")).to_be_visible()
    expect(page.locator(".picture-edit")).to_have_count(0)
    eventually(lambda: len(_library(workbench)) == 2)
    new = next(e for e in _library(workbench) if e["label"] == "fox · edited")
    assert (new["width"], new["height"]) == (20, 40)
    eventually(lambda: get_json(workbench.base, "/build/frames/sets")["sets"] == [])


def test_back_leaves_the_editor_and_drops_its_working_set(workbench, page):
    viewer = _imported(workbench, page)
    viewer.locator(".turn-strip").get_by_role("button", name="open in the editor →").click()
    expect(page.locator(".edit-page.single")).to_be_visible()
    assert len(get_json(workbench.base, "/build/frames/sets")["sets"]) == 1

    page.get_by_role("button", name="back to the assets").click()

    expect(page.locator(".gallery-tile")).to_have_count(1)
    eventually(lambda: get_json(workbench.base, "/build/frames/sets")["sets"] == [])
