"""The board place (idea board canvas 2026-10-25): first on the rail, notes written in markdown,
pictures, groups and relations between things, kept as the board changes."""

from __future__ import annotations

import base64
import io
import os
import re
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect

from conftest import get_json, post_json, put_json

SHOTS = os.environ.get("BOARD_SHOTS")


def _shot(page, name):
    if SHOTS:
        page.screenshot(path=str(Path(SHOTS) / f"{name}.png"))


def _picture(base, colour=(200, 80, 40)):
    out = io.BytesIO()
    Image.new("RGB", (120, 90), colour).save(out, "PNG")
    _, made = post_json(base, "/board/picture", {"upload": {"name": "fox.png", "data": base64.b64encode(out.getvalue()).decode()}})
    return made


def _saved(base, check, tries=40):
    """Wait for the board on the server to pass `check`; the page keeps it a moment after a change."""
    import time

    for _ in range(tries):
        board = get_json(base, "/board/board.json")
        if check(board):
            return board
        time.sleep(0.15)
    raise AssertionError(get_json(base, "/board/board.json"))


def test_the_board_is_first_on_the_rail_and_starts_empty(workbench, page):
    page.goto(workbench.base + "/#/board")
    places = page.locator(".places .place")
    expect(places.first).to_have_class(re.compile(r"\bplace-board\b"))
    expect(places.first).to_have_attribute("aria-current", "page")
    expect(page.locator(".place-compose")).to_have_class(re.compile(r"\bflow-last\b"))
    expect(page.get_by_text("What is the game about?")).to_be_visible()
    _shot(page, "empty")


def test_a_note_is_written_in_markdown_and_kept(workbench, page):
    page.goto(workbench.base + "/#/board")
    stage = page.locator(".bd-stage")
    expect(page.get_by_text("What is the game about?")).to_be_visible()
    stage.dblclick(position={"x": 200, "y": 160})
    text = page.get_by_label("the note, in markdown")
    expect(text).to_be_focused()
    text.fill("# Fox Girl\nA **shy** fox.\n- [ ] jump\n- [x] walk\ncolour `#c84b2c`")
    text.press("Escape")
    note = page.locator(".bd-note").first
    expect(note.locator("h3")).to_have_text("Fox Girl")
    expect(note.locator("strong")).to_have_text("shy")
    expect(note.locator(".md-hex")).to_contain_text("#c84b2c")
    board = _saved(workbench.base, lambda b: b["items"] and b["items"][0].get("text", "").startswith("# Fox Girl"))
    assert board["items"][0]["kind"] == "note"
    note.get_by_role("checkbox", name="jump").click()
    _saved(workbench.base, lambda b: "- [x] jump" in b["items"][0]["text"])
    page.keyboard.press("Control+z")
    _saved(workbench.base, lambda b: "- [ ] jump" in b["items"][0]["text"])


def test_things_are_grouped_related_and_named(workbench, page):
    fox = _picture(workbench.base)
    sword = _picture(workbench.base, (180, 190, 210))
    put_json(workbench.base, "/board/board.json", {"items": [
        {"id": "fox", "kind": "picture", "x": 40, "y": 40, "w": 160, "h": 120, "source": fox["source"], "name": "Fox Girl"},
        {"id": "note", "kind": "note", "x": 40, "y": 200, "w": 200, "h": 100, "text": "carries a lantern; see [[Lantern blade]]"},
        {"id": "sword", "kind": "picture", "x": 480, "y": 60, "w": 120, "h": 90, "source": sword["source"], "name": "Lantern blade"},
        {"id": "sw", "kind": "swatch", "x": 480, "y": 220, "w": 120, "h": 46, "colours": ["#c84b2c", "#f0bb5a"]},
    ], "edges": []})
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-picture")).to_have_count(2)
    expect(page.locator(".md-link")).to_have_text("Lantern blade")

    # A box drawn round the fox and its note selects both; ctrl+G groups them and asks for a name.
    fox_box = page.locator('[data-id="fox"]').bounding_box()
    note_box = page.locator('[data-id="note"]').bounding_box()
    page.mouse.move(fox_box["x"] - 15, fox_box["y"] - 15)
    page.mouse.down()
    page.mouse.move(note_box["x"] + note_box["width"] + 10, note_box["y"] + note_box["height"] + 10, steps=6)
    page.mouse.up()
    expect(page.locator(".bd-bar")).to_contain_text("2 selected")
    page.keyboard.press("Control+g")
    name = page.get_by_label("name")
    expect(name).to_be_focused()
    name.fill("Fox Girl · the hero")
    board = _saved(workbench.base, lambda b: any(i["kind"] == "group" and i["name"] == "Fox Girl · the hero" for i in b["items"]))
    group = next(i for i in board["items"] if i["kind"] == "group")
    assert {i["id"] for i in board["items"] if i.get("group") == group["id"]} == {"fox", "note"}

    # The fox to the sword: picked both, L relates them, and the line is named.
    page.locator('[data-id="fox"]').click()
    page.locator('[data-id="sword"]').click(modifiers=["Shift"])
    page.keyboard.press("l")
    label = page.locator(".bd-bar input").first
    label.fill("favourite weapon")
    expect(page.locator(".bd-edge-label")).to_have_text("favourite weapon")
    board = _saved(workbench.base, lambda b: b["edges"] and b["edges"][0]["label"] == "favourite weapon")
    assert (board["edges"][0]["from"], board["edges"][0]["to"]) == ("fox", "sword")

    page.locator('[data-id="fox"]').click()
    expect(page.locator(".bd-relations")).to_contain_text("favourite weapon")
    expect(page.locator(".bd-relations")).to_contain_text("Lantern blade")
    _shot(page, "related")

    # A link in a note shows what it names.
    page.locator(".md-link").click()
    expect(page.locator('[data-id="sword"]')).to_have_class(re.compile(r"\bon\b"))
    page.keyboard.press("Delete")
    board = _saved(workbench.base, lambda b: not any(i["id"] == "sword" for i in b["items"]))
    assert board["edges"] == []


def test_the_board_hands_off_to_generate(workbench, page):
    page.goto(workbench.base + "/#/board")
    page.get_by_role("button", name=re.compile("on to generate")).click()
    expect(page.locator(".place-generate")).to_have_attribute("aria-current", "page")
