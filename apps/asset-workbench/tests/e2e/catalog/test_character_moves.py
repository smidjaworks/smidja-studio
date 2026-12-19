"""A character's moves tab (sides and moves belong to a character, 2026-12-18): its portrait's
moves, a row a move with its clips in the row, the moves the game needs of it listed and marked,
the missing ones made from the bar and the sheet built where the moves stood. The words, the canvas
and the sheet are make moves' own (gallery/test_moves.py). A character with no portrait in assets
says so and leads to its details. The fake ComfyUI answers the pictures, then the fox clip for
every move."""

from __future__ import annotations

import re

from conftest import MediaComfyClient, get_json, post_json
from make.test_h3_pipeline import _h3
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy
from e2e.conftest import rendered
from e2e.gallery.test_moves import PICK, fox

__all__ = ["fox"]


def with_portrait(workbench, tmp_path, needs, directions=1, clips=True):
    """Moss Imp, needing the moves `needs`, its portrait a kept render of this project: its id.
    With `clips` the clip pipeline is chosen and the fake answers clips from then on."""
    post_json(workbench.base, "/preferences", {"values": {"pick.knobs": PICK}})
    _img2img(workbench, tmp_path)
    ids = rendered(workbench)
    post_json(workbench.base, "/assets/state", {"ids": [ids[1]], "state": "kept"})
    entry = get_json(workbench.base, "/library.json?kind=still")["entries"][0]
    if clips:
        _h3(workbench, tmp_path)
    kinds = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    _, template = post_json(
        workbench.base,
        "/catalog/templates/save",
        {"name": "Needs", "anim_type_ids": [kinds[name] for name in needs]},
    )
    body = {
        "name": "Moss Imp",
        "role": "enemy",
        "directions": directions,
        "template_id": template["id"],
        "portrait": {"kind": "library", "ref": entry["id"]},
    }
    _, imp = post_json(workbench.base, "/catalog/characters/save", body)
    if clips:
        workbench.fakes.comfy = MediaComfyClient
    return imp["id"]


def open_view(workbench, page, name):
    """Moss Imp's page in the catalog on its view `name`: the view's button."""
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(workbench.base + "/#/catalog/characters")
    page.locator(".cat-item", has_text="Moss Imp").click()
    tab = page.locator(".cat-views").get_by_role("button", name=re.compile(f"^{name}"))
    tab.click()
    return tab


def its_moves(workbench, page, tmp_path, needs):
    with_portrait(workbench, tmp_path, needs)
    tab = open_view(workbench, page, "moves")
    expect(tab).to_contain_text(f"0/{len(needs)}")
    view = page.locator(".cat-pic")
    expect(view.get_by_role("list", name="moves").get_by_role("listitem")).to_have_count(len(needs))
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


def test_the_moves_it_needs_are_marked_made_in_their_rows_and_become_a_sheet(
    workbench, page, tmp_path, fox
):
    view = its_moves(workbench, page, tmp_path, ["idle", "walk"])
    for name in ("idle", "walk"):
        expect(row(view, name)).to_contain_text("the game needs it")
    clips_each(view, "1")
    bar = view.get_by_role("group", name="what to do with the moves")
    expect(bar).to_contain_text("0 on the sheet")
    expect(bar).to_contain_text("not made yet: idle, walk")
    expect(bar.get_by_role("button", name="build the sheet →")).to_be_disabled()

    bar.get_by_role("button", name="render the 2 missing").click()
    for name in ("idle", "walk"):
        expect(takes(view, name)).to_have_count(1, timeout=30000)
        # The newest is the move's until another is chosen.
        expect(takes(view, name).first).to_have_attribute("aria-pressed", "true")
    expect(bar).to_contain_text("2 on the sheet")

    bar.get_by_role("button", name="build the sheet →").click()
    view.get_by_role("button", name="build 2 moves").click()
    expect(view).to_contain_text("the sheet holds idle, walk", timeout=120000)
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

    row(view, "walk").get_by_role("button", name="render 2 of walk").click()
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

    # What was set up stays with the character while the app is open.
    page.locator(".cat-views").get_by_role("button", name="details").click()
    expect(view).to_have_count(0)
    page.locator(".cat-views").get_by_role("button", name=re.compile("^moves")).click()
    expect(row(view, "tail whip")).to_be_visible()
    expect(row(view, "run")).to_have_count(0)


def test_a_character_with_no_portrait_in_assets_says_so_and_leads_to_its_details(workbench, page):
    enemy(workbench)
    open_view(workbench, page, "moves")
    expect(page.get_by_text("Moss Imp has no portrait in assets")).to_be_visible()
    page.get_by_role("button", name="choose a portrait…").click()
    details = page.locator(".cat-views").get_by_role("button", name="details")
    expect(details).to_have_attribute("aria-pressed", "true")
