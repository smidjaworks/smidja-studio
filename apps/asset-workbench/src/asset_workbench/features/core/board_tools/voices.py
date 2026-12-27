"""The voice tools (``mcp_only``, offered while the voices feature is on): a voice made for a
character, its lines written, recorded and their takes picked.

Each asks the voices place's own routes (the part ``routes``), so the checks and refusals are the
page's. No agent can hear a take, so an answer says what the voice server measured in it (the words
it heard, how much it sounds like the voice) and where its file is, for a person to listen to.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

from sprite_workbench.web.errors import Invalid
from workbench_agent import JsonObject

from ....agent_tools import Answer, Caller
from .characters import character_named
from .pauses import Pause, pause_of, paused_said
from .routed import Routes, Row
from .workbench import ROUTES, Live, boards_of

# How many lines one answer holds unless more are asked for.
LINES = 50
# What is said of a line and of a take beside its ids.
LINE = ("id", "name", "dialog", "words", "emotion", "intent", "state", "why", "language")
TAKE = ("id", "picked", "dropped", "words", "description", "language", "seconds")
HEARD = ("heard", "words_wrong", "likeness")


def _routes(caller: Caller) -> Routes:
    return cast("Routes", caller.part(ROUTES))


def _live(caller: Caller) -> Live:
    return cast("Live", boards_of(caller))


def _pause(caller: Caller) -> Pause:
    """Whether the render line, which a job was just put on, is paused."""
    return pause_of(_live(caller).studio.renders.state())


def _rows(held: Mapping[str, object], name: str) -> list[Row]:
    return cast("list[Row]", held[name])


def _says(row: Row, fields: Sequence[str]) -> JsonObject:
    """Those of ``fields`` that say something; a 0 does (no word was wrong)."""
    held = {name: row.get(name) for name in fields}
    return {n: v for n, v in held.items() if v is not None and v is not False and v not in ("", [])}


def _id_of(caller: Caller, said: object) -> str:
    return character_named(boards_of(caller), str(said))["id"]


def _take(take: Row, folder: Path) -> JsonObject:
    checks = cast("Row", take["checks"])
    return {**_says(take, TAKE), **_says(checks, HEARD), "file": str(folder / str(take["file"]))}


def _voice(row: Row) -> JsonObject | None:
    voice = cast("Row | None", row["voice"])
    if voice is None:
        return None
    samples = cast("Mapping[str, str]", voice["samples"])
    return {**_says(voice, ("speaker", "description")), "languages": sorted(samples)}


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
    place = _routes(caller).ask("GET", "/voices.json")
    folder = _live(caller).studio.folder
    only = _id_of(caller, args["character"]) if "character" in args else None
    names = {str(row["character_id"]): str(row["name"]) for row in _rows(place, "cast")}
    found = [line for line in _rows(place, "lines") if _fits(line, args, only)]
    limit, offset = cast("int", args.get("limit") or LINES), cast("int", args.get("offset") or 0)
    lines = [
        {
            **_says(line, LINE),
            "character": names[str(line["character_id"])],
            "takes": [_take(take, folder) for take in _rows(line, "takes")],
        }
        for line in found[offset : offset + limit]
    ]
    done: JsonObject = {
        "cast": [
            _cast_row(row, names)
            for row in _rows(place, "cast")
            if only is None or row["character_id"] == only
        ],
        "lines": lines,
        "total": len(found),
    }
    if only is not None:
        done["voices"] = [
            _take(take, folder)
            for take in _rows(place, "voices")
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
        raise _bad("design_voice", "describe a voice or name a speaker, not both")
    character = character_named(boards_of(caller), str(args["character"]))
    sent = {name: value for name, value in args.items() if name != "character"}
    asked = _routes(caller).ask("POST", "/voices/cast", {"character_id": character["id"], **sent})
    job = str(cast("Row", asked["render"])["id"])
    pause = _pause(caller)
    done: JsonObject = {"job_id": job, "character": character["name"], **pause}
    text = f"job {job} makes them; list_lines of {character['name']} has them"
    return Answer(done, text=text + paused_said(pause))


def write_lines(args: JsonObject, caller: Caller) -> Answer:
    lines = [dict(line) for line in cast("list[Row]", args.get("lines") or [])]
    remove = cast("list[str]", args.get("remove") or [])
    if not lines and not remove:
        raise _bad("write_lines", "give lines to write, or ids to remove")
    for line in lines:
        if "character" in line:
            line["character_id"] = _id_of(caller, line.pop("character"))
    wrote = _routes(caller).ask("POST", "/voices/lines", {"lines": lines, "remove": remove})
    done: JsonObject = {"lines": wrote["lines"], "removed": len(remove)}
    return Answer(done, text=f"{len(lines)} written, {len(remove)} removed")


def record_lines(args: JsonObject, caller: Caller) -> Answer:
    sent = {name: value for name, value in args.items() if name != "character"}
    if "character" in args:
        sent["character_id"] = _id_of(caller, args["character"])
    asked = _routes(caller).ask("POST", "/voices/record", sent)
    entry, left_out = cast("Row", asked["render"]), _rows(asked, "left_out")
    lines = cast("list[str]", cast("Row", entry["body"])["lines"])
    pause = _pause(caller)
    done: JsonObject = {"job_id": entry["id"], "lines": len(lines), "left_out": left_out, **pause}
    text = f"job {entry['id']} records {len(lines)} lines"
    if left_out:
        text += f"; {len(left_out)} left out, their characters cannot say them yet"
    return Answer(done, text=text + paused_said(pause))


def pick_takes(args: JsonObject, caller: Caller) -> Answer:
    if not any(args.values()):
        raise _bad("pick_takes", "name takes to pick, unpick, drop or undrop")
    marked = _rows(_routes(caller).ask("POST", "/voices/mark", args), "takes")
    takes: list[JsonObject] = [
        {
            "id": take["id"],
            **_says({"line": take["line_id"] or take["script_id"]}, ("line",)),
            "picked": take["picked"],
            "dropped": take["dropped"],
        }
        for take in marked
    ]
    return Answer({"takes": takes}, text=f"{len(takes)} takes changed")


def _bad(tool: str, why: str) -> Invalid:
    return Invalid("agent.bad_args", "{tool}: {why}", tool=tool, why=why)
