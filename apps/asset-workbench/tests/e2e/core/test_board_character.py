"""A catalog character's card on a board (board prototyping canvas 2026-11-13, E1; M1 step 3):
put on from the dock's *character…*, drawn from the catalog as it is now (portrait, name, what
is made, its animations playing), linked both ways (the character's *from the board* names the
board while a card is there), and dashed once the catalog no longer has the character. The
sheets and gifs are real, saved by the sheet step, so the page decodes them."""

from __future__ import annotations

import re

from conftest import get_json, post_json, put_json, until
from playwright.sync_api import expect

from e2e.catalog.test_catalog_playing import cast
from e2e.conftest import board_until


def _links(workbench, character, check):
    """Wait for the character's board links in the catalog to pass `check`."""

    def links():
        found = next(
            c
            for c in get_json(workbench.base, "/catalog.json")["characters"]
            if c["id"] == character
        )
        # In a tuple: the links passing `check` may be none at all.
        return (found["boards"],) if check(found["boards"]) else None

    return until(links, 9.0)[0]


# How many different pictures each sprite of a card's reel shows over half a second.
SHOWN = """async () => {
  const sprites = [...document.querySelectorAll('.bd-char-anim canvas')];
  const seen = sprites.map(() => new Set());
  await new Promise((done) => setTimeout(done, 250));
  const end = performance.now() + 500;
  while (performance.now() < end) {
    sprites.forEach((sprite, at) => seen[at].add(sprite.toDataURL()));
    await new Promise(requestAnimationFrame);
  }
  return seen.map((pictures) => pictures.size);
}"""


# A card's content against its frame: how much of it is cut off, and how far its last part
# stands from the card's foot (its padding and border, 9 px, when the frame fits).
FIT = """(card) => {
  const last = card.lastElementChild.getBoundingClientRect();
  return [card.scrollHeight - card.clientHeight, card.getBoundingClientRect().bottom - last.bottom];
}"""

# A card's head alone: its portrait, padding and border (cast.ts, HEAD_H).
HEAD = 62


def _put_fox_girl_from_the_dialog(page):
    """The dock's *character…*: Fox Girl's tile says what her card will, is picked and put on."""
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="character…"
    ).click()
    dialog = page.get_by_role("dialog", name="a character for the board")
    tiles = dialog.locator(".bd-cast-tile")
    expect(tiles).to_have_count(3)
    # A tile says what the card will: the role, how much is made, the made animations.
    tile = tiles.filter(has_text="Fox Girl")
    expect(tile.locator(".hint").first).to_have_text("player · 2 of 3 made")
    expect(tile.locator(".bd-cast-anims canvas")).to_have_count(2)
    expect(dialog).to_contain_text("3 characters in the catalog")
    # Nothing is picked yet; a click picks, and the filled button puts it on.
    put = dialog.get_by_role("button", name="put it on the board")
    expect(put).to_be_disabled()
    tile.click()
    expect(tile).to_have_attribute("aria-pressed", "true")
    put.click()
    expect(dialog).to_have_count(0)


