"""The sound effect tools (``mcp_only``, offered while that feature is on): the game's sounds nobody
says, written, made and read. Their takes are picked by ``voices.pick_takes``, as a line's are.

Each asks the app's own routes (the part ``routes``), so the checks and refusals are the page's. No
agent can hear a take, so an answer says where its file is, for a person to listen to.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import cast

from workbench_agent import JsonObject

from ....agent_tools import Answer, Caller
from .asking import bad_args, character_id, line_pause, live_of, routes_of, rows_of, says
from .pauses import paused_said
from .routed import Row
from .workbench import SOUNDS

# How many sounds one answer holds unless more are asked for.
MOST = 50
# What is said of a sound and of a take beside its ids.
SOUND = (
    "id",
    "name",
    "character",
    "animation",
    "description",
    "seconds",
    "processing",
    "state",
    "why",
    "tracks",
)
TAKE = ("id", "dropped", "description", "seconds", "library_id", "seed")
# What pick_takes calls each choice, and what the route does.
CHOICES = {"unpick": "unuse", "drop": "drop", "undrop": "undrop"}


def _heard(caller: Caller) -> list[Row]:
    return rows_of(routes_of(caller).ask("GET", "/sound-effects.json"), "sounds")


def _take(take: Row, folder: Path) -> JsonObject:
    said = says(take, TAKE)
    if take["in_use"]:
        said["picked"] = True
    if (level := cast("Row", take["checks"]).get("level_db")) is not None:
        said["level"] = level
    return {**said, "file": str(folder / str(take["file"]))}


def list_sounds(args: JsonObject, caller: Caller) -> Answer:
    """Sounds with their state and takes, narrowed."""
    folder = live_of(caller).studio.folder
    only = character_id(caller, args["character"]) if "character" in args else None
    place = routes_of(caller).ask("GET", "/sound-effects.json")
    found = [sound for sound in rows_of(place, "sounds") if _fits(sound, args, only)]
    limit, offset = cast("int", args.get("limit") or MOST), cast("int", args.get("offset") or 0)
    shown = found[offset : offset + limit]
    done: JsonObject = {
        "sounds": [
            {**says(each, SOUND), "takes": [_take(take, folder) for take in rows_of(each, "takes")]}
            for each in shown
        ],
        "total": len(found),
        "states": dict(Counter(str(each["state"]) for each in found)),
    }
    text = _listed(shown, len(found) - offset - len(shown))
    if "state" not in args:  # an animation with no sound is in none
        silent = _silent(place, args, only)
        done |= {"silent": silent[:limit], "silent_total": len(silent)}
        text += f"\n{len(silent)} animations have no sound written" if silent else ""
    return Answer(done, text=text)


def _silent(place: Row, args: JsonObject, only: str | None) -> list[JsonObject]:
    """The characters' animations no sound is written for, narrowed as the sounds are, with the
    tracks each has already."""
    names = {row["character_id"]: str(row["name"]) for row in rows_of(place, "characters")}
    words = str(args.get("q") or "").casefold().split()
    return [
        {
            "character": names[action["character_id"]],
            "animation": action["name"],
            **says(action, ("tracks",)),
        }
        for action in rows_of(place, "actions")
        if only in (None, action["character_id"])
        and all(word in str(action["name"]).casefold() for word in words)
    ]


def _fits(sound: Row, args: JsonObject, only: str | None) -> bool:
    words = f"{sound['name']} {sound['animation'] or ''} {sound['description']}".casefold()
    return (
        (only is None or sound["character_id"] == only)
        and args.get("state") in (None, sound["state"])
        and all(word in words for word in str(args.get("q") or "").casefold().split())
    )


def _listed(sounds: Collection[Row], more: int) -> str:
    said = [
        f"{each['id']} {each['name']} ({each['character'] or 'nobody'}), "
        f"{each['state']}: {each['description']}"
        for each in sounds
    ]
    if more > 0:
        said.append(f"and {more} more: ask on with offset")
    return "\n".join(said) or "no sound fits; write_sounds adds one"


def write_sounds(args: JsonObject, caller: Caller) -> Answer:
    sounds = [dict(sound) for sound in cast("list[Row]", args.get("sounds") or [])]
    remove = cast("list[str]", args.get("remove") or [])
    if not sounds and not remove:
        raise bad_args("write_sounds", "give sounds to write, or ids to remove")
    animations = _animations(caller) if any(each.get("animation") for each in sounds) else {}
    for sound in sounds:
        if "character" in sound:
            said = sound.pop("character")
            sound["character_id"] = character_id(caller, said) if said else None
        if "animation" in sound:
            said = str(sound.pop("animation"))
            sound["anim_type_id"] = _animation_id(animations, said) if said else None
    body: JsonObject = {"sounds": sounds, "remove": remove}
    wrote = routes_of(caller).ask("POST", "/sound-effects/write", body)
    processed = len(cast("list[str]", wrote["processed"]))
    done: JsonObject = {
        "sounds": wrote["sounds"],
        "removed": len(remove),
        "processed": processed,
    }
    anew = f", {processed} takes processed anew" if processed else ""
    return Answer(done, text=f"{len(sounds)} written, {len(remove)} removed{anew}")


def _animations(caller: Caller) -> dict[str, str]:
    """The game's animation types: each one's name by its id."""
    types = rows_of(routes_of(caller).ask("GET", "/catalog.json"), "anim_types")
    return {str(each["id"]): str(each["name"]) for each in types}


def _animation_id(animations: Mapping[str, str], said: str) -> str:
    """The animation type ``said`` names, by its id or its name in any case."""
    if said in animations:
        return said
    wanted = " ".join(said.split()).casefold()
    for type_id, name in animations.items():
        if name.casefold() == wanted:
            return type_id
    there = ", ".join(animations.values())
    raise bad_args("write_sounds", f"the game has no animation {said}; it has {there}")


def make_sounds(args: JsonObject, caller: Caller) -> Answer:
    sent = {name: value for name, value in args.items() if name != "character"}
    if "character" in args:
        sent["character_id"] = character_id(caller, args["character"])
    asked = routes_of(caller).ask("POST", "/sound-effects/make", sent)
    job, sounds = str(cast("Row", asked["render"])["id"]), cast("list[str]", asked["sounds"])
    pause = line_pause(caller)
    done: JsonObject = {"job_id": job, "sounds": sounds, **pause}
    many = "a sound" if len(sounds) == 1 else f"{len(sounds)} sounds"
    return Answer(done, text=f"job {job} makes {many}; list_sounds has them{paused_said(pause)}")


def effect_takes(caller: Caller) -> set[str]:
    """The ids of the sound effects' takes; none while that feature is off."""
    if SOUNDS not in caller.parts:
        return set()
    return {str(take["id"]) for sound in _heard(caller) for take in rows_of(sound, "takes")}


def mark_effects(caller: Caller, asked: Mapping[str, list[str]]) -> list[JsonObject]:
    """What ``pick_takes`` does to takes of sound effects, and how they are now."""
    body: JsonObject = {route: asked.get(name, []) for name, route in CHOICES.items()}
    body["use"] = [{"take": take_id} for take_id in asked.get("pick", [])]
    marked = rows_of(routes_of(caller).ask("POST", "/sound-effects/mark", body), "takes")
    return [
        {
            "id": take["id"],
            "sound": take["sound_id"],
            "picked": take["in_use"],
            "dropped": take["dropped"],
        }
        for take in marked
    ]
