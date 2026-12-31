"""The board place (idea board canvas 2026-10-25): first on the rail, notes written in markdown,
pictures, groups and relations between things, kept as the board changes."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest
from conftest import get_json, png, post_json, put_json, render, upload
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import board_until, open_shelf, page_until

SHOTS = os.environ.get("BOARD_SHOTS")


def _shot(page, name):
    if SHOTS:
        page.screenshot(path=str(Path(SHOTS) / f"{name}.png"))


def _picture(base, colour=(200, 80, 40)):
    _, made = post_json(base, "/board/picture", {"upload": upload("fox.png", png(120, 90, colour))})
    return made


def test_the_board_is_first_on_the_rail_and_starts_empty(workbench, page):
    page.goto(workbench.base + "/#/board")
    places = page.locator(".places .place")
    expect(places.first).to_have_class(re.compile(r"\bplace-board\b"))
    expect(places.first).to_have_attribute("aria-current", "page")
    expect(page.locator(".place-layers")).to_have_class(re.compile(r"\bflow-last\b"))
    expect(page.get_by_text("what is the game about?")).to_be_visible()
    _shot(page, "empty")


def test_a_double_click_on_a_groups_frame_selects_the_group(workbench, page):
    _hero(workbench.base)
    page.goto(workbench.base + "/#/board")
    group = page.locator(".bd-group[data-id='g']")
    expect(group).to_be_visible()
    notes = page.locator(".bd-note").count()
    frame = group.bounding_box()
    # Its bottom-right corner, clear of the things it holds (they sit at its top-left).
    group.dblclick(position={"x": frame["width"] - 24, "y": frame["height"] - 24})
    expect(group).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator(".bd-note")).to_have_count(notes)  # no note was added


def test_a_note_is_written_in_markdown_and_kept(workbench, page):
    page.goto(workbench.base + "/#/board")
    stage = page.locator(".bd-stage")
    expect(page.get_by_text("what is the game about?")).to_be_visible()
    stage.dblclick(position={"x": 200, "y": 160})
    text = page.get_by_label("the note, in markdown")
    expect(text).to_be_focused()
    text.fill("# Fox Girl\nA **shy** fox.\n- [ ] jump\n- [x] walk\ncolour `#c84b2c`")
    text.press("Escape")
    note = page.locator(".bd-note").first
    expect(note.locator("h3")).to_have_text("Fox Girl")
    expect(note.locator("strong")).to_have_text("shy")
    expect(note.locator(".md-hex")).to_contain_text("#c84b2c")
    board = board_until(
        workbench.base,
        lambda b: b["items"] and b["items"][0].get("text", "").startswith("# Fox Girl"),
    )
    assert board["items"][0]["kind"] == "note"
    note.get_by_role("checkbox", name="jump").click()
    board_until(workbench.base, lambda b: "- [x] jump" in b["items"][0]["text"])
    page.keyboard.press("Control+z")
    board_until(workbench.base, lambda b: "- [ ] jump" in b["items"][0]["text"])


def test_things_are_grouped_related_and_named(workbench, page):
    fox = _picture(workbench.base)
    sword = _picture(workbench.base, (180, 190, 210))
    put_json(
        workbench.base,
        "/board/board.json",
        {
            "items": [
                {
                    "id": "fox",
                    "kind": "picture",
                    "x": 40,
                    "y": 40,
                    "w": 160,
                    "h": 120,
                    "source": fox["source"],
                    "name": "Fox Girl",
                },
                {
                    "id": "note",
                    "kind": "note",
                    "x": 40,
                    "y": 200,
                    "w": 200,
                    "h": 100,
                    "text": "carries a lantern; see [[Lantern blade]]",
                },
                {
                    "id": "sword",
                    "kind": "picture",
                    "x": 480,
                    "y": 60,
                    "w": 120,
                    "h": 90,
                    "source": sword["source"],
                    "name": "Lantern blade",
                },
                {
                    "id": "sw",
                    "kind": "swatch",
                    "x": 480,
                    "y": 220,
                    "w": 120,
                    "h": 46,
                    "colours": ["#c84b2c", "#f0bb5a"],
                },
            ],
            "edges": [],
        },
    )
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-picture")).to_have_count(2)
    expect(page.locator(".md-link")).to_have_text("Lantern blade")

    # A box drawn round the fox and its note selects both; ctrl+G groups them and asks for a name.
    fox_box = page.locator('[data-id="fox"]').bounding_box()
    note_box = page.locator('[data-id="note"]').bounding_box()
    page.mouse.move(fox_box["x"] - 15, fox_box["y"] - 15)
    page.mouse.down()
    page.mouse.move(
        note_box["x"] + note_box["width"] + 10, note_box["y"] + note_box["height"] + 10, steps=6
    )
    page.mouse.up()
    expect(page.locator(".bd-bar")).to_contain_text("2 selected")
    page.keyboard.press("Control+g")
    name = page.get_by_label("name")
    expect(name).to_be_focused()
    name.fill("Fox Girl · the hero")
    board = board_until(
        workbench.base,
        lambda b: any(
            i["kind"] == "group" and i["name"] == "Fox Girl · the hero" for i in b["items"]
        ),
    )
    group = next(i for i in board["items"] if i["kind"] == "group")
    assert {i["id"] for i in board["items"] if i.get("group") == group["id"]} == {"fox", "note"}

    # The fox to the sword: picked both, L relates them, and the line is named.
    page.locator('[data-id="fox"]').click()
    page.locator('[data-id="sword"]').click(modifiers=["Shift"])
    page.keyboard.press("l")
    label = page.locator(".bd-bar input").first
    label.fill("favourite weapon")
    expect(page.locator(".bd-edge-label")).to_have_text("favourite weapon")
    board = board_until(
        workbench.base, lambda b: b["edges"] and b["edges"][0]["label"] == "favourite weapon"
    )
    assert (board["edges"][0]["from"], board["edges"][0]["to"]) == ("fox", "sword")

    page.locator('[data-id="fox"]').click()
    expect(page.locator(".bd-relations")).to_contain_text("favourite weapon")
    expect(page.locator(".bd-relations")).to_contain_text("Lantern blade")
    _shot(page, "related")

    # A link in a note shows what it names.
    page.locator(".md-link").click()
    expect(page.locator('[data-id="sword"]')).to_have_class(re.compile(r"\bon\b"))
    page.keyboard.press("Delete")
    board = board_until(workbench.base, lambda b: not any(i["id"] == "sword" for i in b["items"]))
    assert board["edges"] == []


def test_the_dock_adds_and_zooms_and_the_empty_board_offers_the_same(workbench, page):
    # Board add canvas 2026-10-26, D: the adds and the zoom in one dock at the canvas' foot.
    page.goto(workbench.base + "/#/board")
    empty = page.locator(".bd-empty-actions")
    dock = page.get_by_role("toolbar", name="add to the board")
    names = ["note", "page", "add…", "colours"]
    for name in names:
        expect(empty.get_by_role("button", name=name, exact=True)).to_be_visible()
        expect(dock.get_by_role("button", name=name, exact=True)).to_be_visible()
    expect(page.locator(".page-head-tools")).to_have_count(0)  # the head is one line
    zoom = page.get_by_role("group", name="zoom")
    expect(zoom.get_by_role("button", name="fit")).to_be_disabled()
    dock.get_by_role("button", name="note", exact=True).click()
    text = page.get_by_label("the note, in markdown")
    expect(text).to_be_focused()
    text.fill("a lantern")
    text.press("Escape")
    board_until(workbench.base, lambda b: [i["text"] for i in b["items"]] == ["a lantern"])
    expect(empty).to_have_count(0)
    expect(zoom).to_contain_text("100%")
    zoom.get_by_role("button", name="zoom in").click()
    expect(zoom).to_contain_text("125%")
    zoom.get_by_role("button", name="zoom out").click()
    expect(zoom).to_contain_text("100%")
    expect(zoom.get_by_role("button", name="fit")).to_be_enabled()
    _shot(page, "dock")


def test_each_kind_is_added_and_changed_from_its_own_menus_and_bar(workbench, page):
    # What board/kinds.tsx gives each kind: its dock and board-menu entries, its bar, its own menu entries.
    page.goto(workbench.base + "/#/board")
    expect(page.get_by_text("what is the game about?")).to_be_visible()
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="colours"
    ).click()
    expect(page.locator(".bd-swatch .bd-colour")).to_have_count(1)
    page.get_by_role("button", name="add a colour").click()
    page.get_by_role("menuitem", name="a new colour…").click()
    expect(page.locator(".bd-swatch .bd-colour")).to_have_count(2)
    # The new colour is changed in the swatch's sheet, which it opens.
    expect(page.get_by_role("dialog", name="the swatch's colours")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog", name="the swatch's colours")).to_have_count(0)
    board = board_until(
        workbench.base, lambda b: b["items"] and len(b["items"][0].get("colours", [])) == 2
    )
    assert board["items"][0]["kind"] == "swatch" and board["items"][0]["w"] == 120

    page.locator(".bd-stage").click(button="right", position={"x": 500, "y": 400})
    page.get_by_role("menuitem", name="page here").click()
    text = page.get_by_label("the page, in markdown")
    expect(text).to_be_focused()
    text.fill("# Lore")
    text.press("Escape")
    expect(page.locator(".bd-page-title")).to_have_text("Lore")
    note = board_until(workbench.base, lambda b: any(i.get("page") for i in b["items"]))["items"][
        -1
    ]
    assert (note["kind"], note["w"], note["h"]) == ("note", 520, 420)

    page.locator(f'[data-id="{note["id"]}"] .bd-page-head').click(button="right")
    expect(page.get_by_role("menuitem", name="open")).to_be_visible()
    expect(page.get_by_role("menuitem", name="name it…")).to_have_count(0)
    page.get_by_role("menuitem", name="make it a note").click()
    expect(page.locator(".bd-page")).to_have_count(0)
    board_until(workbench.base, lambda b: not any(i.get("page") for i in b["items"]))
    expect(page.locator(".bd-bar")).to_contain_text("write")


def _apart(a, b):
    return (
        a["x"] + a["w"] <= b["x"]
        or b["x"] + b["w"] <= a["x"]
        or a["y"] + a["h"] <= b["y"]
        or b["y"] + b["h"] <= a["y"]
    )


def _landed_free(base, page, count):
    """The newest of `count` things on the saved board, once it is there: clear of every other
    thing (a group's frame too), in no group, and in sight."""
    board = board_until(base, lambda b: len(b["items"]) == count)
    new = board["items"][-1]
    over = [it["id"] for it in board["items"][:-1] if not _apart(new, it)]
    assert over == [] and "group" not in new, (new, over)
    expect(page.locator(f'[data-id="{new["id"]}"]')).to_be_in_viewport(ratio=0.9)
    return new


def test_a_thing_added_from_the_dock_lands_in_free_space(workbench, page, tmp_path):
    # 2026-11-12: a picture from the dock landed in the middle of the view, over the notes of
    # the group fitted there. A thing given no point goes beside what the board holds.
    _hero(workbench.base)
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-group[data-id='g']")).to_be_visible()
    page.get_by_role("group", name="zoom").get_by_role("button", name="fit").click()
    dock = page.get_by_role("toolbar", name="add to the board")

    # One put at a point stays under the pointer: the board menu's note, on the bare plane.
    stage = page.locator(".bd-stage")
    stage.click(button="right", position={"x": 40, "y": 40})
    page.get_by_role("menuitem", name="note here").click()
    text = page.get_by_label("the note, in markdown")
    text.fill("at the pointer")
    text.press("Escape")
    at_pointer = page.locator(".bd-note", has_text="at the pointer").bounding_box()
    plane = stage.bounding_box()
    assert abs(at_pointer["x"] - plane["x"] - 40) < 3 and abs(at_pointer["y"] - plane["y"] - 40) < 3
    board_until(workbench.base, lambda b: len(b["items"]) == 5)

    dock.get_by_role("button", name="note", exact=True).click()
    text = page.get_by_label("the note, in markdown")
    expect(text).to_be_focused()
    text.fill("from the dock")
    text.press("Escape")
    _landed_free(workbench.base, page, 6)

    dock.get_by_role("button", name="colours", exact=True).click()
    assert _landed_free(workbench.base, page, 7)["kind"] == "swatch"

    dialog = open_shelf(page, "pictures")
    expect(dialog.get_by_role("button", name="from disk…")).to_be_visible()
    file = tmp_path / "lantern.png"
    Image.new("RGB", (120, 90), (240, 190, 90)).save(file, "PNG")
    dialog.get_by_label("choose image files").set_input_files(str(file))
    assert _landed_free(workbench.base, page, 8)["kind"] == "picture"
    # The shelf stays, and its dock button closes it.
    add = dock.get_by_role("button", name="add…", exact=True)
    expect(add).to_have_attribute("aria-pressed", "true")
    add.click()
    expect(dialog).to_have_count(0)

    # The N key's note has no point either.
    page.keyboard.press("n")
    text = page.get_by_label("the note, in markdown")
    expect(text).to_be_focused()
    text.press("Escape")
    _landed_free(workbench.base, page, 9)
    _shot(page, "dock-free")


def test_a_page_is_a_card_and_is_written_in_its_drawer(workbench, page):
    # Board page canvas 2026-10-27, P1 + E1: a page is a document card on the board; it opens in a wide
    # drawer from the dock, a double-click, Enter and the bar. Page editor canvas, A: the title is the
    # head and the first heading, the text under it is written apart; a row and keys put marks in.
    page.goto(workbench.base + "/#/board")
    expect(page.get_by_text("what is the game about?")).to_be_visible()
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="page", exact=True
    ).click()
    expect(page.get_by_role("dialog", name="untitled page")).to_be_visible()
    text = page.get_by_label("the page, in markdown")
    expect(text).to_be_focused()
    expect(page.locator(".bd-page-empty")).to_contain_text("nothing written yet")
    page.get_by_label("the page's title").fill("Lore")
    expect(text).to_have_value("")
    text.fill(
        "The fox girl guards the lantern road.\n\n- [ ] name the villages\n- [x] pick the palette\n\nShe fears the [[Lantern blade]]."
    )
    expect(page.get_by_label("the page's title")).to_have_value("Lore")
    # It opens on write; side by side shows the preview beside it.
    expect(page.locator(".bd-page-preview")).to_have_count(0)
    page.get_by_role("group", name="how the page is shown").get_by_role(
        "button", name="side by side"
    ).click()
    expect(page.locator(".bd-page-preview")).to_contain_text("name the villages")
    text.focus()
    drawer = page.get_by_role("dialog", name="Lore")
    expect(drawer).to_contain_text("ideas · 20 words · 1 / 2 to-dos")
    # ctrl+B wraps the selection; the quote button marks the caret's line.
    text.evaluate(
        "(el) => { const at = el.value.indexOf('lantern road'); el.setSelectionRange(at, at + 12); }"
    )
    page.keyboard.press("Control+b")
    expect(text).to_have_value(re.compile(r"guards the \*\*lantern road\*\*\."))
    text.press("Control+End")
    page.get_by_role("toolbar", name="put markdown in").get_by_role("button", name="quote").click()
    expect(text).to_have_value(re.compile(r"\n> She fears the \[\[Lantern blade\]\]\.$"))
    expect(page.locator(".bd-page-tone .t-strong")).to_have_text("lantern road")
    _shot(page, "page-drawer")
    page.get_by_role("group", name="how the page is shown").get_by_role(
        "button", name="preview"
    ).click()
    expect(text).to_have_count(0)
    page.get_by_role("group", name="how the page is shown").get_by_role(
        "button", name="side by side"
    ).click()
    page.keyboard.press("Escape")
    expect(drawer).to_have_count(0)
    card = page.locator(".bd-page")
    expect(card.locator(".bd-page-title")).to_have_text("Lore")
    expect(card.locator(".bd-page-excerpt")).to_contain_text("lantern road")
    expect(card.locator(".bd-page-foot")).to_contain_text("1 / 2 to-dos")
    expect(card.locator(".bd-page-foot")).to_contain_text("1 link")
    board_until(
        workbench.base,
        lambda b: any(
            i.get("page") and i["text"].startswith("# Lore\n\nThe fox girl") for i in b["items"]
        ),
    )

    card.locator(".bd-page-head").dblclick()
    expect(page.get_by_role("dialog", name="Lore")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog", name="Lore")).to_have_count(0)
    # Closed, it is written nowhere: its handle is back and a press takes it.
    expect(page.locator(".bd-resize")).to_have_count(1)
    page.keyboard.press("Enter")  # the page is still selected
    expect(page.get_by_role("dialog", name="Lore")).to_be_visible()
    page.get_by_role("dialog", name="Lore").get_by_role("button", name="close").first.click()
    expect(page.get_by_role("dialog", name="Lore")).to_have_count(0)
    page.locator(".bd-bar").get_by_role("button", name="open").click()
    expect(page.get_by_role("dialog", name="Lore")).to_be_visible()
    # Delete reaches no board key while the drawer is open.
    page.get_by_role("group", name="how the page is shown").get_by_role(
        "button", name="side by side"
    ).focus()
    page.keyboard.press("Delete")
    expect(card).to_have_count(1)


def test_a_pages_lists_go_on_and_its_colours_undo(workbench, page):
    # Enter goes on with a list, a to-do (its box empty) or a numbered line, and ends it on an empty
    # one; Tab indents a list's lines. A colour from the picker shows underlined in it, and one undo
    # takes it out once back in the text.
    page.goto(workbench.base + "/#/board")
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="page", exact=True
    ).click()
    text = page.get_by_label("the page, in markdown")
    expect(text).to_be_focused()
    # Its focus did not scroll the board to the text while the sheet rose (it jumped 312px).
    assert page.evaluate("document.querySelector('.bd-holder').scrollTop") == 0
    text.press_sequentially("- [x] name the villages")
    text.press("Enter")
    expect(text).to_have_value("- [x] name the villages\n- [ ] ")
    text.press("Tab")
    expect(text).to_have_value("- [x] name the villages\n  - [ ] ")
    text.press("Shift+Tab")
    text.press("Enter")
    expect(text).to_have_value("- [x] name the villages\n")
    text.press_sequentially("1. one")
    text.press("Enter")
    text.press_sequentially("two")
    expect(text).to_have_value("- [x] name the villages\n1. one\n2. two")
    text.press("Enter")
    text.press("Enter")
    text.press_sequentially("roofs ")
    before = "- [x] name the villages\n1. one\n2. two\nroofs "
    expect(text).to_have_value(before)

    page.locator(".bd-page-colour .color-box").click()
    page.get_by_role("dialog", name="a colour").get_by_label("hex").fill("#6b8f5a")
    expect(text).to_have_value(before + "`#6b8f5a`")
    expect(page.locator(".bd-page-tone .t-hex")).to_have_text("`#6b8f5a`")
    _shot(page, "page-lists")
    page.keyboard.press("Escape")
    text.click()
    text.press("Control+End")
    text.press("Control+z")
    expect(text).to_have_value(before)


