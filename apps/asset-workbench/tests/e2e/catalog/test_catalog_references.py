"""Choosing a character's references (catalog canvas 2026-10-28, B2): where to look on the left (its
board and its references first), several picked at once in the middle, the picked column on the
right with one starred as the new portrait."""

from __future__ import annotations

import base64

from conftest import TrackComfyClient, get_json, post_json, put_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_portrait import (
    fox_girl,
    library_of_three,
    open_characters,
    open_fold,
    picture,
)


def test_several_library_pictures_are_added_at_once_and_one_starred_becomes_the_portrait(
    workbench, page
):
    entries = library_of_three(workbench)
    made = fox_girl(workbench, entries[0])
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"id": made["id"], "references": [{"kind": "library", "ref": entries[0]["id"]}]},
    )
    open_characters(workbench, page)
    open_fold(page, "references")

    page.get_by_role("button", name="+ pictures").click()
    dialog = page.get_by_role("dialog", name="choose references")
    side = dialog.get_by_role("tablist", name="where the pictures are")
    expect(side.get_by_role("tab")).to_contain_text(
        ["its references", "renders", "assets", "frame sets", "boards"]
    )
    # The picker's two panes (D18): from disk is a button over the grid, what is picked heads right.
    expect(dialog.get_by_role("button", name="from disk…")).to_be_visible()
    expect(dialog.locator(".two-pane-side .pkr-picked")).to_be_visible()
    side.get_by_role("tab", name="assets").click()
    tiles = dialog.locator(".pkr-grid .ptile-pick")
    expect(tiles).to_have_count(len(entries))
    expect(dialog.locator(".ptile-pick[disabled]")).to_have_count(1)  # the reference it has
    enabled = dialog.locator(".pkr-grid .ptile-pick:not([disabled])")
    enabled.nth(0).click()
    enabled.nth(1).click()
    picked = dialog.locator(".pkr-picked-list li")
    expect(picked).to_have_count(2)
    picked.nth(1).get_by_role("button", name="make it the portrait").click()
    dialog.get_by_role("button", name="add 2 pictures").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".cat-ref")).to_have_count(3)
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    refs = [link["ref"] for link in character["references"]]
    assert refs[0] == entries[0]["id"] and character["portrait"]["ref"] == refs[2]


def test_a_track_render_is_not_offered_as_a_reference(workbench, page):
    library_of_three(workbench)
    workbench.fakes.comfy = TrackComfyClient
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    renders = get_json(workbench.base, "/generate/images.json")["images"]
    pictures = [i for i in renders if i.get("media", "image") == "image"]
    assert 0 < len(pictures) < len(renders)
    fox_girl(workbench)
    open_characters(workbench, page)
    open_fold(page, "references")

    page.get_by_role("button", name="+ pictures").click()
    dialog = page.get_by_role("dialog", name="choose references")
    dialog.get_by_role("tab", name="renders").click()
    expect(dialog.locator(".pkr-grid .ptile-pick")).to_have_count(len(pictures))
    expect(dialog.locator(".thumb-wave")).to_have_count(0)
    expect(dialog.get_by_role("tab", name="renders")).to_contain_text(str(len(pictures)))


def test_its_board_comes_first_and_a_board_picture_is_kept_in_the_library(workbench, page):
    library_of_three(workbench)
    data = base64.b64encode(picture((200, 40, 40, 255))).decode()
    _, kept = post_json(
        workbench.base, "/board/picture", {"upload": {"name": "ember.png", "data": data}}
    )
    group = {"id": "g", "kind": "group", "name": "Ember", "x": 0, "y": 0, "w": 300, "h": 200}
    shown = {
        "id": "p",
        "kind": "picture",
        "source": kept["source"],
        "group": "g",
        "x": 20,
        "y": 20,
        "w": 96,
        "h": 96,
    }
    put_json(workbench.base, "/board/board.json", {"items": [group, shown], "edges": []})
    made = fox_girl(workbench)
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"id": made["id"], "boards": [{"board_id": "1", "item_ids": ["g"]}]},
    )
    before = len(get_json(workbench.base, "/library.json")["entries"])
    open_characters(workbench, page)
    open_fold(page, "references")

    page.get_by_role("button", name="+ pictures").click()
    dialog = page.get_by_role("dialog", name="choose references")
    expect(dialog.get_by_role("tab", name="its board: ideas")).to_have_attribute(
        "aria-selected", "true"
    )
    dialog.locator(".pkr-grid .ptile-pick").first.click()
    dialog.get_by_role("button", name="add 1 picture").click()

    expect(page.locator(".cat-ref")).to_have_count(1)
    assert len(get_json(workbench.base, "/library.json")["entries"]) == before + 1