def test_a_characters_card_shows_it_as_the_catalog_has_it_and_links_the_board(
    workbench, page, tmp_path
):
    made, _ = cast(workbench, tmp_path)
    fox = made["Fox Girl"]
    sheet = next(
        e["id"]
        for e in get_json(workbench.base, "/library.json")["entries"]
        if e["kind"] == "sheet"
    )
    portrait = {"kind": "library", "ref": sheet}
    assert (
        post_json(workbench.base, "/catalog/characters/save", {"id": fox, "portrait": portrait})[0]
        == 200
    )

    page.goto(workbench.base + "/#/board")
    _put_fox_girl_from_the_dialog(page)

    card = page.locator(".bd-item .bd-char-card")
    expect(card.locator(".bd-char-name")).to_have_text("Fox Girl")
    expect(card.locator(".bd-char-who .hint")).to_have_text("player · 40 px · 2 of 3 made")
    expect(card.locator("img.bd-char-portrait")).to_be_visible()
    # Its reel: the two made play on the board's clock; the one owed is no empty slot, it is a
    # mark on the card's bar.
    expect(card.locator(".bd-char-anim canvas")).to_have_count(2)
    expect(card.locator(".bd-char-anim")).to_have_count(2)
    expect(page.locator(".bd-bar .bd-char-owed")).to_have_text("owed: attack")
    # The card is as tall as what it holds, with no dragging: nothing cut, nothing spare.
    cut, spare = card.evaluate(FIT)
    assert cut == 0 and abs(spare - 9) < 1.5, (cut, spare)
    assert all(count > 1 for count in page.evaluate(SHOWN))
    switch = page.locator(".page-head .switch")
    expect(switch).to_be_visible()
    switch.click()
    assert page.evaluate(SHOWN) == [1, 1]
    switch.click()

    board = board_until(workbench.base, lambda b: len(b["items"]) == 1)
    (item,) = board["items"]
    assert (item["kind"], item["ref"], item["name"]) == ("character", fox, "Fox Girl")
    # The catalog links the character to the board by the card.
    (link,) = _links(workbench, fox, lambda boards: len(boards) == 1)
    assert link["item_ids"] == [item["id"]] and link["here"]

    # Its bar: no name field (the name is the catalog's), its parts laid out in a group.
    bar = page.locator(".bd-bar")
    expect(bar).to_contain_text("character · Fox Girl")
    expect(bar.get_by_label("name")).to_have_count(0)
    bar.get_by_role("button", name="lay out its parts").click()
    laid = board_until(workbench.base, lambda b: len(b["items"]) > 1)["items"]
    (group,) = [it for it in laid if it["kind"] == "group"]
    pictures = [it for it in laid if it["kind"] == "picture"]
    assert group["name"] == "Fox Girl" and pictures
    assert all(p["source"]["kind"] == "library" and p.get("group") == group["id"] for p in pictures)
    assert sheet in [p["source"]["ref"] for p in pictures]
    page.keyboard.press("Control+z")  # one step takes them all back
    board_until(workbench.base, lambda b: len(b["items"]) == 1)


def _card(workbench, name, role="enemy"):
    """A character of the catalog with its card `c1` on the board: the character's id."""
    status, made = post_json(
        workbench.base, "/catalog/characters/save", {"name": name, "role": role}
    )
    assert status == 200
    frame = {"x": 100, "y": 100, "w": 300, "h": 176}
    card = {"id": "c1", "kind": "character", **frame, "ref": made["id"], "name": "an old name"}
    assert put_json(workbench.base, "/board/board.json", {"items": [card], "edges": []})[0] == 200
    return made["id"]


def test_the_catalog_names_the_board_while_the_card_is_there_and_not_after(workbench, page):
    imp = _card(workbench, "Moss Imp")
    page.goto(workbench.base + "/#/board")
    _links(workbench, imp, lambda boards: [b["item_ids"] for b in boards] == [["c1"]])
    # The catalog's drawer names the board under *from the board*.
    page.locator('[data-id="c1"] .bd-char-card').click()
    page.locator(".bd-bar").get_by_role("button", name="open in the catalog →").click()
    expect(page.locator(".cat-boards .cat-board")).to_have_count(1)
    expect(page.locator(".cat-boards .cat-board.gone")).to_have_count(0)

    # Taken off the board, the link goes and the character stays; undone, the link is back.
    with page.expect_response(lambda r: "/catalog.json" in r.url):
        page.goto(workbench.base + "/#/board")
    expect(page.locator('[data-id="c1"] .bd-char-card')).to_be_visible()
    page.locator('[data-id="c1"] .bd-char-card').click()
    page.locator(".bd-bar").get_by_role("button", name="take off the board").click()
    board_until(workbench.base, lambda b: b["items"] == [])
    _links(workbench, imp, lambda boards: boards == [])
    assert [c["name"] for c in get_json(workbench.base, "/catalog.json")["characters"]] == [
        "Moss Imp"
    ]
    page.keyboard.press("Control+z")
    board_until(workbench.base, lambda b: len(b["items"]) == 1)
    _links(workbench, imp, lambda boards: [b["item_ids"] for b in boards] == [["c1"]])