def _swatch_board(base, names=None):
    swatch = {
        "id": "sw",
        "kind": "swatch",
        # Low on the board and left of the dock, which is one line wide beside the list.
        "x": -40,
        "y": 520,
        "w": 120,
        "h": 46,
        "colours": ["#c84b2c", "#f0bb5a", "#2e5c46"],
    }
    if names:
        swatch["names"] = names
    put_json(base, "/board/board.json", {"items": [swatch], "edges": []})


def test_a_swatch_is_changed_in_its_sheet(workbench, page):
    # Board palette canvas 2026-10-27, C as a sheet + D3: a double-click opens the swatch's colours
    # over the board's foot, a row per colour; names go with their colours; + adds shades; the
    # sheet is one undo.
    _swatch_board(workbench.base)
    page.goto(workbench.base + "/#/board")
    page.locator('[data-id="sw"]').dblclick()
    sheet = page.get_by_role("dialog", name="the swatch's colours")
    expect(sheet).to_be_visible()
    rows = sheet.locator(".bd-sw-row")
    expect(rows).to_have_count(3)
    # It was low on the board; the board moved it up above the sheet.
    page.wait_for_timeout(300)
    swatch_box = page.locator('[data-id="sw"]').bounding_box()
    assert swatch_box["y"] + swatch_box["height"] < sheet.bounding_box()["y"]

    sheet.get_by_label("colour 1's name").fill("coat")
    sheet.get_by_label("colour 3's hex").fill("#3d2b3f")
    sheet.get_by_role("button", name="take colour 2 off").click()
    expect(rows).to_have_count(2)
    sheet.get_by_role("button", name="move colour 2").focus()
    page.keyboard.press("Alt+ArrowUp")
    expect(sheet.get_by_label("colour 2's name")).to_have_value("coat")
    expect(sheet.get_by_role("button", name="move colour 1")).to_be_focused()
    sheet.get_by_role("button", name="add a colour").click()
    page.get_by_role("menuitem", name="shades of colour 1").click()
    expect(rows).to_have_count(4)
    _shot(page, "swatch-sheet")
    board = board_until(workbench.base, lambda b: len(b["items"][0]["colours"]) == 4)
    swatch = board["items"][0]
    # A darker and a lighter of the chosen (the moved one) stand either side of it.
    assert swatch["colours"][1] == "#3d2b3f" and swatch["colours"][3] == "#c84b2c"
    assert swatch["names"] == ["", "", "", "coat"]
    assert len(set(swatch["colours"])) == 4

    # A new colour opens its picker, whole on the screen; Escape closes the picker, then the sheet.
    sheet.get_by_role("button", name="add a colour").click()
    page.get_by_role("menuitem", name="a new colour…").click()
    picker = page.get_by_role("dialog", name="colour 5")
    expect(picker).to_be_visible()
    box = picker.bounding_box()
    assert box["y"] >= 0 and box["y"] + box["height"] <= page.viewport_size["height"]
    page.keyboard.press("Escape")
    expect(picker).to_have_count(0)
    expect(sheet).to_be_visible()
    page.keyboard.press("Escape")
    expect(sheet).to_have_count(0)
    expect(page.locator(".bd-swatch .bd-colour")).to_have_count(5)
    page.keyboard.press("Control+z")
    expect(page.locator(".bd-swatch .bd-colour")).to_have_count(3)


