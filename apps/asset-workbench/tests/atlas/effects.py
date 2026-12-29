"""The effects scene: the Moss Imp's and Ember's actions, a few with no sound yet, and the sounds of
the game outside any character, in every state. On the voices scene's stand-in server."""

from __future__ import annotations

import re

from conftest import get_json, make_character
from playwright.sync_api import Page
from workbench_voice import EffectsHealth, Health

from atlas import voices
from atlas.voices import _made, _ok

# Name, what is heard, how long, the takes made and which of them are used.
Outside = tuple[str, str, float, int, tuple[int, ...]]
OUTSIDE: list[Outside] = [
    ("door_open", "A heavy oak door creaks open on iron hinges and knocks the wall.", 2, 3, (0,)),
    ("coin", "A small coin lands on stone, one bright ring.", 0.6, 3, (0, 1)),
    ("rain", "Steady rain on a slate roof, no thunder.", 12, 2, ()),
    ("door_knock", "Knuckles rap a thick oak door, three quick knocks.", 0.6, 3, (0, 1)),
    ("mill_wheel", "A wooden mill wheel turns slowly in water, creaking.", 8, 0, ()),
]
# What is done to them once made: the knock cannot be brought as loud as that.
PROCESSED = {
    "rain": {"level": -36, "loop": True},
    "door_knock": {"level": -8},
    "door_open": {"fade_out": 0.3},
}
# By the animation: what is heard, how long, the takes made and which of them are used.
IMP = {
    "attack": ("Sharp claws tear through wet moss, one quick swipe.", 0.6, 3, ()),
    "hurt": ("A soggy clump of moss is hit, a dull wet thud.", 0.5, 2, (0, 1)),
}
EMBER = {
    "attack": ("A heavy iron hammer swings and hits packed earth.", 0.8, 2, (1,)),
    "walk": ("Leather boots, one step on dry leaves.", 0.5, 2, (0,)),
}
NEEDS = {"Moss Imp": ("idle", "walk", "attack", "hurt"), "Ember": ("walk", "jump", "attack")}


def _sound(base: str, sound: dict, takes: int, used: tuple[int, ...]) -> str:
    (id,) = _ok(base, "/sound-effects/write", {"sounds": [sound]})["sounds"]
    if takes:
        made = _made(base, _ok(base, "/sound-effects/make", {"sounds": [id], "takes": takes}))
        if used:
            _ok(base, "/sound-effects/mark", {"use": [{"take": made[at]} for at in used]})
    return id


def _actor(base: str, name: str, role: str, does: dict, types: dict[str, str]) -> dict[str, str]:
    who = make_character(base, name, role=role)["id"]
    for needed in NEEDS[name]:
        body = {"character_id": who, "anim_type_id": types[needed], "mode": "add"}
        _ok(base, "/catalog/requirements/set", body)
    made = {"who": who}
    for action, (heard, seconds, takes, used) in does.items():
        sound = {"character_id": who, "anim_type_id": types[action], "description": heard}
        made[action] = _sound(base, {**sound, "seconds": seconds}, takes, used)
    return made


def fill_effects(base: str) -> dict[str, str]:
    """The ids the states' routes name: {imp}, {attack} (whose takes wait to be picked), {walk} (an
    action with no sound), {door}, {coin} (two takes in use), {rain} (it loops) and {knock} (short of
    how loud it is asked to be)."""
    outside = {
        name: _sound(base, {"name": name, "description": heard, "seconds": seconds}, takes, used)
        for name, heard, seconds, takes, used in OUTSIDE
    }
    done = [{"id": outside[name], "processing": how} for name, how in PROCESSED.items()]
    _ok(base, "/sound-effects/write", {"sounds": done})
    types = {each["name"]: each["id"] for each in get_json(base, "/catalog.json")["anim_types"]}
    imp = _actor(base, "Moss Imp", "enemy", IMP, types)
    ember = _actor(base, "Ember", "player", EMBER, types)
    # Changed since it was made, so it is stale.
    changed = {"id": ember["walk"], "description": "Leather boots, one step on wet cobbles."}
    _ok(base, "/sound-effects/write", {"sounds": [changed]})
    walk = f"{imp['who']}:{types['walk']}"
    named = {"door": "door_open", "coin": "coin", "rain": "rain", "knock": "door_knock"}
    return {"imp": imp["who"], "attack": imp["attack"], "walk": walk} | {
        key: outside[name] for key, name in named.items()
    }


def redoes(page: Page) -> None:
    """The sounds outside a character with takes, brought to one level."""
    for name in ("door_open", "coin", "rain", "door_knock"):
        page.get_by_role("checkbox", name=f"select {name}").check()
    loud = page.locator(".line-pane").get_by_label("how loud", exact=True)
    loud.fill("-20")
    loud.press("Tab")
    page.locator(".toast.done").wait_for()


def makes(page: Page) -> None:
    """Every sound shown is made, and the server holds after the first take: until the next state
    lets it go on."""
    voices.SERVER.go_on.clear()
    voices.SERVER.holds_after = 1
    page.get_by_role("button", name=re.compile(r"^make \d+ sound")).click()
    page.locator(".sound-job .seg.ok").first.wait_for()


def _answers(page: Page, health: Health) -> None:
    voices.SERVER.health = health
    page.evaluate(
        "() => fetch('/checks/voice_server/run', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'})"
    )
    page.reload()
    page.locator(".service-notice").wait_for()


def model_missing(page: Page) -> None:
    voices.SERVER.go_on.set()
    page.locator(".sound-job").wait_for(state="detached")
    _answers(
        page, Health("ok", effects=EffectsHealth(is_ready=False, missing=("moss-soundeffect",)))
    )


def effects_down(page: Page) -> None:
    _answers(page, Health("down", "nobody answers"))
