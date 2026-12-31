"""The board's chat in the page (board chat canvas 2026-11-05, 1B + 4B; placement canvas
2026-11-07, A1 + B1; from the bottom canvas, C2 + D2): opened from the board's head (or alt+2),
it rises as a sheet at the canvas' foot, and its pin docks it as a band under the canvas,
remembered. A turn of a scripted model adds a note that lands
ringed with a row for its call; with ask first on, the note is a ghost until it is applied. An
empty board offers the chat as its filled button, while the chat is on. A turn's answer lands
though the chat was closed while it ran; opening the chat puts the focus in its line, pinning
keeps what was typed, and clear asks first."""

from __future__ import annotations

import base64
import json
import re
import threading

import pytest
from conftest import (
    ScriptedModel,
    get_json,
    make_character,
    note,
    post_json,
    put_json,
    write_track,
)
from playwright.sync_api import expect

from e2e.conftest import settle
from prompt_forge import Reply, ToolCall
from workbench_llm import ModelInfo


def _moths_turn(workbench):
    model = ScriptedModel(
        Reply("", [ToolCall("c1", "add_note", {"text": "# Moths", "near": "a"}, raw="{}")]),
        Reply("I added a note about the **moths**."),
    )
    workbench.fakes.chat = lambda: model


def _open_chat(page, base):
    put_json(base, "/board/board.json", {"items": [note("a", "# Fox Girl")]})
    page.goto(base + "/#/board")
    expect(page.locator(".bd-note").first).to_be_visible()
    _head_button(page).click()
    drawer = page.get_by_role("dialog", name="talk to the board")
    expect(drawer).to_be_visible()
    settle(page)
    return drawer


def _head_button(page):
    return page.locator(".bd-dock").get_by_role("button", name=re.compile("talk to the board"))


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
    expect(drawer.locator(".agent-call.done")).to_have_text(re.compile("add note “Moths”"))
    # The model's words are markdown, drawn and not shown as typed.
    expect(drawer.locator(".agent-msg").last).to_have_text("I added a note about the moths.")
    expect(drawer.locator(".agent-msg strong")).to_have_text("moths")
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
    row = drawer.locator(".agent-call", has_text="add note “Moths”")
    expect(row.get_by_role("checkbox")).to_be_checked()
    drawer.get_by_role("button", name="apply 1 change").click()
    expect(drawer.get_by_text("applied 1 of 1 changes")).to_be_visible()
    expect(_moths(page)).not_to_have_class(re.compile(r"\bproposed\b"))
    assert len(get_json(workbench.base, "/board/board.json")["items"]) == 2


def test_the_chat_is_toggled_from_the_dock_or_alt_2_and_not_from_the_head(workbench, page):
    put_json(workbench.base, "/board/board.json", {"items": [note("a", "# Fox Girl")]})
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-note").first).to_be_visible()
    expect(
        page.locator(".page-head").get_by_role("button", name=re.compile("talk to the board"))
    ).to_have_count(0)
    expect(_head_button(page)).to_have_attribute("aria-pressed", "false")
    page.keyboard.press("Alt+2")
    drawer = page.get_by_role("dialog", name="talk to the board")
    expect(drawer).to_be_visible()
    expect(_head_button(page)).to_have_attribute("aria-pressed", "true")
    # Heard from inside its box too, so the key closes what it opened; the drawer slides away.
    drawer.get_by_role("textbox", name="ask the board").press("Alt+2")
    expect(drawer).to_have_count(0)
    expect(_head_button(page)).to_have_attribute("aria-pressed", "false")


def test_the_chat_is_a_sheet_above_the_dock_and_a_press_on_the_canvas_keeps(workbench, page):
    drawer = _open_chat(page, workbench.base)
    expect(drawer).to_have_class(re.compile(r"\bbottom\b"))
    dock = page.locator(".bd-dock").bounding_box()
    sheet = drawer.bounding_box()
    # The dock stays at the canvas' foot; the sheet stands above it, up to the canvas' head.
    assert sheet["y"] + sheet["height"] <= dock["y"], (dock, sheet)
    holder = page.locator(".bd-holder").bounding_box()
    assert sheet["y"] - holder["y"] < 20, (sheet, holder)
    assert holder["y"] + holder["height"] - (dock["y"] + dock["height"]) < 24, (dock, holder)
    # Centred (not at the canvas' left), as wide as 720 allows.
    middle = holder["x"] + holder["width"] / 2
    assert abs(sheet["x"] + sheet["width"] / 2 - middle) < 2, (sheet, holder)
    assert page.locator(".bd-holder").get_attribute("class") == "bd-holder bd-chat-up"
    # Selecting a thing on the canvas is how the model is pointed at it: the sheet stays.
    page.locator(".bd-note").first.click()
    expect(drawer).to_be_visible()
    expect(drawer.get_by_text("the model also reads")).to_be_visible()


