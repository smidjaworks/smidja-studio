"""The board's chat in the page (board chat canvas 2026-11-05, 1B + 4B): a turn of a scripted model
adds a note that lands ringed with a row for its call; with ask first on, the note is a ghost until
it is applied. An empty board offers the chat as its filled button, while the chat is on."""

from __future__ import annotations

import re

from conftest import get_json, post_json, put_json
from playwright.sync_api import expect

from prompt_forge import Reply, ToolCall


def _note(item_id, text, x=0, y=0):
    return {"id": item_id, "kind": "note", "x": x, "y": y, "w": 220, "h": 120, "text": text}


class Model:
    """Answers each request with the next scripted reply, then says it is done."""

    usage = None

    def __init__(self, *replies):
        self.replies = list(replies)

    def complete_tools(self, messages, tools):
        return self.replies.pop(0) if self.replies else Reply("I added a note about the moths.")


def _moths_turn(workbench):
    model = Model(
        Reply("", [ToolCall("c1", "add_note", {"text": "# Moths", "near": "a"}, raw="{}")])
    )
    workbench.fakes.llm = lambda: model


def _open_chat(page, base):
    put_json(base, "/board/board.json", {"items": [_note("a", "# Fox Girl")]})
    page.goto(base + "/#/board")
    expect(page.locator(".bd-note").first).to_be_visible()
    page.locator(".bd-dock").get_by_role("button", name=re.compile("talk to the board")).click()
    drawer = page.get_by_role("dialog", name="talk to the board")
    expect(drawer).to_be_visible()
    return drawer


def _say(drawer, line):
    box = drawer.get_by_role("textbox", name="ask the board")
    box.fill(line)
    box.press("Enter")


def _moths(page):
    return page.locator(".bd-note", has=page.locator("h3", has_text="Moths"))


def test_a_turn_adds_a_note_ringed_with_its_call_as_a_row(workbench, page):
    _moths_turn(workbench)
    drawer = _open_chat(page, workbench.base)
    _say(drawer, "add a note about her moths")
    expect(drawer.locator(".bd-chat-call.done")).to_have_text(re.compile("add note “Moths”"))
    expect(drawer.locator(".bd-chat-msg").last).to_have_text("I added a note about the moths.")
    expect(_moths(page)).to_be_visible()
    expect(_moths(page)).to_have_class(re.compile(r"\bchanged\b"))
    kept = get_json(workbench.base, "/board/boards/1/chat")
    assert [m["role"] for m in kept["messages"]] == ["you", "model"]


def test_an_empty_board_offers_the_chat_and_a_start_to_finish(workbench, page):
    page.goto(workbench.base + "/#/board")
    page.locator(".bd-empty").get_by_role("button", name=re.compile("talk to the board")).click()
    drawer = page.get_by_role("dialog", name="talk to the board")
    expect(drawer).to_be_visible()
    # A start that ends in … fills the line for the person to finish.
    drawer.get_by_text("a few notes and a palette for a game about …").click()
    line = drawer.get_by_role("textbox", name="ask the board")
    expect(line).to_have_value("a few notes and a palette for a game about ")


def test_an_empty_board_has_only_its_adds_while_the_chat_is_off(workbench, page):
    post_json(workbench.base, "/features", {"changes": {"board-chat": False}})
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-empty .btn.tonal").first).to_be_visible()
    expect(page.locator(".bd-empty .btn.filled")).to_have_count(0)
    expect(page.get_by_role("button", name=re.compile("talk to the board"))).to_have_count(0)


def test_ask_first_draws_a_ghost_until_it_is_applied(workbench, page):
    _moths_turn(workbench)
    drawer = _open_chat(page, workbench.base)
    drawer.get_by_text("ask first", exact=True).click()
    expect(drawer.get_by_role("checkbox", name="ask first")).to_be_checked()
    _say(drawer, "add a note about her moths")
    expect(_moths(page)).to_have_class(re.compile(r"\bproposed\b"))
    assert len(get_json(workbench.base, "/board/board.json")["items"]) == 1
    row = drawer.locator(".bd-chat-call", has_text="add note “Moths”")
    expect(row.get_by_role("checkbox")).to_be_checked()
    drawer.get_by_role("button", name="apply 1 change").click()
    expect(drawer.get_by_text("applied 1 of 1 changes")).to_be_visible()
    expect(_moths(page)).not_to_have_class(re.compile(r"\bproposed\b"))
    assert len(get_json(workbench.base, "/board/board.json")["items"]) == 2