def test_a_press_on_the_board_closes_a_sheet(workbench, page):
    # A sheet is for the thing it opened on: a press on the board around it closes it, a press
    # inside it (its add menu) does not.
    _swatch_board(workbench.base)
    page.goto(workbench.base + "/#/board")
    page.locator('[data-id="sw"]').dblclick()
    sheet = page.get_by_role("dialog", name="the swatch's colours")
    expect(sheet).to_be_visible()
    sheet.get_by_role("button", name="add a colour").click()
    expect(page.get_by_role("menuitem", name="shades of colour 1")).to_be_visible()
    page.keyboard.press("Escape")
    expect(sheet).to_be_visible()
    page.mouse.click(700, 260)
    expect(sheet).to_have_count(0)

    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="page", exact=True
    ).click()
    drawer = page.get_by_role("dialog", name="untitled page")
    expect(drawer).to_be_visible()
    page.mouse.click(700, 220)
    expect(drawer).to_have_count(0)


def test_a_hash_in_a_page_puts_in_one_of_the_boards_colours(workbench, page):
    # Board palette canvas 2026-10-27, P2: # after a space lists the board's colours at the caret,
    # narrowed by a hex or a name; Enter puts it in as `#hex`; Escape closes the list, not the page.
    _swatch_board(workbench.base, names=["coat", "lantern", ""])
    page.goto(workbench.base + "/#/board")
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="page", exact=True
    ).click()
    text = page.get_by_label("the page, in markdown")
    expect(text).to_be_focused()
    text.press_sequentially("roofs #")
    colours = page.get_by_role("listbox", name="the board's colours")
    expect(colours.get_by_role("option")).to_have_count(3)
    text.press_sequentially("la")
    expect(colours.get_by_role("option")).to_have_text(["lantern#f0bb5a"])
    _shot(page, "page-hash")
    text.press("Enter")
    expect(text).to_have_value("roofs `#f0bb5a`")
    expect(colours).to_have_count(0)

    text.press_sequentially(" and #2e")
    expect(colours.get_by_role("option")).to_have_count(1)
    text.press("Escape")
    expect(colours).to_have_count(0)
    expect(text).to_be_visible()
    text.press_sequentially("5c46")
    expect(text).to_have_value("roofs `#f0bb5a` and #2e5c46")