def test_the_chats_top_edge_is_dragged_to_make_it_shorter_and_a_double_click_gives_the_height_back(
    workbench, page
):
    drawer = _open_chat(page, workbench.base)
    full = drawer.bounding_box()
    grip = drawer.get_by_role("separator", name="resize the chat")
    box = grip.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 3)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 83, steps=4)
    page.mouse.up()
    shorter = drawer.bounding_box()
    assert abs(full["height"] - shorter["height"] - 80) < 6, (full, shorter)
    # Its foot stays on the dock: only the top edge moved.
    assert abs(full["y"] + full["height"] - shorter["y"] - shorter["height"]) < 2, (full, shorter)
    grip.dblclick()
    page.wait_for_timeout(200)
    assert abs(drawer.bounding_box()["height"] - full["height"]) < 2, (full, drawer.bounding_box())


def test_pinned_the_chat_is_a_band_under_the_canvas_that_stays_after_a_reload(workbench, page):
    drawer = _open_chat(page, workbench.base)
    drawer.get_by_role("button", name="pin the chat").click()
    band = page.locator(".bd-main > .bd-chat-drawer.docked")
    expect(band).to_be_visible()
    expect(band).to_have_css("height", "260px")  # grown in: measured once it stands still
    expect(page.get_by_role("dialog", name="talk to the board")).to_have_count(0)
    # A band as wide as the canvas, right under it, not the sheet's 720 × 420 box.
    holder = page.locator(".bd-holder").bounding_box()
    box = band.bounding_box()
    assert abs(box["x"] - holder["x"]) <= 1 and abs(box["width"] - holder["width"]) <= 1, (
        box,
        holder,
    )
    assert abs(box["y"] - (holder["y"] + holder["height"])) <= 1 and box["height"] <= 270, (
        box,
        holder,
    )
    page.reload()
    expect(page.locator(".bd-main > .bd-chat-drawer.docked")).to_be_visible()
    expect(_head_button(page)).to_have_attribute("aria-pressed", "true")
    page.locator(".bd-chat-drawer").get_by_role("button", name="unpin the chat").click()
    expect(page.locator(".bd-chat-drawer")).to_have_count(0)


def test_the_model_chip_offers_only_the_providers_set_up_and_tested(workbench, page):
    # The settings' provider (local, tested by the fixture) and the one with a stored key that
    # was tested (OpenAI); DeepSeek has a key but was never tested; the rest have no key.
    workbench.key_store.set("llm:openai", "sk-1")
    workbench.key_store.set("llm:deepseek", "sk-2")
    status, result = post_json(
        workbench.base,
        "/settings/test",
        {
            "llm_provider": "openai",
            "llm_base_url": "https://api.openai.com/v1",
            "llm_model": "gpt-4o-mini",
        },
    )
    assert status == 200 and result["ok"], result
    workbench.listing.listed[:] = [ModelInfo("llama3.1:8b")]
    drawer = _open_chat(page, workbench.base)
    drawer.get_by_role("combobox", name="the model this chat asks").click()
    groups = page.locator(".dd-group")
    expect(groups).to_have_text(["Local (Ollama / LM Studio / vLLM)", "OpenAI"])
    expect(page.get_by_text("needs an API key")).to_have_count(0)