def test_a_cards_sides_and_moves_open_its_page_in_the_catalog_on_that_view(workbench, page):
    _card(workbench, "Moss Imp")
    page.goto(workbench.base + "/#/board")
    page.locator('[data-id="c1"] .bd-char-card').click(button="right")
    expect(page.get_by_role("menuitem", name=re.compile("^sides…"))).to_contain_text(
        "on its page in the catalog"
    )
    page.get_by_role("menuitem", name=re.compile("^moves…")).click()
    views = page.locator(".cat-views")
    expect(views.get_by_role("button", name=re.compile("^moves"))).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.locator(".cat-item.on")).to_contain_text("Moss Imp")


def test_a_card_gone_while_the_board_was_not_open_is_unlinked_when_it_is(workbench, page):
    """The board is the truth: a card taken off before the page read the catalog (another window,
    an import, a slow read) is unlinked once the page has the catalog."""
    imp = _card(workbench, "Moss Imp")
    page.goto(workbench.base + "/#/board")
    _links(workbench, imp, lambda boards: [b["item_ids"] for b in boards] == [["c1"]])
    page.goto("about:blank")
    status, other = post_json(workbench.base, "/catalog/characters/save", {"name": "Bog Wisp"})
    assert status == 200
    card = {"id": "c2", "kind": "character", "x": 0, "y": 0, "w": 300, "h": 62}
    card |= {"ref": other["id"], "name": "Bog Wisp"}
    assert put_json(workbench.base, "/board/board.json", {"items": [card], "edges": []})[0] == 200
    page.goto(workbench.base + "/#/board")
    _links(workbench, imp, lambda boards: boards == [])
    _links(workbench, other["id"], lambda boards: [b["item_ids"] for b in boards] == [["c2"]])


def test_a_card_takes_the_catalogs_name_and_is_dashed_once_the_character_is_gone(workbench, page):
    imp = {"id": _card(workbench, "Moss Imp")}
    page.goto(workbench.base + "/#/board")
    shown = page.locator('[data-id="c1"] .bd-char-card')
    expect(shown.locator(".bd-char-name")).to_have_text("Moss Imp")
    # With nothing made the card is its head, and its frame is kept that high.
    expect(shown.locator(".bd-char-who .hint")).to_have_text("enemy · nothing made yet")
    expect(shown.locator(".bd-char-reel")).to_have_count(0)
    board_until(workbench.base, lambda b: b["items"][0]["h"] == HEAD)
    # Its handle changes its width only.
    shown.click()
    expect(page.locator(".bd-bar .bd-char-owed")).to_have_count(0)
    handle = page.locator(".bd-resize").bounding_box()
    page.mouse.move(handle["x"] + 3, handle["y"] + 3)
    page.mouse.down()
    page.mouse.move(handle["x"] + 63, handle["y"] + 83, steps=4)
    page.mouse.up()
    board_until(workbench.base, lambda b: (b["items"][0]["w"], b["items"][0]["h"]) == (360, HEAD))
    page.keyboard.press("Escape")
    # The board's copy of the name follows, and the list names the card by it.
    board_until(workbench.base, lambda b: b["items"][0]["name"] == "Moss Imp")
    expect(page.locator(".layer-row").filter(has_text="Moss Imp")).to_contain_text("character")
    _links(workbench, imp["id"], lambda boards: [b["item_ids"] for b in boards] == [["c1"]])

    assert post_json(workbench.base, "/catalog/characters/remove", {"id": imp["id"]})[0] == 200
    page.reload()
    gone = page.locator('[data-id="c1"] .bd-char-card.gone')
    expect(gone.locator(".bd-char-name")).to_have_text("Moss Imp")
    expect(gone).to_contain_text("no longer in the catalog")
    gone.click()
    bar = page.locator(".bd-bar")
    expect(bar.get_by_role("button", name="lay out its parts")).to_have_count(0)
    expect(bar.get_by_role("button", name="open in the catalog →")).to_have_count(0)
    bar.get_by_role("button", name="take off the board").click()
    board_until(workbench.base, lambda b: b["items"] == [])


