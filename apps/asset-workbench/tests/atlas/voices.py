"""The voices scene: Ember and Bram cast, Old Tinker not yet; a dialog of the story they all speak
in; named lines in every state. The voice server is a stand-in whose clips have a shape, so their
waveforms look like speech."""

from __future__ import annotations

import io
import math
import random
import re
import wave
from array import array
from dataclasses import replace

from conftest import get_json, make_character, post_json, until
from playwright.sync_api import Page
from stand_in_voice import StandInVoice
from workbench_voice import Clip, Health, Processed, Processing

RATE = 8000
# The voice server the scene runs on, for the states that hold it or take it away.
SERVER: StandInVoice = StandInVoice()
# Name, (emotion, intent) and words, the takes recorded and which of them are used.
Named = tuple[str, str, str, str, int, tuple[int, ...]]
EMBER: list[Named] = [
    ("hurt_01", "in pain", "breath knocked out", "Agh, not the ribs again.", 3, (0, 1)),
    ("found_it", "relieved", "", "There you are.", 0, ()),
    ("low_health", "exhausted", "", "I cannot take another one of those.", 2, (0,)),
]
BRAM: list[Named] = [
    ("greet_01", "gruff", "", "Mind the sparks.", 2, (1,)),
    ("forge_idle", "", "", "Iron does not care how you feel.", 0, ()),
]
SCRIPT = [
    "Ember (whispering, so the thing in the yard does not hear): The bridge is out. We go around, or we do not go at all.",
    "Bram (grieving, he will not say it twice): My father's hammer is in there.",
    "Ember (hopeful, she has only just seen it): There is another way in, under the wheel.",
    "Old Tinker (sly, he is enjoying this): Keys are for people who pay their way.",
    "Bram (tired): Then under the wheel it is.",
    "Ember (steady): Then we go together, or not at all.",
]  # fmt: skip
# The script's lines by the start of their words: the takes recorded and those used.
SCRIPT_TAKES = {
    "The bridge is out": (3, ()),
    "My father's hammer": (2, (0,)),
    "Then under the wheel": (2, (1,)),
    "Then we go together": (2, (0,)),
}
EMBER_IS = (
    "Female, around 25 years old, warm alto with a slight rasp, clear neutral English accent, "
    "medium pace, confident and dry-humoured."
)
BRAM_IS = (
    "Male, around 60 years old, deep gravelly bass, slow and weary, rough northern English "
    "accent, an old blacksmith."
)


# How much louder than it was made a sound can be brought before it would distort, in dB.
HEADROOM = 7


def _shaped(chance: random.Random, seconds: float) -> bytes:
    levels = [chance.uniform(0.1, 0.9) for _ in range(int(seconds * 7) + 2)]
    samples = array("h")
    for at in range(int(seconds * RATE)):
        part, along = divmod(at / RATE * 7, 1)
        level = levels[int(part)] * math.sin(math.pi * along) ** 0.7
        samples.append(int(20000 * level * chance.uniform(-1, 1)))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(samples.tobytes())
    return buffer.getvalue()


class Speaks(StandInVoice):
    """Clips of a second or three, loud and quiet as syllables are; each sound made as loud as it
    happens to be, and brought no further than its headroom."""

    def sound(self, clip: Clip) -> bytes:
        return _shaped(random.Random(clip.url), min(4.0, 0.7 + len(clip.words) * 0.05))

    def process(self, sound: bytes, processing: Processing) -> Processed:
        chance = random.Random(sound)
        made = chance.uniform(-33, -21)
        level = made if processing.level is None else min(processing.level, made + HEADROOM)
        seconds = round(chance.uniform(0.5, 1.9), 1)
        return Processed(
            _shaped(chance, seconds), replace(self.new, seconds=seconds, level_db=level)
        )


def _ok(base: str, path: str, body: dict) -> dict:
    status, answer = post_json(base, path, body)
    assert status == 200, answer
    return answer


def _made(base: str, answer: dict) -> list[str]:
    """The takes of the job ``answer`` put on the line, once it is done."""
    job = answer["render"]["id"]

    def done() -> list[str] | None:
        entry = next(e for e in get_json(base, "/renders")["entries"] if e["id"] == job)
        assert entry["state"] != "failed", entry
        return entry["result"]["takes"] if entry["state"] == "done" else None

    return until(done)