def test_the_web_chip_searches_and_lists_the_pages_found(workbench, page, monkeypatch):
    from workbench_websearch import tavily

    answer = {
        "results": [{"title": "Luna moth", "url": "https://example.org/luna", "content": "A moth."}]
    }
    monkeypatch.setattr(
        tavily, "post_request", lambda url, body, headers, timeout: json.dumps(answer).encode()
    )
    post_json(workbench.base, "/features", {"changes": {"web-search": True}})
    post_json(workbench.base, "/settings", {"search_api_key": "tvly-secret"})
    workbench.fakes.chat = lambda: ScriptedModel(
        Reply("", [ToolCall("c1", "web_search", {"query": "luna moth"}, raw="{}")]),
        Reply("", [ToolCall("c2", "add_note", {"text": "# Luna", "near": "a"}, raw="{}")]),
        Reply("I propose a note on the luna moth."),
    )
    drawer = _open_chat(page, workbench.base)
    chip = drawer.get_by_role("button", name="web")
    chip.click()
    expect(chip).to_have_attribute("aria-pressed", "true")
    _say(drawer, "a note on the luna moth")
    # The turn is proposed, though ask first is off; the page it read is a link under it.
    expect(drawer.get_by_role("button", name=re.compile("apply 1 change"))).to_be_visible()
    source = drawer.locator(".bd-chat-sources a")
    expect(source).to_have_attribute("href", "https://example.org/luna")
    expect(source).to_contain_text("Luna moth")
    # The chip stays on for the lines after, until it is turned off.
    expect(chip).to_have_attribute("aria-pressed", "true")
    drawer.get_by_role("button", name=re.compile("apply 1 change")).click()
    expect(drawer.locator(".agent-call.done").first).to_have_text(
        re.compile("search the web for “luna moth”")
    )
    expect(drawer.locator(".bd-chat-turn-foot", has_text="searched the web")).to_be_visible()


def test_the_web_chip_carries_the_experimental_mark(workbench, page):
    post_json(workbench.base, "/features", {"changes": {"web-search": True}})
    drawer = _open_chat(page, workbench.base)
    chip = drawer.get_by_role("button", name="web")
    expect(chip.locator(".place-mark")).to_have_count(1)
    expect(chip).to_have_attribute("title", re.compile(r" · experimental$"))
    # The dock's chat button carries the same mark.
    expect(page.locator(".bd-chat-btn .place-mark")).to_have_count(1)


def test_a_reply_shows_after_the_chat_was_closed_mid_turn_and_opened_again(workbench, page):
    # Code review 2026-11-10, FE-D1: closing the sheet while the model worked dropped its answer.
    asked = threading.Event()
    answer = threading.Event()

    def hold(count):
        if count == 1:
            asked.set()
            answer.wait(15)

    model = ScriptedModel(
        Reply("", [ToolCall("c1", "add_note", {"text": "# Moths", "near": "a"}, raw="{}")]),
        Reply("I added a note about the moths."),
        on_ask=hold,
    )
    workbench.fakes.chat = lambda: model
    drawer = _open_chat(page, workbench.base)
    _say(drawer, "add a note about her moths")
    assert asked.wait(15)
    _head_button(page).click()
    expect(drawer).to_have_count(0)
    answer.set()
    expect(_moths(page)).to_be_visible()
    _head_button(page).click()
    drawer = page.get_by_role("dialog", name="talk to the board")
    expect(drawer.locator(".agent-msg").last).to_have_text("I added a note about the moths.")


def test_opening_the_chat_focuses_its_line_and_pinning_keeps_what_was_typed(workbench, page):
    drawer = _open_chat(page, workbench.base)
    box = drawer.get_by_role("textbox", name="ask the board")
    expect(box).to_be_focused()
    box.fill("half a thought")
    drawer.get_by_role("button", name="pin the chat").click()
    band = page.locator(".bd-main > .bd-chat-drawer.docked")
    expect(band.get_by_role("textbox", name="ask the board")).to_have_value("half a thought")


def test_clear_asks_first_and_keeps_the_chat_when_declined(workbench, page):
    _moths_turn(workbench)
    drawer = _open_chat(page, workbench.base)
    _say(drawer, "add a note about her moths")
    expect(drawer.locator(".agent-msg").last).to_have_text("I added a note about the moths.")
    drawer.get_by_role("button", name="clear…").click()
    ask = page.get_by_role("alertdialog", name="clear the chat?")
    expect(ask).to_contain_text("messages")
    ask.get_by_role("button", name="cancel").click()
    expect(ask).to_have_count(0)
    assert len(get_json(workbench.base, "/board/boards/1/chat")["messages"]) == 2
    drawer.get_by_role("button", name="clear…").click()
    ask.get_by_role("button", name="clear the chat").click()
    expect(drawer.locator(".agent-msg")).to_have_count(0)
    assert get_json(workbench.base, "/board/boards/1/chat")["messages"] == []