def test_the_character_dialog_searches_and_marks_who_is_on_the_board(workbench, page):
    _card(workbench, "Moss Imp")
    for name, role in (("Ember", "player"), ("Old Guard", "npc")):
        body = {"name": name, "role": role}
        assert post_json(workbench.base, "/catalog/characters/save", body)[0] == 200
    page.goto(workbench.base + "/#/board")
    expect(page.locator('[data-id="c1"] .bd-char-card')).to_be_visible()
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="character…"
    ).click()
    dialog = page.get_by_role("dialog", name="a character for the board")
    tiles = dialog.locator(".bd-cast-tile")
    expect(tiles).to_have_count(3)
    # A chooser of the one set: 880 wide and one height, the grid scrolling in it.
    expect(dialog).to_have_class(re.compile(r"\bchooser\b"))
    # The one with a card here is marked and is no button.
    there = dialog.locator(".bd-cast-tile.there")
    expect(there).to_have_count(1)
    expect(there).to_contain_text("Moss Imp")
    expect(there).to_contain_text("on this board")
    expect(dialog.get_by_role("button", name=re.compile("Moss Imp"))).to_have_count(0)
    expect(tiles.filter(has_text="Ember")).to_contain_text("player · nothing made")
    expect(tiles.filter(has_text="Ember")).to_contain_text("nothing made yet")

    # The search reads names and roles; nothing matching says so and clears.
    search = dialog.get_by_label("search a name or a role")
    expect(search).to_be_focused()
    search.fill("zzz")
    expect(tiles).to_have_count(0)
    dialog.get_by_role("button", name="clear the search").click()
    expect(tiles).to_have_count(3)
    search.fill("npc")
    expect(tiles).to_have_count(1)
    expect(tiles).to_contain_text("Old Guard")
    # Enter in the search puts on the one it leaves.
    search.press("Enter")
    expect(dialog).to_have_count(0)
    board = board_until(workbench.base, lambda b: len(b["items"]) == 2)
    assert board["items"][1]["name"] == "Old Guard"

    # A double-click on a tile puts it on too.
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="character…"
    ).click()
    expect(dialog.locator(".bd-cast-tile.there")).to_have_count(2)
    tiles.filter(has_text="Ember").dblclick()
    expect(dialog).to_have_count(0)
    board_until(workbench.base, lambda b: len(b["items"]) == 3)


def test_a_new_card_lands_clear_of_its_own_bar(workbench, page):
    # 2026-11-14: a card put from the dock landed at the top of the view and came selected, so
    # its own bar covered its head. Here everything from the middle of the view down is taken,
    # so the nearest free spot is at the view's top.
    body = {"name": "Moss Imp", "role": "enemy"}
    assert post_json(workbench.base, "/catalog/characters/save", body)[0] == 200
    floor = {"id": "floor", "kind": "note", "x": -2000, "y": 100, "w": 5000, "h": 3000, "text": "."}
    assert put_json(workbench.base, "/board/board.json", {"items": [floor], "edges": []})[0] == 200
    page.goto(workbench.base + "/#/board")
    expect(page.locator('[data-id="floor"]')).to_be_visible()
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="character…"
    ).click()
    dialog = page.get_by_role("dialog", name="a character for the board")
    dialog.locator(".bd-cast-tile").dblclick()
    expect(dialog).to_have_count(0)
    card = page.locator(".bd-item .bd-char-card")
    expect(card).to_be_visible()
    bar = page.locator(".bd-bar")
    expect(bar).to_contain_text("character · Moss Imp")
    board = board_until(workbench.base, lambda b: len(b["items"]) == 2)
    assert board["items"][1]["h"] == HEAD
    page.wait_for_timeout(200)
    foot_of_bar = bar.bounding_box()["y"] + bar.bounding_box()["height"]
    assert card.bounding_box()["y"] >= foot_of_bar, (card.bounding_box(), bar.bounding_box())
