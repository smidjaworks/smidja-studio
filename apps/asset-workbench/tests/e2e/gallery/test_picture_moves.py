"""A picture's moves (in the window canvas 2026-12-16, row p): a view of the picture's page with a
row a move, its clips in the row, the missing ones made from the bar and the sheet built where the
moves stood. The words, the canvas and the sheet are make moves' own (test_moves.py). The fake
ComfyUI answers the pictures, then the fox clip for every move."""

from __future__ import annotations

import re

from conftest import MediaComfyClient, get_json, post_json
from make.test_h3_pipeline import _h3
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.gallery.test_add_to_catalog import _gallery
from e2e.gallery.test_moves import PICK, fox

__all__ = ["fox"]


def its_moves(workbench, page, tmp_path, keep):
    """The moves of the second picture, from its menu, with only `keep` left to make."""
    post_json(workbench.base, "/preferences", {"values": {"pick.knobs": PICK}})
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    _h3(workbench, tmp_path)
    workbench.fakes.comfy = MediaComfyClient
    page.locator(".gallery-tile").nth(1).click(button="right")
    page.get_by_role("menuitem", name="moves", exact=True).click()
    view = page.get_by_role("region", name="image details", exact=True)
    expect(page).to_have_url(re.compile("view=moves"))
    rows = view.get_by_role("list", name="moves").get_by_role("listitem")
    expect(rows).to_have_count(5)
    for name in ("idle", "walk", "run", "jump", "attack"):
        if name not in keep:
            row(view, name).get_by_role("button", name=re.compile(f"^{name}")).click()
            view.get_by_role("button", name="leave this move out").click()
    expect(rows).to_have_count(len(keep))
    return view


def row(view, name):
    return view.get_by_role("listitem", name=name, exact=True)


def takes(view, name):
    return row(view, name).get_by_role("button", name=re.compile(f"^{name}, take"))


def clips_each(view, count: str) -> None:
    view.get_by_title("how it renders").click()
    how = view.get_by_role("group", name="how it renders")
    how.get_by_role("group", name="clips of each move").get_by_role(
        "button", name=count, exact=True
    ).click()
    view.get_by_title("how it renders").click()
    expect(how).to_have_count(0)


def test_the_missing_moves_are_made_in_their_rows_and_become_a_sheet(
    workbench, page, tmp_path, fox
):
    view = its_moves(workbench, page, tmp_path, ["idle", "walk"])
    clips_each(view, "1")
    bar = view.get_by_role("group", name="what to do with the moves")
    expect(bar).to_contain_text("0 on the sheet")
    expect(bar).to_contain_text("not made yet: idle, walk")
    expect(bar.get_by_role("button", name="build the sheet →")).to_be_disabled()

    bar.get_by_role("button", name="make the 2 missing").click()
    for name in ("idle", "walk"):
        expect(takes(view, name)).to_have_count(1, timeout=30000)
        # The newest is the move's until another is chosen.
        expect(takes(view, name).first).to_have_attribute("aria-pressed", "true")
    expect(view.get_by_role("group", name="the picture's views")).to_contain_text("moves 2")
    expect(bar).to_contain_text("2 on the sheet")
    # Nobody asked for an edit: the clips are the moves' alone.
    view.get_by_role("group", name="the picture's views").get_by_role(
        "button", name="picture", exact=True
    ).click()
    expect(view.get_by_role("group", name="its edits")).to_have_count(0)
    view.get_by_role("group", name="the picture's views").get_by_role(
        "button", name=re.compile("^moves")
    ).click()

    bar.get_by_role("button", name="build the sheet →").click()
    view.get_by_role("button", name="build 2 moves").click()
    expect(view).to_contain_text("the sheet holds idle, walk", timeout=120000)
    expect(view.get_by_role("button", name="open the sheet →")).to_be_visible()
    sets = {one["name"] for one in get_json(workbench.base, "/build/frames/sets")["sets"]}
    assert any(name.endswith("-idle") for name in sets), sets
    view.get_by_role("button", name="← the moves").click()
    expect(takes(view, "idle")).to_have_count(1)


def test_a_move_has_its_words_its_takes_and_stays_off_the_sheet(workbench, page, tmp_path, fox):
    view = its_moves(workbench, page, tmp_path, ["walk"])
    clips_each(view, "2")
    # With no move chosen the pane says what they all share.
    side = view.get_by_role("complementary")
    expect(side).to_contain_text("what every move shares")
    row(view, "walk").get_by_role("button", name=re.compile("^walk")).first.click()
    view.get_by_role("textbox", name="what happens").fill("strolls to the right")
    view.get_by_role("button", name="what is sent…").click()
    expect(view.get_by_role("textbox", name="what is sent · walk")).to_have_value(
        re.compile("strolls to the right")
    )

    row(view, "walk").get_by_role("button", name="make 2 of walk").click()
    expect(takes(view, "walk")).to_have_count(2, timeout=30000)
    images = get_json(workbench.base, "/generate/images.json")["images"]
    clips = [one for one in images if "moves" in (one.get("tags") or [])]
    assert len(clips) == 2
    assert all("strolls to the right" in one["prompt"] for one in clips), clips

    # The newest plays in the pane; the first is chosen instead, then none of them.
    expect(view.get_by_label("walk, take 2").locator("visible=true").first).to_be_visible()
    takes(view, "walk").first.click()
    expect(takes(view, "walk").first).to_have_attribute("aria-pressed", "true")
    expect(view).to_contain_text("take 1 of 2 · goes on the sheet")
    view.get_by_role("button", name="leave off the sheet").click()
    expect(view).to_contain_text("take 1 of 2 · not on the sheet")
    bar = view.get_by_role("group", name="what to do with the moves")
    expect(bar.get_by_role("button", name="build the sheet →")).to_be_disabled()


def test_a_move_of_ones_own_joins_the_games_animation_types(workbench, page, tmp_path):
    view = its_moves(workbench, page, tmp_path, ["walk"])
    more = view.get_by_role("group", name="add a move")
    more.get_by_role("button", name="+ hurt").click()
    expect(row(view, "hurt")).to_be_visible()
    more.get_by_role("button", name="+ your own…").click()
    asked = page.get_by_role("dialog", name="a move of your own")
    asked.get_by_role("textbox", name="its name").fill("tail whip")
    asked.get_by_role("button", name="add it").click()
    expect(row(view, "tail whip")).to_contain_text("nothing yet")
    types = get_json(workbench.base, "/catalog.json")["anim_types"]
    assert "tail whip" in {one["name"] for one in types}

    # What was set up stays with the picture while the app is open.
    page.keyboard.press("Escape")
    expect(view).to_have_count(0)
    page.locator(".gallery-tile").nth(1).click(button="right")
    page.get_by_role("menuitem", name="moves", exact=True).click()
    expect(row(view, "tail whip")).to_be_visible()
    expect(row(view, "run")).to_have_count(0)
