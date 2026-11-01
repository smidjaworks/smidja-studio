"""The game's tags (tags canvas 2026-10-31): the game place's tags tab merges look-alikes and
renames a tag everywhere (board 10), and the viewer's tag box asks describe for tags, offering the
game's own first (board 9)."""

from __future__ import annotations

import json
import re

from conftest import Answers, FakeComfyClient, capture_comfy, get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import eventually, rendered


def _row(page, tag):
    return page.locator("tr", has=page.get_by_role("rowheader", name=tag, exact=True))


def test_the_tags_tab_merges_look_alikes_and_renames_a_tag_everywhere(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/generate/mark", {"ids": ids[:2], "add_tags": ["pixelart"]})
    post_json(workbench.base, "/generate/mark", {"ids": ids[2:5], "add_tags": ["pixel-art"]})
    post_json(workbench.base, "/generate/mark", {"ids": ids[5:6], "add_tags": ["castle"]})

    page.goto(f"{workbench.base}/#/game?tab=tags")
    expect(page.get_by_role("tab", name="tags")).to_have_attribute("aria-selected", "true")
    table = page.get_by_role("table", name="tags")
    expect(_row(page, "pixel-art")).to_contain_text("1 looks alike")
    expect(page.get_by_role("group", name="show")).to_contain_text("look alike 1")

    _row(page, "pixel-art").get_by_role("button", name="merge 1 into pixel-art").click()
    expect(_row(page, "pixelart")).to_have_count(0)
    expect(_row(page, "pixel-art")).to_contain_text("pixelart")  # also written as
    expect(_row(page, "pixel-art").locator("td.mono").nth(3)).to_have_text("5")  # renders

    _row(page, "castle").get_by_role("button", name="rename…").click()
    dialog = page.get_by_role("dialog", name="rename castle")
    dialog.get_by_label("new name").fill("keep")
    dialog.get_by_role("button", name="rename").click()
    expect(dialog).to_have_count(0)
    expect(_row(page, "keep")).to_contain_text("castle")
    expect(table).not_to_contain_text("pixelart, ")

    images = get_json(workbench.base, "/generate/images.json")["images"]
    assert not any({"pixelart", "castle"} & set(i["tags"]) for i in images)
    assert sum("keep" in i["tags"] for i in images) == 1

    # show in assets → opens the assets on the tag.
    page.reload()
    _row(page, "keep").get_by_role("link", name="show in assets →").click()
    expect(page).to_have_url(re.compile(r"#/assets\?.*tag%3Akeep"))
    expect(page.locator(".gallery-tile")).to_have_count(1)


class TagsComfy(FakeComfyClient):
    answer = "fox girl, kimono, red hair"


def test_describe_suggests_the_game_s_tags_first_and_adds_them_on_a_click(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/generate/mark", {"ids": ids[:1], "add_tags": ["fox-girl"]})
    post_json(workbench.base, "/tags/new", {"tag": "robe"})
    post_json(workbench.base, "/tags/new", {"tag": "pixelart"})
    post_json(workbench.base, "/tags/new", {"tag": "pixel-art"})
    post_json(workbench.base, "/tags/merge", {"tags": ["pixelart"], "into": "pixel-art"})
    capture_comfy(workbench, TagsComfy)
    workbench.fakes.llm = lambda: Answers(json.dumps({"tags": {"kimono": "robe"}}))

    page.goto(f"{workbench.base}/#/assets?state=all&item={ids[0]}")
    box = page.locator(".lbx-panel .tagedit")
    box.get_by_role("button", name="suggest tags").click()

    suggested = box.locator(".tag-row.sug", has_text="suggested from this game's tags")
    expect(suggested.locator(".tag-chip")).to_have_text(["+ robe"])  # fox-girl is on it already
    expect(box).to_contain_text("said as kimono: kept as robe")
    expect(box.locator(".tag-row.sug", has_text="new to this game")).to_contain_text("+ red-hair")
    assert "robe" not in get_json(workbench.base, "/generate/images.json")["images"][0]["tags"]

    box.get_by_role("button", name="add the 1 from the list").click()
    expect(box.locator(".tag-row").first).to_contain_text("robe")

    # An old spelling typed in the box saves as the kept tag.
    field = box.get_by_label("add a tag")
    field.fill("pixelart")
    expect(box).to_contain_text("pixelart is written pixel-art in this game")
    field.press("Enter")
    expect(box.locator(".tag-row").first).to_contain_text("pixel-art")

    def saved():
        images = get_json(workbench.base, "/generate/images.json")["images"]
        tags = next(i["tags"] for i in images if i["id"] == ids[0])
        return {"fox-girl", "robe", "pixel-art"} <= set(tags) and "pixelart" not in tags

    eventually(saved)