def test_the_hand_off_makes_from_the_board_or_the_selection(workbench, page):
    # An empty board has nothing to carry on: no button.
    page.goto(workbench.base + "/#/board")
    expect(page.get_by_role("heading", name="board")).to_be_visible()
    handoff = page.locator(".bd-handoff")
    expect(handoff).to_have_count(0)

    # Nothing selected: make… from everything on the board, its line what the make would read.
    _hero(workbench.base)
    page.reload()
    expect(handoff.locator(".bd-handoff-title")).to_have_text("make from the board… →")
    expect(handoff.locator(".hint")).to_have_text("reads 1 note · 1 picture · 1 swatch")
    # A menu button: a second press closes what the first opened.
    handoff.click()
    expect(page.get_by_role("menuitem", name=re.compile("^prompts…"))).to_be_visible()
    handoff.click()
    expect(page.get_by_role("menuitem", name=re.compile("^prompts…"))).to_have_count(0)
    handoff.click()
    # The same makes the group's own menu offers, and the same dialog.
    for name in (
        "add to the catalog…",
        "prompts…",
        "palette for generate",
        "describe the pictures",
    ):
        expect(page.get_by_role("menuitem", name=re.compile("^" + re.escape(name)))).to_be_visible()
    page.get_by_role("menuitem", name=re.compile("^prompts…")).click()
    dialog = page.locator(".dialog[aria-label='prompts from the board']")
    expect(dialog).to_contain_text("prompts from Ember")
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    # A selection: make… from it alone.
    page.locator(".bd-note", has_text="carries a lantern").click()
    expect(handoff.locator(".bd-handoff-title")).to_have_text("make from the selection… →")
    expect(handoff.locator(".hint")).to_have_text("reads 1 note")
    handoff.click()
    expect(page.get_by_role("menuitem", name=re.compile("^add to the catalog…"))).to_have_count(0)
    page.get_by_role("menuitem", name=re.compile("^prompts…")).click()
    expect(dialog).to_be_visible()
    page.keyboard.press("Escape")


def test_the_hand_off_goes_to_the_prompts_the_board_made(workbench, page):
    # One make kept on two things is one make: its prompts are counted once.
    _hero(workbench.base)
    board = get_json(workbench.base, "/board/board.json")
    link = {"kind": "prompts", "label": "6 prompts · tab 2", "tab": "2"}
    for item in board["items"]:
        if item["id"] in ("fox", "note"):
            item["made"] = [link]
    assert put_json(workbench.base, "/board/board.json", board)[0] == 200
    page.goto(workbench.base + "/#/board")
    handoff = page.locator(".bd-handoff")
    expect(handoff.locator(".bd-handoff-title")).to_have_text("6 prompts wait in generate →")
    expect(handoff.locator(".hint")).to_have_text("from 2 things")
    handoff.click()
    expect(page.locator(".place-generate")).to_have_attribute("aria-current", "page")


def _hero(base):
    """A group holding a picture, a note and a swatch: Ember, the hero."""
    fox = _picture(base)
    put_json(
        base,
        "/board/board.json",
        {
            "items": [
                {"id": "g", "kind": "group", "x": 20, "y": 20, "w": 520, "h": 360, "name": "Ember"},
                {
                    "id": "fox",
                    "kind": "picture",
                    "x": 50,
                    "y": 70,
                    "w": 160,
                    "h": 120,
                    "source": fox["source"],
                    "name": "fox",
                    "group": "g",
                },
                {
                    "id": "note",
                    "kind": "note",
                    "x": 240,
                    "y": 70,
                    "w": 220,
                    "h": 120,
                    "text": "carries a lantern, shy",
                    "group": "g",
                },
                {
                    "id": "sw",
                    "kind": "swatch",
                    "x": 50,
                    "y": 230,
                    "w": 120,
                    "h": 46,
                    "colours": ["#c84b2c", "#f0bb5a"],
                    "group": "g",
                },
            ],
            "edges": [],
        },
    )


def _make(page, what):
    page.locator(".bd-group-title", has_text="Ember").click(button="right")
    page.get_by_role("menuitem", name=re.compile(what)).click()


def test_a_groups_swatches_are_saved_as_a_palette_for_every_game_and_the_board_stays(
    workbench, page
):
    _hero(workbench.base)
    page.goto(workbench.base + "/#/board")
    before = get_json(workbench.base, "/board/board.json")
    _make(page, "^save as palette…")
    dialog = page.get_by_role("dialog", name="save as a palette")
    expect(dialog.get_by_label("palette name")).to_have_value("Ember")
    dialog.get_by_role("button", name="save", exact=True).click()
    expect(dialog).to_have_count(0)
    kept = get_json(workbench.base, "/palettes.json")["palettes"]
    assert [(p["name"], p["made_from"]) for p in kept] == [("Ember", "board swatches")]
    assert [c["hex"] for c in kept[0]["colours"]] == ["#c84b2c", "#f0bb5a"]
    # The palette lives in the home: nothing on the board is made or linked.
    assert get_json(workbench.base, "/board/board.json")["items"] == before["items"]


