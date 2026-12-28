"""The voices side of the sound place: a character cast from a description, its lines written,
directed, recorded and picked, and what a changed voice leaves behind. The voice server is a
stand-in."""

from __future__ import annotations

import re

import pytest
from conftest import features_on, get_json, make_character, post_json, until
from playwright.sync_api import expect
from stand_in_voice import StandInVoice, speaking

IN_TIME = 15000


@pytest.fixture
def voice(workbench, monkeypatch) -> StandInVoice:
    features_on(workbench.base, "voices")
    make_character(workbench.base, "Ember", role="player")
    return speaking(monkeypatch)


def _ok(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status == 200, answer
    return answer


def _place(wb) -> dict:
    return get_json(wb.base, "/voices.json")


def _ember(wb) -> str:
    return _place(wb)["cast"][0]["character_id"]


def _with_lines(wb, *lines: tuple[str, str]) -> list[str]:
    """Ember speaks as Ryan and has ``lines``."""
    ember = _ember(wb)
    _ok(wb, "/voices/choose", {"character_id": ember, "speaker": "ryan"})
    sent = [{"character_id": ember, "name": name, "words": words} for name, words in lines]
    return _ok(wb, "/voices/lines", {"lines": sent})["lines"]


def _open(page, wb, query: str = "") -> None:
    page.goto(f"{wb.base}/#/sound{query}")
    expect(page.locator(".place-sound")).to_have_attribute("aria-current", "page")


def _row(page, words: str):
    return page.locator(".line-table .dt-row").filter(has_text=words)


def test_a_character_is_cast_from_a_description(workbench, voice, page):
    _open(page, workbench)
    page.get_by_role("button", name="cast a character").click()
    page.get_by_role("menuitem", name="Ember").click()
    dialog = page.get_by_role("dialog", name="a voice for Ember")
    dialog.get_by_label("what the voice is like").fill("Female, around 25, a warm alto.")
    dialog.get_by_role("button", name="make 3 voices").click()
    expect(dialog.get_by_role("button", name="pick voice")).to_have_count(3, timeout=IN_TIME)
    dialog.get_by_role("button", name="pick voice 2").click()
    # Picked, it is still the button that has the focus.
    expect(dialog.get_by_role("button", name="pick voice 2")).to_be_focused()
    dialog.get_by_role("button", name="use voice 2").click()
    expect(dialog).to_have_count(0)
    expect(page.locator(".toast")).to_contain_text("Ember has a new voice.")
    expect(page.locator(".cast-head")).to_contain_text("Female, around 25, a warm alto.")
    assert voice.asked[0].count == 3


def test_a_line_is_written_directed_recorded_and_picked(workbench, voice, page):
    _with_lines(workbench)
    _open(page, workbench)
    page.locator(".cast-head").get_by_role("button", name="line", exact=True).click()
    typed = page.get_by_label("a new line")
    typed.fill("hurt (in pain): Not the ribs again.")
    typed.press("Enter")
    row = _row(page, "Not the ribs again.")
    expect(row).to_contain_text("to record")
    expect(typed).to_have_value("")
    typed.press("Escape")

    row.click()
    pane = page.locator(".line-pane")
    pane.get_by_label("intent").fill("wants it to stop")
    pane.get_by_label("words").click()
    until(lambda: _place(workbench)["lines"][0]["intent"] == "wants it to stop")
    pane.get_by_role("button", name="record", exact=True).click()
    expect(row).to_contain_text("to pick", timeout=IN_TIME)
    expect(pane.locator(".take-row")).to_have_count(2)
    pane.get_by_role("button", name="use this").first.click()
    expect(row).to_contain_text("ready")
    expect(pane.locator(".take-row .chip.ok")).to_have_text("in use")
    assert voice.asked[-1].lines[0].direction


def test_a_new_voice_says_what_goes_stale_and_can_be_taken_back(workbench, voice, page):
    (line,) = _with_lines(workbench, ("hurt", "Not the ribs again."))
    _ok(workbench, "/voices/record", {"lines": [line], "takes": 1})
    until(lambda: _place(workbench)["lines"][0]["takes"])
    take = _place(workbench)["lines"][0]["takes"][0]["id"]
    _ok(workbench, "/voices/mark", {"pick": [take]})

    _open(page, workbench, f"?voice={_ember(workbench)}")
    page.locator(".line-pane").get_by_role("button", name="change the voice…").click()
    dialog = page.get_by_role("dialog", name="a voice for Ember")
    dialog.get_by_role("button", name="pick serena").click()
    expect(dialog.locator(".dialog-outcome")).to_contain_text("1 recorded line goes stale")
    dialog.get_by_role("button", name="use serena").click()
    row = _row(page, "Not the ribs again.")
    expect(row).to_contain_text("stale")
    page.locator(".toast").get_by_role("button", name="take it back").click()
    expect(row).to_contain_text("ready")


def test_lines_ticked_are_recorded_and_the_named_ones_removed(workbench, voice, page):
    _with_lines(workbench, ("hurt", "Not the ribs again."), ("greet", "Hello there, stranger."))
    voice.holds_after = 1
    _open(page, workbench)
    for words in ("Not the ribs again.", "Hello there, stranger."):
        _row(page, words).get_by_role("checkbox").check()
    # One direction for both, from the pane.
    page.get_by_role("textbox", name="intent").fill("nobody is meant to hear")
    page.get_by_role("textbox", name="intent").blur()
    for words in ("Not the ribs again.", "Hello there, stranger."):
        expect(_row(page, words)).to_contain_text("nobody is meant to hear")
    bar = page.get_by_role("group", name="selected lines")
    bar.get_by_role("button", name="record", exact=True).click()
    expect(page.locator(".sound-job")).to_contain_text("Recording 2 lines, 2 takes each")
    expect(_row(page, "Hello there, stranger.")).to_contain_text("in line")
    voice.go_on.set()
    expect(page.locator(".sound-job")).to_have_count(0, timeout=IN_TIME)
    bar.get_by_role("button", name="remove 2…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove 2 lines").click()
    expect(page.locator(".line-table .dt-row")).to_have_count(0)
    assert _place(workbench)["lines"] == []


def test_pasted_lines_that_cannot_be_added_stay_written(workbench, voice, page):
    _with_lines(workbench, ("hurt", "Not the ribs again."))
    _open(page, workbench)
    page.locator(".cast-head").get_by_role("button", name="more for Ember").click()
    page.get_by_role("menuitem", name="many lines at once…").click()
    dialog = page.get_by_role("dialog", name="lines for Ember")
    dialog.get_by_role("textbox").fill(
        "greet (warm): Hello there.\nhurt: Ow!\nbye (dry, (almost) kind): Off you go."
    )
    expect(dialog.locator(".dt-row")).to_contain_text(
        ["new", "name is taken", "a bracket in the direction"]
    )
    dialog.get_by_role("button", name="add 1 line").click()
    expect(dialog.get_by_role("textbox")).to_have_value(
        "hurt: Ow!\nbye (dry, (almost) kind): Off you go."
    )
    assert [line["name"] for line in _place(workbench)["lines"]] == ["hurt", "greet"]


def test_a_recording_that_fails_says_why_until_it_is_dismissed(workbench, voice, page):
    _with_lines(workbench, ("hurt", "Not the ribs again."))
    voice.fails_after = 0
    _open(page, workbench)
    page.get_by_role("button", name=re.compile(r"^record 1 line")).click()
    notice = page.locator(".service-notice")
    expect(notice).to_contain_text("Recording failed:", timeout=IN_TIME)
    notice.get_by_role("button", name="dismiss").click()
    expect(notice).to_have_count(0)
    page.reload()
    expect(_row(page, "Not the ribs again.")).to_contain_text("to record")
    expect(notice).to_have_count(0)


def test_the_voice_server_missing_is_said_and_writing_goes_on(workbench, voice, page):
    _with_lines(workbench, ("hurt", "Not the ribs again."))
    voice.health = type(voice.health)("down", "nobody answers")
    post_json(workbench.base, "/checks/voice_server/run", {})
    _open(page, workbench)
    notice = page.locator(".service-notice")
    expect(notice).to_contain_text("The voice server is not reachable, so recording waits.")
    expect(notice.get_by_role("button", name="start it")).to_be_visible()
    expect(page.get_by_role("button", name=re.compile(r"^record 1 line"))).to_be_disabled()
    expect(_row(page, "Not the ribs again.")).to_be_visible()


def test_the_address_from_before_it_was_called_sound_still_opens_a_line(workbench, voice, page):
    [line] = _with_lines(workbench, ("hurt", "Not the ribs again."))
    page.goto(f"{workbench.base}/#/voices?line={line}")
    expect(page.locator(".place-sound")).to_have_attribute("aria-current", "page")
    expect(page.locator(".line-pane").get_by_label("words")).to_have_value("Not the ribs again.")