def test_a_turn_is_taken_up_again_after_another_board_was_shown(workbench, page):
    asked = threading.Event()
    answer = threading.Event()

    def hold(count):
        if count == 1:
            asked.set()
            answer.wait(20)

    workbench.fakes.chat = lambda: ScriptedModel(Reply("She likes moths."), on_ask=hold)
    post_json(workbench.base, "/board/boards", {"name": "the world"})
    put_json(workbench.base, "/board/boards/active", {"id": "1"})
    try:
        drawer = _open_chat(page, workbench.base)
        _say(drawer, "what does she like?")
        assert asked.wait(15)
        page.locator(".rt-open", has_text="the world").click()
        expect(page.locator(".bd-note")).to_have_count(0)
        # The other board's chat has no turn of its own.
        _head_button(page).click()
        drawer = page.get_by_role("dialog", name="talk to the board")
        expect(drawer.get_by_role("textbox", name="ask the board")).to_be_enabled()
        expect(drawer.get_by_text("working…")).to_have_count(0)

        page.locator(".rt-open", has_text="ideas").click()
        expect(page.locator(".bd-note")).to_have_count(1)
        _head_button(page).click()
        drawer = page.get_by_role("dialog", name="talk to the board")
        expect(drawer.get_by_text("working…")).to_be_visible()
        expect(drawer.get_by_text("what does she like?")).to_have_count(1)
        expect(drawer.get_by_role("button", name="stop after this change")).to_be_visible()
    finally:
        answer.set()
    expect(drawer.locator(".agent-msg").last).to_have_text("She likes moths.")
    expect(drawer.get_by_text("what does she like?")).to_have_count(1)


# The refusal is provoked on purpose: the web asked for with no search key.
@pytest.mark.allow_problems
def test_a_line_refused_before_its_turn_goes_back_into_the_field(workbench, page):
    post_json(workbench.base, "/features", {"changes": {"web-search": True}})
    drawer = _open_chat(page, workbench.base)
    drawer.get_by_role("button", name="web").click()
    with page.expect_response(
        lambda r: r.request.method == "POST" and "/board/boards/1/chat" in r.url
    ) as answered:
        _say(drawer, "a note on the luna moth")
    assert answered.value.status == 400
    expect(drawer.get_by_role("textbox", name="ask the board")).to_have_value(
        "a note on the luna moth"
    )


def test_a_change_unticked_stays_so_when_ask_first_is_flipped(workbench, page):
    _moths_turn(workbench)
    drawer = _open_chat(page, workbench.base)
    ask_first = drawer.get_by_role("checkbox", name="ask first")
    drawer.get_by_text("ask first", exact=True).click()
    expect(ask_first).to_be_checked()
    _say(drawer, "add a note about her moths")
    tick = drawer.locator(".agent-call", has_text="add note “Moths”").get_by_role("checkbox")
    expect(tick).to_be_checked()
    tick.click()
    expect(tick).not_to_be_checked()
    drawer.get_by_text("ask first", exact=True).click()
    expect(ask_first).not_to_be_checked()
    expect(tick).not_to_be_checked()


def test_a_chip_carries_the_icon_of_its_kind(workbench, page, tmp_path):
    data = base64.b64encode(write_track(tmp_path / "growl.wav", seconds=0.5).read_bytes()).decode()
    _, kept = post_json(
        workbench.base, "/library/sounds", {"files": [{"name": "growl.wav", "data": data}]}
    )
    make_character(workbench.base, "Fox Girl")
    fox = get_json(workbench.base, "/catalog.json")["characters"][0]["id"]
    sound = {"kind": "library", "ref": kept["ids"][0]}
    things = [
        note("a", "# Lantern"),
        note("s", x=300, kind="sound", source=sound, name="growl"),
        note("c", x=600, kind="character", ref=fox, name="Fox Girl"),
    ]
    put_json(workbench.base, "/board/board.json", {"items": things})
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".bd-item.bd-sound")).to_be_visible()
    page.locator(".bd-stage").click(position={"x": 5, "y": 5})
    page.keyboard.press("Control+a")
    _head_button(page).click()
    chips = page.get_by_role("list", name="what the model reads")
    expect(chips.locator(".bd-reads-name")).to_have_count(3)
    icons = chips.locator(".bd-reads-name").evaluate_all(
        "(names) => names.map((name) => name.previousElementSibling.innerHTML)"
    )
    assert all(icons) and len(set(icons)) == 3, icons
