"""The voice tools (``mcp_only``, offered while the voices feature is on): a voice made for a
character, its lines written, recorded and their takes picked.

Each asks the voices place's own routes (the part ``routes``), so the checks and refusals are the
page's. No agent can hear a take, so an answer says what the voice server measured in it (the words
it heard, how much it sounds like the voice) and where its file is, for a person to listen to.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import cast

from workbench_agent import JsonObject

from ....agent_tools import Answer, Caller
from .asking import bad_args, character_id, line_pause, live_of, routes_of, rows_of, says
from .characters import character_named
from .pauses import paused_said
from .routed import Row
from .sounds import effect_takes, mark_effects
from .workbench import boards_of

# How many lines one answer holds unless more are asked for.
LINES = 50
# What is said of a line and of a take beside its ids.
LINE = ("id", "name", "dialog", "words", "emotion", "intent", "state", "why", "language")
TAKE = (
    "id",
    "picked",
    "dropped",
    "words",
    "description",
    "language",
    "seconds",
    "library_id",
    "seed",
)
HEARD = ("heard", "words_wrong", "likeness")


def _take(take: Row, folder: Path) -> JsonObject:
    checks = cast("Row", take["checks"])
    return {**says(take, TAKE), **says(checks, HEARD), "file": str(folder / str(take["file"]))}


def _voice(row: Row) -> JsonObject | None:
    voice = cast("Row | None", row["voice"])
    if voice is None:
        return None
    samples = cast("Mapping[str, str]", voice["samples"])
    return {**says(voice, ("speaker", "description")), "languages": sorted(samples)}


def _cast_row(row: Row, names: Mapping[str, str]) -> JsonObject:
    counts = cast("Mapping[str, int]", row["lines"])
    said: JsonObject = {
        "character_id": row["character_id"],
        "character": row["name"],
        "voice": _voice(row),
        "lines": {state: count for state, count in counts.items() if count},
    }
    if row["follows"]:
        said["voice_of"] = names[str(row["follows"])]
    return said


def list_lines(args: JsonObject, caller: Caller) -> Answer:
    """Lines with their state and takes, narrowed; who is cast; for one character also the voices
    made for it to choose from."""
    place = routes_of(caller).ask("GET", "/voices.json")
    folder = live_of(caller).studio.folder
    only = character_id(caller, args["character"]) if "character" in args else None
    names = {str(row["character_id"]): str(row["name"]) for row in rows_of(place, "cast")}
    found = [line for line in rows_of(place, "lines") if _fits(line, args, only)]
    limit, offset = cast("int", args.get("limit") or LINES), cast("int", args.get("offset") or 0)
    lines = [
        {
            **says(line, LINE),
            "character": names[str(line["character_id"])],
            "takes": [_take(take, folder) for take in rows_of(line, "takes")],
        }
        for line in found[offset : offset + limit]
    ]
    done: JsonObject = {
        "cast": [
            _cast_row(row, names)
            for row in rows_of(place, "cast")
            if only is None or row["character_id"] == only
        ],
        "lines": lines,
        "total": len(found),
    }
    if only is not None:
        done["voices"] = [
            _take(take, folder)
            for take in rows_of(place, "voices")
            if take["character_id"] == only and not take["dropped"]
        ]
    return Answer(done, text=_listed(done, len(found) - offset - len(lines)))


def _fits(line: Row, args: JsonObject, only: str | None) -> bool:
    words = f"{line['name']} {line['words']}".casefold()
    return (
        (only is None or line["character_id"] == only)
        and str(args.get("dialog") or "").casefold() in str(line["dialog"]).casefold()
        and args.get("state") in (None, line["state"])
        and args.get("language") in (None, line["language"])
        and all(word in words for word in str(args.get("q") or "").casefold().split())
    )


def _listed(done: JsonObject, more: int) -> str:
    said = [
        f"{line['id']} {line['character']}"
        f" ({line.get('name') or line.get('dialog') or 'a line'}), {line['state']}: {line['words']}"
        for line in cast("list[Row]", done["lines"])
    ]
    if more > 0:
        said.append(f"and {more} more: ask on with offset")
    return "\n".join(said) or "no line fits; write_lines adds one"


def design_voice(args: JsonObject, caller: Caller) -> Answer:
    if "description" in args and "speaker" in args:
        raise bad_args("design_voice", "describe a voice or name a speaker, not both")
    character = character_named(boards_of(caller), str(args["character"]))
    sent = {name: value for name, value in args.items() if name != "character"}
    asked = routes_of(caller).ask("POST", "/voices/cast", {"character_id": character["id"], **sent})
    job = str(cast("Row", asked["render"])["id"])
    pause = line_pause(caller)
    done: JsonObject = {"job_id": job, "character": character["name"], **pause}
    text = f"job {job} makes them; list_lines of {character['name']} has them"
    return Answer(done, text=text + paused_said(pause))


def write_lines(args: JsonObject, caller: Caller) -> Answer:
    lines = [dict(line) for line in cast("list[Row]", args.get("lines") or [])]
    remove = cast("list[str]", args.get("remove") or [])
    if not lines and not remove:
        raise bad_args("write_lines", "give lines to write, or ids to remove")
    for line in lines:
        if "character" in line:
            line["character_id"] = character_id(caller, line.pop("character"))
    wrote = routes_of(caller).ask("POST", "/voices/lines", {"lines": lines, "remove": remove})
    done: JsonObject = {"lines": wrote["lines"], "removed": len(remove)}
    return Answer(done, text=f"{len(lines)} written, {len(remove)} removed")


def record_lines(args: JsonObject, caller: Caller) -> Answer:
    sent = {name: value for name, value in args.items() if name != "character"}
    if "character" in args:
        sent["character_id"] = character_id(caller, args["character"])
    asked = routes_of(caller).ask("POST", "/voices/record", sent)
    entry, left_out = cast("Row", asked["render"]), rows_of(asked, "left_out")
    lines = cast("list[str]", cast("Row", entry["body"])["lines"])
    pause = line_pause(caller)
    done: JsonObject = {"job_id": entry["id"], "lines": len(lines), "left_out": left_out, **pause}
    text = f"job {entry['id']} records {len(lines)} lines"
    if left_out:
        text += f"; {len(left_out)} left out, their characters cannot say them yet"
    return Answer(done, text=text + paused_said(pause))


def pick_takes(args: JsonObject, caller: Caller) -> Answer:
    """Takes of lines and of sound effects, told apart by whose id each is."""
    asked = {name: cast("list[str]", ids) for name, ids in args.items() if ids}
    if not asked:
        raise bad_args("pick_takes", "name takes to pick, unpick, drop or undrop")
    effects = effect_takes(caller)
    lines = {name: [each for each in ids if each not in effects] for name, ids in asked.items()}
    takes: list[JsonObject] = []
    # The lines' first: an id nobody knows is refused there, before anything is changed.
    if any(lines.values()):
        marked = rows_of(routes_of(caller).ask("POST", "/voices/mark", lines), "takes")
        takes += [
            {
                "id": take["id"],
                **says({"line": take["line_id"] or take["script_id"]}, ("line",)),
                "picked": take["picked"],
                "dropped": take["dropped"],
            }
            for take in marked
        ]
    heard = {name: [each for each in ids if each in effects] for name, ids in asked.items()}
    if any(heard.values()):
        takes += mark_effects(caller, heard)
    return Answer({"takes": takes}, text=f"{len(takes)} takes changed")