def test_a_group_is_made_into_prompts_in_a_new_tab(workbench, page):
    _hero(workbench.base)
    page.goto(workbench.base + "/#/board")
    _make(page, "prompts")
    dialog = page.locator(".dialog[aria-label='prompts from the board']")
    expect(dialog).to_contain_text("prompts from Ember")
    dialog.get_by_label(re.compile("picture, described first")).uncheck()
    dialog.get_by_role("button", name="write, stay here").click()

    chip = page.locator(".bd-group .bd-made .fchip")
    expect(chip).to_contain_text(re.compile(r"→ \d+ prompts? · tab 2"))
    tabs = get_json(workbench.base, "/generate/tabs")
    assert tabs["active"] == "2" and len(tabs["tabs"]) == 2
    assert get_json(workbench.base, "/prompts.json")["prompts"], (
        "the new tab holds what was written"
    )
    board = board_until(workbench.base, lambda b: b["items"][0].get("made"))
    assert (
        board["items"][0]["made"][0]["kind"] == "prompts"
        and board["items"][0]["made"][0]["tab"] == "2"
    )
    # The group is still selected, so the hand-off offers to make from it again; with nothing
    # selected it says what the board made.
    handoff = page.locator(".bd-handoff")
    expect(handoff.locator(".bd-handoff-title")).to_have_text("make from the selection… →")
    page.keyboard.press("Escape")
    expect(handoff.locator(".bd-handoff-title")).to_have_text(
        re.compile(r"^\d+ prompts? waits? in generate →$")
    )
    expect(handoff.locator(".hint")).to_have_text("from 1 group")
    _shot(page, "made")

    # The chip goes to the tab's prompts.
    chip.click()
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")


def test_a_group_is_made_into_a_character_and_its_palette_handed_to_generate(workbench, page):
    _hero(workbench.base)
    page.goto(workbench.base + "/#/board")
    _make(page, "add to the catalog")
    dialog = page.get_by_role("dialog", name="add to the catalog")
    expect(dialog.get_by_label("name", exact=True)).to_have_value("Ember")
    expect(dialog.get_by_label("look description")).to_have_value("carries a lantern, shy")
    dialog.get_by_role("button", name="make character").click()
    expect(page.locator(".bd-group .bd-made .fchip").first).to_have_text("→ character Ember")
    characters = get_json(workbench.base, "/catalog.json")["characters"]
    ember = next(c for c in characters if c["name"] == "Ember")
    assert ember["description"] == "carries a lantern, shy" and len(ember["references"]) == 1

    _make(page, "palette for generate")
    expect(page.locator(".bd-group .bd-made .fchip").nth(1)).to_have_text("→ palette · tab 1")
    board = board_until(workbench.base, lambda b: len(b["items"][0].get("made", [])) == 2)
    assert [m["kind"] for m in board["items"][0]["made"]] == ["character", "palette"]

    page.locator(".bd-group .bd-made .fchip").first.click()
    expect(page.locator(".place-catalog")).to_have_attribute("aria-current", "page")

    # The character remembers the board it came from, and opens it on its group.
    row = page.locator(".cat-board")
    expect(row).to_contain_text("ideas")
    expect(row.locator(".cat-board-thing")).to_have_text(["Ember"])
    page.locator(".bd-group-title", has_text="Ember").wait_for(state="detached")
    row.get_by_role("button", name="open on the board →").click()
    expect(page.locator(".bd-group.on")).to_have_count(1)
    expect(page.locator(".bd-group.on")).to_contain_text("Ember")


def test_a_long_note_never_scrolls_and_says_how_much_more_it_holds(workbench, page):
    """Note scrollbar canvas 2026-11-05, D: a sticky is clipped, with the words left at its foot."""
    lines = " ".join(f"word{n}" for n in range(120))
    items = [
        {"id": "a", "kind": "note", "x": 0, "y": 0, "w": 220, "h": 140, "text": f"# Long\n\n{lines}"},
        {"id": "b", "kind": "note", "x": 260, "y": 0, "w": 220, "h": 140, "text": "# Short\n\nfits."},
    ]  # fmt: skip
    put_json(workbench.base, "/board/board.json", {"items": items})
    page.goto(workbench.base + "/#/board")
    long, short = page.locator(".bd-note").nth(0), page.locator(".bd-note").nth(1)
    expect(long.locator(".bd-note-more")).to_have_text(re.compile(r"^\d+ more words$"))
    expect(short.locator(".bd-note-more")).to_have_count(0)
    left = int(long.locator(".bd-note-more").inner_text().split()[0])
    assert 60 < left < 121
    read = long.locator(".bd-note-read")
    assert read.evaluate("el => getComputedStyle(el).overflowY") == "hidden"
    # The wheel over a note zooms the board; the note stays at its top, selected or not.
    zoom = page.get_by_role("group", name="zoom")
    before = zoom.locator(".mono").inner_text()
    long.click()
    long.hover()
    page.mouse.wheel(0, -240)
    expect(zoom.locator(".mono")).not_to_have_text(before)
    assert read.evaluate("el => el.scrollTop") == 0


# ---- several boards (multiple boards canvas 2026-10-26, A + D-F) -----------------------------


def _tab(page, name):
    return page.locator(
        ".bd-tabs .run-tab",
        has=page.locator(".rt-name", has_text=re.compile(f"^{re.escape(name)}$")),
    )


def _active(page):
    return page.locator(".bd-tabs .run-tab.on .rt-name")


def _new(page, label):
    page.locator(".bd-tabs .run-tab-new > button").click()
    page.get_by_role("menuitem", name=label, exact=isinstance(label, str)).click()


def test_boards_are_tabs_made_renamed_and_switched(workbench, page):
    put_json(
        workbench.base,
        "/board/board.json",
        {
            "items": [
                {"id": "n", "kind": "note", "x": 40, "y": 40, "w": 200, "h": 100, "text": "first"}
            ]
        },
    )
    page.goto(workbench.base + "/#/board")
    expect(_active(page)).to_have_text("ideas")
    expect(_tab(page, "ideas").locator(".rt-count")).to_have_text("1")
    _new(page, re.compile("^blank"))
    expect(_active(page)).to_have_text("board 2")
    expect(page.get_by_text("what is the game about?")).to_be_visible()

    _tab(page, "board 2").locator(".rt-open").dblclick()
    page.get_by_label("board name").fill("the world")
    page.get_by_role("button", name="rename", exact=True).click()
    expect(_active(page)).to_have_text("the world")
    page.locator(".bd-tabs .run-tab-new > button").click()
    _shot(page, "boards-menu")
    page.keyboard.press("Escape")

    # A tab's right-click renames a board that is not the one shown.
    _tab(page, "ideas").locator(".rt-open").click(button="right")
    page.get_by_role("menuitem", name="rename…").click()
    page.get_by_label("board name").fill("notes")
    page.get_by_role("button", name="rename", exact=True).click()
    expect(_active(page)).to_have_text("the world")

    _tab(page, "notes").locator(".rt-open").click()
    expect(_active(page)).to_have_text("notes")
    expect(page.locator(".bd-note")).to_contain_text("first")
    listed = get_json(workbench.base, "/board/boards")
    assert listed["active"] == "1" and [b["name"] for b in listed["boards"]] == [
        "notes",
        "the world",
    ]