def _voiced(base: str, name: str, description: str) -> str:
    character = make_character(base, name, role="player" if name == "Ember" else "npc")["id"]
    asked = {"character_id": character, "description": description, "count": 3}
    takes = _made(base, _ok(base, "/voices/cast", asked))
    _ok(base, "/voices/choose", {"character_id": character, "take": takes[1]})
    return character


def _record(base: str, line: str, takes: int, used: tuple[int, ...]) -> None:
    if not takes:
        return
    made = _made(base, _ok(base, "/voices/record", {"lines": [line], "takes": takes}))
    if used:
        _ok(base, "/voices/mark", {"pick": [made[at] for at in used]})


def _named(base: str, character: str, lines: list[Named]) -> dict[str, str]:
    sent = [
        {"character_id": character, "name": name, "emotion": emotion, "intent": intent, "words": words}
        for name, emotion, intent, words, _, _ in lines
    ]  # fmt: skip
    ids = _ok(base, "/voices/lines", {"lines": sent})["lines"]
    for line, (*_, takes, used) in zip(ids, lines, strict=True):
        _record(base, line, takes, used)
    return {name: id for id, (name, *_) in zip(ids, lines, strict=True)}


def _script(base: str) -> None:
    quest = _ok(base, "/story/quests/save", {"name": "the miller's key"})
    step = _ok(base, "/story/steps/save", {"quest_id": quest["id"], "goal": "get into the mill"})
    asked = {"step_id": step["id"], "name": "the mill at dusk"}
    dialog = _ok(base, "/story/dialogs/save", asked)
    for text in SCRIPT:
        _ok(base, "/story/lines/save", {"dialog_id": dialog["id"], "text": text})
    for line in get_json(base, "/voices.json")["lines"]:
        for start, (takes, used) in SCRIPT_TAKES.items():
            if line["words"].startswith(start):
                _record(base, line["id"], takes, used)


def forget_characters(base: str) -> None:
    for row in get_json(base, "/catalog.json")["characters"]:
        _ok(base, "/catalog/characters/remove", {"id": row["id"]})


def records(page: Page) -> None:
    """Every line shown is recorded, and the server holds after the first take: until the next
    state lets it go on."""
    SERVER.go_on.clear()
    SERVER.holds_after = 1
    page.get_by_role("button", name=re.compile(r"^record \d+ lines")).click()
    page.locator(".sound-job .seg.ok").first.wait_for()


def server_down(page: Page) -> None:
    SERVER.go_on.set()
    SERVER.health = Health("down", "nobody answers")
    page.locator(".sound-job").wait_for(state="detached")
    page.evaluate(
        "() => fetch('/checks/voice_server/run', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'})"
    )
    page.reload()
    page.locator(".service-notice").wait_for()


def recording_fails(page: Page) -> None:
    """The server answers again, and a line recorded once more is given up after one take."""
    SERVER.health = Health("ok", languages=("english",), speakers=("ryan", "serena"))
    SERVER.fails_after = 1
    page.evaluate(
        "() => fetch('/checks/voice_server/run', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'})"
    )
    page.reload()
    page.locator(".line-table .dt-row").get_by_role("button", name="record").first.click()
    page.locator(".service-notice").filter(has_text="Recording failed:").wait_for()


def fill_voices(base: str) -> dict[str, str]:
    """The ids the states' routes name: {ember}, {bram}, {tinker}, {pick} (a line whose takes wait
    to be picked) and {named} (one with two takes in use)."""
    ember, bram = _voiced(base, "Ember", EMBER_IS), _voiced(base, "Bram", BRAM_IS)
    tinker = make_character(base, "Old Tinker")["id"]
    named = _named(base, ember, EMBER)
    _named(base, bram, BRAM)
    _script(base)
    # Changed since it was recorded, so it is stale.
    changed = {"id": named["low_health"], "words": "I can't take another one of those."}
    _ok(base, "/voices/lines", {"lines": [changed]})
    lines = get_json(base, "/voices.json")["lines"]
    pick = next(line["id"] for line in lines if line["state"] == "to_pick")
    return {"ember": ember, "bram": bram, "tinker": tinker, "pick": pick, "named": named["hurt_01"]}
