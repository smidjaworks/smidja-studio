"""The effects side of the sound place: a sound written in place, made and picked, an action made from
the words it starts with, several at once, what stands in the way of making one, and the ways there
from the catalog and back. The voice server is a stand-in."""

from __future__ import annotations

import re

import pytest
from conftest import choose, features_on, get_json, make_character, post_json, until, wav_bytes
from playwright.sync_api import expect
from stand_in_voice import StandInVoice, speaking
from workbench_voice import EffectsHealth, Health, VoiceFailed

IN_TIME = 15000


@pytest.fixture
def voice(workbench, monkeypatch) -> StandInVoice:
    features_on(workbench.base, "voices", "sound-effects")
    return speaking(monkeypatch)


def _ok(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status == 200, answer
    return answer


def _place(wb) -> dict:
    return get_json(wb.base, "/sound-effects.json")


def _write(wb, *sounds: dict) -> list[str]:
    return _ok(wb, "/sound-effects/write", {"sounds": list(sounds)})["sounds"]


def _door(wb, takes: int = 0) -> str:
    (door,) = _write(wb, {"name": "door", "description": "An oak door creaks."})
    if takes:
        _ok(wb, "/sound-effects/make", {"sounds": [door], "takes": takes})
        until(lambda: len(_place(wb)["sounds"][0]["takes"]) == takes)
    return door


def _imp(wb, *does: str) -> str:
    """The Moss Imp, who has to ``does``."""
    imp = make_character(wb.base, "Moss Imp", role="enemy")["id"]
    types = {each["name"]: each["id"] for each in get_json(wb.base, "/catalog.json")["anim_types"]}
    for action in does:
        body = {"character_id": imp, "anim_type_id": types[action], "mode": "add"}
        _ok(wb, "/catalog/requirements/set", body)
    return imp


def _open(page, wb, query: str = "?side=effects") -> None:
    page.goto(f"{wb.base}/#/sound{query}")
    expect(page.locator(".place-sound")).to_have_attribute("aria-current", "page")


def _row(page, name: str):
    return page.locator(".line-table .dt-row").filter(has_text=name)


def test_the_switch_is_there_only_with_both_sides(workbench, page, monkeypatch):
    speaking(monkeypatch)
    features_on(workbench.base, "voices")
    _open(page, workbench)
    expect(page.get_by_role("button", name="cast a character")).to_have_count(0)
    expect(page.locator(".stage")).to_contain_text("nobody speaks yet")
    expect(page.get_by_role("group", name="voices or effects")).to_have_count(0)

    features_on(workbench.base, "voices", "sound-effects")
    page.reload()
    page.get_by_role("group", name="voices or effects").get_by_role("button", name="voices").click()
    expect(page.locator(".stage")).to_contain_text("nobody speaks yet")
    # It opens on the side it was left on.
    page.get_by_role("group", name="voices or effects").get_by_role(
        "button", name="effects"
    ).click()
    expect(page.locator(".stage")).to_contain_text("no sound effects yet")
    page.goto(f"{workbench.base}/#/jobs")
    _open(page, workbench, "")
    expect(page.locator(".stage")).to_contain_text("no sound effects yet")


def test_a_sound_outside_a_character_is_written_made_and_picked(workbench, voice, page):
    _open(page, workbench)
    page.get_by_role("button", name="add a sound").click()
    typed = page.get_by_label("a new sound")
    typed.fill("cart_wheel (2 s): A wooden cart wheel rolls over wet cobbles.")
    typed.press("Enter")
    row = _row(page, "cart_wheel")
    expect(row).to_contain_text("to make")
    expect(typed).to_have_value("")
    typed.press("Escape")
    (sound,) = _place(workbench)["sounds"]
    assert (sound["character_id"], sound["seconds"]) == (None, 2)

    row.click()
    pane = page.locator(".line-pane")
    pane.get_by_label("what is heard").fill("A cart wheel creaks once.")
    pane.get_by_role("button", name="make", exact=True).click()
    expect(row).to_contain_text("to pick", timeout=IN_TIME)
    expect(pane.locator(".take-row")).to_have_count(3)
    # What was typed is written before it is made.
    assert voice.asked[-1].sounds[0].description == "A cart wheel creaks once."

    for used in (1, 2):
        pane.get_by_role("button", name="use this").first.click()
        expect(pane.locator(".take-row .chip.ok")).to_have_count(used)
    expect(row).to_contain_text("ready")
    expect(pane).to_contain_text("2 in use")


def test_a_length_out_of_reach_becomes_the_nearest_one(workbench, voice, page):
    door = _door(workbench)
    _open(page, workbench, f"?side=effects&sound={door}")
    length = page.locator(".line-pane").get_by_label("how long")
    length.fill("90")
    length.press("Tab")
    until(lambda: _place(workbench)["sounds"][0]["seconds"] == 30)
    expect(length).to_have_value("30")


def _processing(wb, name: str) -> dict:
    return next(each for each in _place(wb)["sounds"] if each["name"] == name)["processing"]


def test_how_loud_steps_from_how_loud_it_is_and_goes_back(workbench, voice, page):
    door = _door(workbench, takes=1)
    _open(page, workbench, f"?side=effects&sound={door}")
    pane = page.locator(".line-pane")
    loud = pane.get_by_label("how loud", exact=True)
    expect(loud).to_have_value("")
    expect(loud).to_have_attribute("placeholder", "\u221231 as made")
    # Both fields keep to their columns, so the last step is inside the pane.
    assert pane.locator(".dpane-body").evaluate("el => el.scrollWidth <= el.clientWidth")
    heard = pane.locator(".take-row audio")
    before = heard.get_attribute("src")
    # Pressed twice over, it is asked for once.
    for _ in range(2):
        pane.get_by_role("button", name="increase").click()
    until(lambda: _processing(workbench, "door") == {"level": -29})
    expect(loud).to_have_value("-29")
    expect(pane).to_contain_text("made at about \u221231 dB")
    assert [asked.level for _, asked in voice.processed] == [-29]
    # The take done anew is another sound at another address, so the player reads it again.
    expect(heard).not_to_have_attribute("src", before)
    expect(_row(page, "door")).to_contain_text("to pick")

    pane.get_by_role("button", name="as made").click()
    until(lambda: _processing(workbench, "door") == {})
    expect(loud).to_have_value("")


@pytest.mark.allow_problems
def test_a_level_that_is_refused_goes_back_to_what_it_was(workbench, voice, page):
    door = _door(workbench, takes=1)
    _open(page, workbench, f"?side=effects&sound={door}")
    loud = page.locator(".line-pane").get_by_label("how loud", exact=True)
    voice.no_processing = VoiceFailed("refused", "not that one")
    loud.fill("-10")
    loud.press("Tab")
    expect(page.locator(".toast.error")).to_be_visible()
    expect(loud).to_have_value("")
    assert _processing(workbench, "door") == {}


def test_a_sound_that_loops_has_no_fades_and_goes_round(workbench, voice, page):
    door = _door(workbench, takes=1)
    _open(page, workbench, f"?side=effects&sound={door}")
    pane = page.locator(".line-pane")
    more = pane.get_by_role("button", name=re.compile("^more silence cut off"))
    more.click()
    fades_out = pane.get_by_label("fades out")
    fades_out.fill("0.3")
    fades_out.press("Tab")
    until(lambda: _processing(workbench, "door") == {"fade_out": 0.3})
    expect(pane.locator(".fold-sum.changed")).to_have_text("fades out 0.3 s, silence cut off")
    pane.locator(".switch").filter(has_text="loops").click()
    expect(pane.locator(".fold-sum")).to_have_text("loops, silence cut off")
    expect(fades_out).to_have_count(0)
    expect(_row(page, "door")).to_contain_text("asked for 1 s, loops")
    assert pane.locator(".take-row audio").evaluate("(audio) => audio.loop")


def test_ticked_sounds_are_brought_to_one_level_and_back(workbench, voice, page):
    _door(workbench, takes=1)
    _write(
        workbench, {"name": "coin", "description": "A coin lands.", "processing": {"level": -25}}
    )
    _open(page, workbench)
    for name in ("door", "coin"):
        _row(page, name).get_by_role("checkbox").check()
    pane = page.locator(".line-pane")
    expect(pane).to_contain_text("the same for all 2")
    levels = pane.get_by_role("list", name="how loud each is").get_by_role("listitem")
    expect(levels).to_have_text(["door\u221231 dB", "coinno take yet"])
    loud = pane.get_by_label("how loud", exact=True)
    loud.fill("-20")
    loud.press("Tab")
    done = page.locator(".toast.done")
    expect(done).to_contain_text("1 sound redone at \u221220 dB")
    expect(levels.first).to_have_text("door\u221220 dB")
    assert [_processing(workbench, name) for name in ("door", "coin")] == [{"level": -20}] * 2

    done.get_by_role("button", name="undo").click()
    until(lambda: _processing(workbench, "door") == {})
    assert _processing(workbench, "coin") == {"level": -25}
    expect(levels.first).to_have_text("door\u221231 dB")


def test_without_the_server_only_a_sound_with_takes_waits_to_be_set(workbench, voice, page):
    door = _door(workbench, takes=1)
    _write(workbench, {"name": "coin", "description": "A coin lands."})
    voice.health = Health("down", "nobody answers")
    post_json(workbench.base, "/checks/voice_server/run", {})
    _open(page, workbench, f"?side=effects&sound={door}")
    expect(page.locator(".service-notice")).to_contain_text("so does changing how loud they are")
    loud = page.locator(".line-pane").get_by_label("how loud", exact=True)
    expect(loud).to_be_disabled()
    _row(page, "coin").click()
    expect(loud).to_be_enabled()
    loud.fill("-18")
    loud.press("Tab")
    until(lambda: _processing(workbench, "coin") == {"level": -18})


def test_an_action_is_made_from_the_words_it_starts_with(workbench, voice, page):
    _imp(workbench, "attack", "hurt")
    _open(page, workbench)
    row = _row(page, "attack")
    expect(row).to_contain_text("no sound")
    row.click()
    pane = page.locator(".line-pane")
    expect(pane.get_by_label("what is heard")).to_have_value(re.compile("attack"))
    assert _place(workbench)["sounds"] == []
    pane.get_by_role("button", name="make", exact=True).click()
    expect(row).to_contain_text("to pick", timeout=IN_TIME)
    # The pane stays with it as it becomes a sound of its own.
    expect(pane.locator(".take-row")).to_have_count(3)
    expect(_row(page, "hurt")).to_contain_text("no sound")


def test_ticked_sounds_are_given_words_and_made_together(workbench, voice, page):
    _imp(workbench, "attack")
    _door(workbench)
    voice.holds_after = 1
    _open(page, workbench)
    for name in ("attack", "door"):
        _row(page, name).get_by_role("checkbox").check()
    pane = page.locator(".line-pane")
    pane.get_by_label("Moss Imp · attack").fill("Claws tear moss.")
    pane.get_by_label("added to each").fill("Close and dry.")
    bar = page.get_by_role("group", name="selected sounds")
    choose(bar, "how many takes", "1 take each")
    bar.get_by_role("button", name="make", exact=True).click()
    expect(page.locator(".sound-job")).to_contain_text("Making 2 sounds, 1 take each")
    voice.go_on.set()
    expect(page.locator(".sound-job")).to_have_count(0, timeout=IN_TIME)
    heard = {each["name"]: each["description"] for each in _place(workbench)["sounds"]}
    assert heard == {
        "attack": "Claws tear moss. Close and dry.",
        "door": "An oak door creaks. Close and dry.",
    }
    expect(bar).to_have_count(0)


def test_a_sound_is_removed(workbench, voice, page):
    _door(workbench)
    _open(page, workbench)
    _row(page, "door").get_by_role("checkbox").check()
    page.get_by_role("group", name="selected sounds").get_by_role("button", name="remove").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove sound").click()
    expect(page.locator(".stage")).to_contain_text("no sound effects yet")
    assert _place(workbench)["sounds"] == []


def test_without_the_model_it_can_still_be_written_and_picked(workbench, voice, page):
    door = _door(workbench, takes=2)
    voice.health = Health("ok", effects=EffectsHealth(is_ready=False, missing=("the model",)))
    _open(page, workbench, f"?side=effects&sound={door}")
    notice = page.locator(".service-notice")
    expect(notice).to_contain_text("smidja-voice fetch --effects")
    pane = page.locator(".line-pane")
    expect(pane.get_by_role("button", name="make again")).to_be_disabled()
    pane.get_by_role("button", name="use this").first.click()
    expect(_row(page, "door")).to_contain_text("ready")
    voice.health = StandInVoice().health
    notice.get_by_role("button", name="check again").click()
    expect(notice).to_have_count(0)
    expect(pane.get_by_role("button", name="make again")).to_be_enabled()


def test_by_action_what_the_game_plays_is_heard_in_order(workbench, voice, page):
    # Long enough that the bar is still there to be stopped.
    voice.sound = lambda clip: wav_bytes(20)
    door = _door(workbench, takes=1)
    take = _place(workbench)["sounds"][0]["takes"][0]["id"]
    _ok(workbench, "/sound-effects/mark", {"use": [{"take": take}]})
    _open(page, workbench)
    page.get_by_role("group", name="group the sounds").get_by_role(
        "button", name="by action"
    ).click()
    page.locator(".cast-head").get_by_role("button", name="play").click()
    expect(page.locator(".listen-bar")).to_contain_text("sound 1 of 1")
    page.get_by_role("button", name="stop listening").click()
    expect(page.locator(".listen-bar")).to_have_count(0)
    assert door


def test_the_catalog_leads_to_an_actions_sound_and_back(workbench, voice, page):
    imp = _imp(workbench, "attack")
    page.goto(f"{workbench.base}/#/catalog/characters?item={imp}")
    page.locator('.cat-item:has-text("Moss Imp")').click()
    page.locator(".cat-views").get_by_role("button", name=re.compile(r"^\W*sounds")).click()
    page.locator(".snd-view").get_by_role("button", name=re.compile(r"sound$")).first.click()
    page.get_by_role("menuitem", name=re.compile("^make a sound effect →")).click()
    pane = page.locator(".line-pane")
    expect(pane).to_contain_text("Moss Imp")
    pane.get_by_role("button", name="make", exact=True).click()
    expect(pane.locator(".take-row")).to_have_count(3, timeout=IN_TIME)

    page.get_by_role("button", name="← Moss Imp").click()
    expect(page.locator(".snd-view")).to_contain_text("3 takes to pick")
    page.get_by_role("button", name="pick →").click()
    pane.get_by_role("button", name="use this").first.click()
    page.get_by_role("button", name="← Moss Imp").click()
    expect(page.locator(".snd-row")).to_have_count(1)