def test_a_selection_is_moved_to_another_board_and_back(workbench, page):
    put_json(
        workbench.base,
        "/board/board.json",
        {
            "items": [
                {"id": "g", "kind": "group", "x": 20, "y": 20, "w": 320, "h": 200, "name": "Ember"},
                {
                    "id": "n",
                    "kind": "note",
                    "x": 40,
                    "y": 70,
                    "w": 200,
                    "h": 100,
                    "text": "shy fox",
                    "group": "g",
                },
                {"id": "k", "kind": "note", "x": 500, "y": 70, "w": 200, "h": 100, "text": "stays"},
            ],
            "edges": [{"id": "e1", "from": "n", "to": "k", "label": "knows"}],
        },
    )
    post_json(workbench.base, "/board/boards", {"name": "the world"})
    put_json(workbench.base, "/board/boards/active", {"id": "1"})
    page.goto(workbench.base + "/#/board")
    page.locator(".bd-group-title", has_text="Ember").click(button="right")
    page.get_by_role("menuitem", name="move to board…").click()
    dialog = page.locator(".dialog[aria-label='move 2 things to']")
    expect(dialog).to_be_visible()
    _shot(page, "move-dialog")
    dialog.get_by_role("button", name=re.compile("the world")).click()
    expect(page.locator(".toast", has_text="moved 2 things to the world")).to_be_visible()
    expect(page.locator(".bd-note")).to_have_count(1)
    there = get_json(workbench.base, "/board/boards/2.json")
    group = next(i for i in there["items"] if i["kind"] == "group")
    note = next(i for i in there["items"] if i["kind"] == "note")
    assert note["group"] == group["id"] and note["text"] == "shy fox" and there["edges"] == []
    board_until(
        workbench.base, lambda b: [i["id"] for i in b["items"]] == ["k"] and b["edges"] == []
    )

    page.locator(".toast").get_by_role("button", name="undo").click()
    expect(page.locator(".bd-note")).to_have_count(2)
    board = board_until(workbench.base, lambda b: len(b["items"]) == 3 and len(b["edges"]) == 1)
    assert board["edges"][0]["label"] == "knows"
    assert get_json(workbench.base, "/board/boards/2.json")["items"] == []


def test_a_board_is_removed_and_brought_back(workbench, page):
    post_json(workbench.base, "/board/boards", {"name": "pixel look"})
    put_json(
        workbench.base,
        "/board/board.json",
        {
            "items": [
                {"id": "n", "kind": "note", "x": 0, "y": 0, "w": 200, "h": 100, "text": "squares"}
            ]
        },
    )
    page.goto(workbench.base + "/#/board")
    _tab(page, "pixel look").get_by_role("button", name="remove pixel look").click()
    dialog = page.locator(".remove-dialog")
    expect(dialog).to_contain_text("It can be brought back from the + new board menu.")
    dialog.get_by_role("button", name="remove board").click()
    expect(_active(page)).to_have_text("ideas")
    expect(page.locator(".bd-tabs .run-tab")).to_have_count(1)
    # The last board has no ×.
    expect(page.locator(".bd-tabs .run-tab .close")).to_have_count(0)
    _new(page, re.compile("^bring back pixel look"))
    expect(_active(page)).to_have_text("pixel look")
    expect(page.locator(".bd-note")).to_contain_text("squares")


def _related(base):
    put_json(
        base,
        "/board/board.json",
        {
            "items": [
                {
                    "id": "fox",
                    "kind": "note",
                    "x": 40,
                    "y": 40,
                    "w": 200,
                    "h": 100,
                    "text": "# Fox Girl",
                },
                {
                    "id": "blade",
                    "kind": "note",
                    "x": 480,
                    "y": 40,
                    "w": 200,
                    "h": 100,
                    "text": "# Lantern blade",
                },
            ],
            "edges": [{"id": "e1", "from": "fox", "to": "blade", "label": "favourite weapon"}],
        },
    )


def test_a_relations_note_is_drawn_over_the_things_beside_it(workbench, page):
    _related(workbench.base)
    board = get_json(workbench.base, "/board/board.json")
    # A note in the way: right under the relation's chip, where its note is drawn.
    between = {"id": "mid", "kind": "note", "x": 260, "y": 110, "w": 200, "h": 160, "text": "# Mid"}
    board["edges"][0]["note"] = "she stole it"
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [*board["items"], between], "edges": board["edges"]},
    )
    page.goto(workbench.base + "/#/board")
    page.locator(".bd-edge-label").click()
    note = page.locator(".bd-edge-note")
    expect(note).to_be_visible()
    under = page.locator('.bd-note[data-id="mid"]').bounding_box()
    box = note.bounding_box()
    middle = {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] / 2}
    assert under["x"] < middle["x"] < under["x"] + under["width"]
    assert under["y"] < middle["y"] < under["y"] + under["height"]
    assert page.evaluate(
        "({x, y}) => !!document.elementFromPoint(x, y).closest('.bd-edge-note')", middle
    )


def test_a_relation_carries_a_markdown_note_written_under_its_name(workbench, page):
    _related(workbench.base)
    page.goto(workbench.base + "/#/board")
    chip = page.locator(".bd-edge-label")
    chip.click()
    page.locator(".bd-bar").get_by_role("button", name="note", exact=True).click()
    text = page.get_by_label("the relation's note, in markdown")
    expect(text).to_be_focused()
    text.fill("she **stole** it from the guard")
    page.keyboard.press("Escape")
    expect(page.locator(".bd-edge-note-read strong")).to_have_text("stole")
    board = board_until(
        workbench.base, lambda b: b["edges"][0].get("note") == "she **stole** it from the guard"
    )
    assert board["edges"][0]["label"] == "favourite weapon"

    # One undo takes the whole note away, and a redo brings it back.
    page.keyboard.press("Control+z")
    board_until(workbench.base, lambda b: "note" not in b["edges"][0])
    page.keyboard.press("Control+Shift+z")
    board_until(
        workbench.base, lambda b: b["edges"][0].get("note") == "she **stole** it from the guard"
    )

    # Once written, the chip says so, and the note is read again after a reload.
    page.reload()
    expect(page.locator(".bd-edge-label svg")).to_have_count(1)
    expect(page.locator(".bd-edge-note")).to_have_count(0)
    page.locator(".bd-edge-label").click()
    expect(page.locator(".bd-edge-note")).to_contain_text("she stole it from the guard")
    _shot(page, "relation-note")
    page.locator(".bd-edge-label").click(button="right")
    expect(page.get_by_role("menuitem", name=re.compile("^edit the note"))).to_be_visible()
    page.keyboard.press("Escape")


def _export(page, dialog, form, file):
    """Choose a format in the export dialog and export: the download, named `file`."""
    dialog.get_by_role("radio", name=re.compile(form)).click()
    expect(dialog.locator(".bd-export-file")).to_have_text(file)
    with page.expect_download() as got:
        dialog.get_by_role("button", name="export", exact=True).click()
    assert got.value.suggested_filename == file
    expect(dialog).to_have_count(0)
    return got.value


def test_a_board_is_exported_from_its_head_or_tab_and_a_board_file_brought_back(
    workbench, page, tmp_path
):
    _related(workbench.base)
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-note")).to_have_count(2)
    dialog = page.get_by_role("dialog", name="export the board")

    # The head's export…: the dialog says what leaves, and in which form, before it is written.
    page.locator(".page-head").get_by_role("button", name="export…").click()
    expect(dialog.locator(".bd-export-what")).to_have_text("ideas 2 things · 1 relation")
    expect(dialog.get_by_role("radio")).to_have_count(3)
    expect(dialog.get_by_role("radio", name=re.compile("^a board file"))).to_have_attribute(
        "aria-checked", "true"
    )
    expect(dialog.locator(".bd-export-file")).to_have_text("ideas.smidjaboard")
    _export(page, dialog, "^markdown", "ideas-markdown.zip")
    expect(page.locator(".toast").last).to_contain_text("exported ideas as ideas-markdown.zip")

    # Cancel writes nothing.
    page.locator(".page-head").get_by_role("button", name="export…").click()
    dialog.get_by_role("button", name="cancel").click()
    expect(dialog).to_have_count(0)

    # A tab's menu has one export row, opening the same dialog for that tab's board.
    _tab(page, "ideas").locator(".rt-open").click(button="right")
    expect(page.get_by_role("menuitem", name=re.compile("export"))).to_have_count(1)
    page.get_by_role("menuitem", name=re.compile("^export…")).click()
    _export(page, dialog, "^a board zip", "ideas.zip")

    _tab(page, "ideas").locator(".rt-open").click(button="right")
    page.get_by_role("menuitem", name=re.compile("^export…")).click()
    board_path = tmp_path / "ideas.smidjaboard"
    _export(page, dialog, "^a board file", "ideas.smidjaboard").save_as(board_path)

    page.locator(".bd-tabs .run-tab-new > button").click()
    with page.expect_file_chooser() as chooser:
        page.get_by_role("menuitem", name=re.compile("^from a board file")).click()
    chooser.value.set_files(str(board_path))
    expect(_active(page)).to_have_text("ideas 2")
    expect(page.locator(".bd-note")).to_have_count(2)
    expect(page.locator(".bd-edge-label")).to_have_text("favourite weapon")


def test_the_list_beside_the_board_holds_everything_on_it(workbench, page):
    # Board sidebar canvas 2026-11-01, A + E + F2 + G2: the shared layers strip at the board's
    # left, in reading order, groups folding; one selection with the board; find; drag into a
    # group; right-click is the thing's menu; F2 names; alt+1 folds it.
    fox = _picture(workbench.base)
    sword = _picture(workbench.base, (180, 190, 210))
    put_json(
        workbench.base,
        "/board/board.json",
        {
            "items": [
                {"id": "g", "kind": "group", "x": 20, "y": 20, "w": 520, "h": 300, "name": "hero"},
                {
                    "id": "fox",
                    "kind": "picture",
                    "x": 40,
                    "y": 60,
                    "w": 160,
                    "h": 120,
                    "source": fox["source"],
                    "name": "Fox Girl",
                    "group": "g",
                },
                {
                    "id": "who",
                    "kind": "note",
                    "x": 240,
                    "y": 60,
                    "w": 200,
                    "h": 100,
                    "text": "## who she is\nquick",
                    "group": "g",
                },
                {
                    "id": "sword",
                    "kind": "picture",
                    "x": 640,
                    "y": 60,
                    "w": 120,
                    "h": 90,
                    "source": sword["source"],
                    "name": "Lantern blade",
                },
                {
                    "id": "idea",
                    "kind": "note",
                    "x": 640,
                    "y": 260,
                    "w": 200,
                    "h": 100,
                    "text": "a rival who steals light",
                },
                {
                    "id": "sw",
                    "kind": "swatch",
                    "x": 40,
                    "y": 220,
                    "w": 120,
                    "h": 46,
                    "colours": ["#c84b2c", "#f0bb5a"],
                    "group": "g",
                },
            ],
            "edges": [{"id": "e1", "from": "fox", "to": "sword", "label": "favourite weapon"}],
        },
    )
    page.goto(workbench.base + "/#/board")
    strip = page.get_by_role("region", name="on the board")
    names = strip.locator(".layer-name")
    expect(names).to_have_text(
        ["hero", "Fox Girl", "who she is", "2 colours", "Lantern blade", "a rival who steals light"]
    )
    expect(strip.locator(".layer-row").nth(1)).to_contain_text("picture · 1 relation")
    expect(strip.locator(".layer-row").first).to_contain_text("group · 3 things")
    # The corner panel is the list's foot while the list is open.
    expect(page.locator(".bd-relations")).to_have_count(0)

    # A row selects its thing; shift adds; the pointer over a row rings it.
    strip.locator(".layer-pick", has_text="Fox Girl").click()
    expect(page.locator('[data-id="fox"]')).to_have_class(re.compile(r"\bon\b"))
    expect(strip.locator(".bd-relations.inline")).to_contain_text("favourite weapon")
    strip.locator(".layer-pick", has_text="Lantern blade").click(modifiers=["Shift"])
    expect(page.locator(".bd-bar")).to_contain_text("2 selected")
    strip.locator(".layer-pick", has_text="a rival").hover()
    expect(page.locator('[data-id="idea"]')).to_have_class(re.compile(r"\bhover\b"))
    _shot(page, "list")

    # Selected on the board, its row is lit; a group folds, unless it holds what is selected.
    page.keyboard.press("Escape")
    page.locator('[data-id="sword"]').click()
    expect(strip.locator(".layer-row.on")).to_have_text(re.compile("Lantern blade"))
    strip.get_by_role("button", name="fold hero").click()
    expect(names).to_have_count(3)
    strip.get_by_role("button", name="unfold hero").click()
    expect(names).to_have_count(6)

    # Find narrows the rows to what is called that, with its group.
    strip.get_by_label("find on the board").fill("quick")
    expect(names).to_have_text(["hero", "who she is"])
    strip.get_by_label("find on the board").fill("")

    # A double-click names a picture; F2 does too.
    strip.locator(".layer-pick", has_text="Lantern blade").dblclick()
    strip.get_by_label("layer name").fill("lantern sword")
    page.keyboard.press("Enter")
    board_until(workbench.base, lambda b: any(i.get("name") == "lantern sword" for i in b["items"]))

    page.locator('[data-id="fox"]').click()
    page.keyboard.press("F2")
    expect(strip.get_by_label("layer name")).to_have_value("Fox Girl")
    expect(strip.get_by_label("layer name")).to_be_focused()
    page.keyboard.press("Escape")
    expect(strip.get_by_label("layer name")).to_have_count(0)

    # Dragged onto the group, a thing goes into its frame; "take out of" puts it back out.
    strip.locator(".layer-row", has_text="a rival").drag_to(
        strip.locator(".layer-row", has_text="hero").first
    )
    board_until(
        workbench.base,
        lambda b: next(i for i in b["items"] if i["id"] == "idea").get("group") == "g",
    )
    expect(strip.locator(".layer-row.depth-1")).to_have_count(4)
    strip.locator(".layer-row", has_text="a rival").click(button="right")
    page.get_by_role("menuitem", name="take out of hero").click()
    board_until(
        workbench.base, lambda b: "group" not in next(i for i in b["items"] if i["id"] == "idea")
    )

    # alt+1 folds the list, and the relations go back to the board's corner.
    page.locator('[data-id="fox"]').click()
    page.keyboard.press("Alt+1")
    expect(strip).to_have_count(0)
    expect(page.locator(".bd-relations")).to_contain_text("favourite weapon")
    page.get_by_role("button", name="show the list of what is on the board").click()
    expect(page.get_by_role("region", name="on the board")).to_be_visible()


def test_a_long_line_in_the_list_is_cut_short_and_never_scrolls_sideways(workbench, page):
    # A swatch's colour names are its row's line: it ends in an ellipsis, as in Photoshop's layers
    # panel, and the full line is the row's tooltip; the list never scrolls sideways.
    names = ["burnt sienna orange", "lantern gold yellow", "midnight navy", "fog grey blue"]
    put_json(
        workbench.base,
        "/board/board.json",
        {
            "items": [
                {"id": "g", "kind": "group", "x": 20, "y": 20, "w": 520, "h": 300, "name": "hero"},
                {
                    "id": "sw",
                    "kind": "swatch",
                    "x": 40,
                    "y": 60,
                    "w": 120,
                    "h": 46,
                    "colours": ["#c84b2c", "#f0bb5a", "#223344", "#99aabb"],
                    "names": names,
                    "group": "g",
                },
            ],
            "edges": [],
        },
    )
    page.goto(workbench.base + "/#/board")
    rows = page.locator(".bd-list .layers-list")
    expect(rows.locator(".layer-row")).to_have_count(2)
    assert rows.evaluate("el => el.scrollWidth <= el.clientWidth")
    pick = rows.locator(".layer-row.depth-1 .layer-pick")
    expect(pick).to_have_attribute("title", re.compile("fog grey blue"))


def _list_edge(page):
    return page.get_by_role("separator", name="the list's width")


def test_the_list_follows_the_window_until_its_edge_is_dragged(workbench, page):
    # Board list width canvas, W3: 16% of the window, between 248 and 400px; folded, no edge.
    page.set_viewport_size({"width": 2000, "height": 860})
    page.goto(workbench.base + "/#/board")
    strip = page.get_by_role("region", name="on the board")
    expect(strip).to_have_css("width", "320px")
    edge = _list_edge(page)
    expect(edge).to_have_attribute("aria-valuenow", "320")
    expect(edge).to_have_attribute("aria-valuemin", "200")
    expect(edge).to_have_attribute("aria-valuemax", "480")
    expect(edge).to_have_attribute(
        "title", "drag to set the list's width · double-click: follow the screen again"
    )
    page.set_viewport_size({"width": 1200, "height": 860})
    expect(strip).to_have_css("width", "248px")
    page.set_viewport_size({"width": 3000, "height": 860})
    expect(strip).to_have_css("width", "400px")
    page.keyboard.press("Alt+1")
    expect(strip).to_have_count(0)
    expect(edge).to_have_count(0)


def test_the_lists_edge_dragged_sets_a_width_kept_until_a_double_click(workbench, page):
    page.set_viewport_size({"width": 1600, "height": 860})
    page.goto(workbench.base + "/#/board")
    strip = page.get_by_role("region", name="on the board")
    edge = _list_edge(page)
    expect(edge).to_have_attribute("aria-valuenow", "256")
    box = edge.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + 200
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y, steps=4)
    chip = page.locator(".panel-grip-chip")
    expect(chip).to_have_text("316px")
    page.mouse.move(x + 1000, y, steps=4)  # no wider than 480px
    expect(chip).to_have_text("480px")
    page.mouse.move(x + 100, y, steps=4)
    page.mouse.up()
    expect(chip).to_have_count(0)
    expect(strip).to_have_css("width", "356px")
    # Kept: after a reload, and whatever the window does.
    page.reload()
    expect(strip).to_have_css("width", "356px")
    page.set_viewport_size({"width": 2400, "height": 860})
    expect(strip).to_have_css("width", "356px")
    # A double-click lets it follow the screen again, after a reload too.
    edge.dblclick()
    expect(strip).to_have_css("width", "384px")
    page.reload()
    expect(strip).to_have_css("width", "384px")


def test_the_lists_edge_takes_the_arrow_keys(workbench, page):
    page.set_viewport_size({"width": 1600, "height": 860})
    page.goto(workbench.base + "/#/board")
    strip = page.get_by_role("region", name="on the board")
    edge = _list_edge(page)
    expect(edge).to_have_attribute("aria-valuenow", "256")
    edge.click()  # a click on the edge gives it the focus
    expect(edge).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(strip).to_have_css("width", "272px")
    expect(edge).to_have_attribute("aria-valuenow", "272")
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowLeft")
    expect(strip).to_have_css("width", "240px")
    for _ in range(5):
        page.keyboard.press("ArrowLeft")
    expect(strip).to_have_css("width", "200px")  # no narrower than 200px


@pytest.mark.allow_problems
def test_a_picture_whose_asset_was_removed_keeps_its_place_and_says_it_is_gone(workbench, page):
    a, b = (image["id"] for image in render(workbench, count=2)[:2])
    post_json(workbench.base, "/assets/state", {"ids": [a, b], "state": "kept"})
    items = []
    for at, library_id in enumerate((a, b)):
        _, made = post_json(workbench.base, "/board/picture", {"library_id": library_id})
        frame = {"x": 120 + 260 * at, "y": 120, "w": 200, "h": 200}
        items.append({"id": f"p{at}", "kind": "picture", **frame, "source": made["source"]})
    assert put_json(workbench.base, "/board/board.json", {"items": items, "edges": []})[0] == 200
    # Removed for good, and its library copy deleted: nothing answers for the first picture.
    entries = {e["id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    post_json(workbench.base, "/assets/remove", {"ids": [a]})
    Path(entries[a]["file"]).unlink(missing_ok=True)

    page.goto(workbench.base + "/#/board")
    pictures = page.locator(".bd-picture")
    expect(pictures).to_have_count(2)
    expect(pictures.nth(1).locator("img")).to_have_count(1)
    gone = pictures.nth(0).locator(".bd-picture-gone")
    expect(gone).to_have_text("its picture is gone")
    expect(pictures.nth(0).locator("img")).to_have_count(0)


def test_a_name_typed_is_one_step_to_undo(workbench, page):
    _hero(workbench.base)
    page.goto(workbench.base + "/#/board")
    title = page.locator(".bd-group-title")
    title.click()
    name = page.locator(".bd-bar").get_by_label("name")
    expect(name).to_have_value("Ember")
    name.fill("")
    name.press_sequentially("Vixen", delay=40)
    expect(title).to_contain_text("Vixen")
    name.blur()
    page.keyboard.press("Control+z")
    expect(title).to_contain_text("Ember")
    board_until(workbench.base, lambda b: any(i.get("name") == "Ember" for i in b["items"]))


def _described(text):
    return json.dumps({"raw": text, "items": [{"text": text}]})


# The second picture's describe is refused on purpose.
@pytest.mark.allow_problems
def test_what_was_described_lands_though_the_board_was_left_and_the_next_one_failed(
    workbench, page
):
    fox = _picture(workbench.base)
    sword = _picture(workbench.base, (180, 190, 210))
    pictures = [
        {"kind": "picture", "y": 40, "w": 160, "h": 120, **each}
        for each in (
            {"id": "fox", "x": 40, "source": fox["source"], "name": "fox"},
            {"id": "sword", "x": 400, "source": sword["source"], "name": "sword"},
        )
    ]
    put_json(workbench.base, "/board/board.json", {"items": pictures, "edges": []})
    post_json(workbench.base, "/board/boards", {"name": "the world"})
    put_json(workbench.base, "/board/boards/active", {"id": "1"})
    held = []
    page.route("**/prompts/describe", lambda route: held.append(route))
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-picture")).to_have_count(2)
    page.locator(".bd-handoff").click()
    page.get_by_role("menuitem", name=re.compile("^describe the pictures")).click()
    page_until(page, lambda: len(held) == 1)
    _tab(page, "the world").locator(".rt-open").click()
    expect(page.locator(".bd-picture")).to_have_count(0)
    held[0].fulfill(content_type="application/json", body=_described("a fox with a lantern"))
    page_until(page, lambda: len(held) == 2)
    held[1].fulfill(
        status=500,
        content_type="application/json",
        body=json.dumps({"code": "internal", "message": "the run failed", "params": {}}),
    )
    board = board_until(workbench.base, lambda b: len(b["items"]) == 3)
    notes = [item["text"] for item in board["items"] if item["kind"] == "note"]
    assert notes == ["a fox with a lantern"]
    expect(page.locator(".toast.error")).to_be_visible()
    # The board shown meanwhile got nothing.
    assert get_json(workbench.base, "/board/boards/2.json")["items"] == []
