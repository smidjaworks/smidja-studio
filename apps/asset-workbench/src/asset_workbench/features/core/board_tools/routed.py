"""The agent-only tools that do what a route of the app already does (``mcp_only``;
docs/spec/agent-tools.md): the catalog read and written, the game exported, prompts and palettes
saved, a picture changed, files brought in, a board renamed.

Each asks the route itself (the part ``routes``, ``web/inside.Inside``), so its checks and refusals
are the page's. What is here is only the tool's words made the route's, names made ids, and the
answer cut to what an agent needs. Few and broad on purpose: every tool is read by an agent before
it starts, so a new thing to do joins the tool of its kind.
"""

from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, cast

from sprite_workbench.web.errors import Gone, Invalid, Refusal
from workbench_agent import JsonObject

from ....agent_tools import Answer, Caller
from ....uploads import MB
from ....web.wire import MAX_UPLOAD_BYTES
from .. import board_pictures
from .characters import character_named
from .outside import Keeper
from .sprites import SpriteMaker
from .workbench import KEEPS, ROUTES, SPRITES, VOICES, Live, boards_of

Row = Mapping[str, object]

# What is said of a picture's place in the plan, and its size.
ROOM = ("status", "priority", "w", "h", "tags")
# What save_catalog_entry writes beside that.
CREDIT = ("artist", "license", "notes")
# What read_catalog lists: the catalog's table, and what of each row an agent is told.
LISTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "areas": ("areas", ("id", "name", "kind", "notes")),
    "backgrounds": (
        "backgrounds",
        ("id", "name", "area_id", "type", "tileable", *ROOM, *CREDIT, "source"),
    ),
    "assets": (
        "assets",
        ("id", "name", "type_id", "slot_id", "usually", "layer", *ROOM, *CREDIT, "source"),
    ),
    "asset_types": ("asset_types", ("id", "name", "parent_id")),
    "slots": ("item_slots", ("id", "name", "layer", "drawn_only")),
    "anim_types": ("anim_types", ("id", "name", "category", "frames", "fps", "loops")),
    "ties": ("character_relations", ("id", "from_id", "to_id", "kind", "label", "mutual", "note")),
}
# The ids a row names other rows by, and the table each is a row of: their names are said beside.
NAMED = {
    "area_id": "areas",
    "type_id": "asset_types",
    "slot_id": "item_slots",
    "parent_id": "asset_types",
    "from_id": "characters",
    "to_id": "characters",
}
GAP = ("kind", "owner", "what", "direction", "status", "priority", "owner_id")
# The fields each kind of save_catalog_entry takes beside its name.
SHARED = ("status", "priority", "w", "h", "artist", "license", "notes", "picture")
FIELDS = {
    "area": ("type", "notes"),
    "background": ("area", "type", "tileable", *SHARED),
    "asset": ("type", *SHARED),
}
TABLES = {"area": "areas", "background": "backgrounds", "asset": "assets"}
CHARACTER = ("name", "role", "description", "notes", "artist", "license", "standing_height")
# A list of saved prompts says each one whole up to WHOLE rows, else its first CUT_AT characters; so
# do the catalog's lists with their notes.
WHOLE, CUT_AT = 5, 160


class Routes(Protocol):
    """The game's own routes (``web/inside.Inside``)."""

    def ask(
        self,
        method: str,
        route: str,
        body: Mapping[str, object] | None = None,
        **query: object,
    ) -> dict[str, object]: ...


def _routes(caller: Caller) -> Routes:
    return cast("Routes", caller.part(ROUTES))


def _bad(tool: str, why: str) -> Invalid:
    return Invalid("agent.bad_args", "{tool}: {why}", tool=tool, why=why)


def _rows(held: Mapping[str, object], table: str) -> list[Row]:
    return cast("list[Row]", held[table])


def _only(row: Row, fields: Sequence[str]) -> dict[str, object]:
    """``row``'s ``fields`` that say something."""
    return {name: row[name] for name in fields if row.get(name) not in (None, "", [])}


def _found(tool: str, rows: Sequence[Row], said: str, what: str) -> Row:
    """The row ``said`` names: by its id, else by its name in any case."""
    wanted = " ".join(said.split()).casefold()
    by_id = [row for row in rows if row["id"] == said]
    named = [row for row in rows if " ".join(str(row["name"]).split()).casefold() == wanted]
    if not by_id and not named:
        raise _bad(tool, f"the catalog has no {what} {said}; read_catalog names them")
    if not by_id and len(named) > 1:
        ids = ", ".join(str(row["id"]) for row in named)
        raise _bad(tool, f"several are called {said}; name one by its id: {ids}")
    return (by_id or named)[0]


def _check_picture(caller: Caller, picture: Mapping[str, object]) -> None:
    """Refuses a picture named by an id nothing has, or a render whose file is gone and that was
    not kept while it was there, before anything is changed."""
    live = cast("Live", boards_of(caller))
    if "library_id" in picture:
        live.gallery.require(str(picture["library_id"]))
        return
    render_id = str(picture["render_id"])
    file = Path(str(live.studio.generate.image(render_id)["file"]))
    if not file.is_file() and render_id not in board_pictures.kept_as(live.studio, live.gallery):
        raise Gone("render.file_gone", "that render's file is gone from the disk")


def _library_id(caller: Caller, picture: Mapping[str, object]) -> str:
    """The library entry of a picture named by ``library_id`` or ``render_id``; a render is kept
    on the way, as every place that links one keeps it."""
    if "library_id" in picture:
        return str(picture["library_id"])
    live, render_id = cast("Live", boards_of(caller)), str(picture["render_id"])
    live.studio.generate.image(render_id)
    answer = cast("Keeper", caller.part(KEEPS)).set_state(live.studio, [render_id], "kept")
    if answer.get("failed"):
        notes = cast("list[str]", answer["notes"])
        raise Invalid("library.save_failed", "; ".join(notes))
    return board_pictures.kept_as(live.studio, live.gallery)[render_id]


# ---- the catalog -----------------------------------------------------------------------------


def _named_rows(held: Mapping[str, object], what: str) -> list[dict[str, object]]:
    table, fields = LISTS[what]
    names = {
        key: {row["id"]: row.get("full_name") or row["name"] for row in _rows(held, of)}
        for key, of in NAMED.items()
        if key in fields
    }
    rows: list[dict[str, object]] = []
    for row in _rows(held, table):
        said = _only(row, fields)
        for key, called in names.items():
            if key in said:
                said[key.removesuffix("_id")] = called.get(said[key], "")
        if "source" in said:
            said["picture"] = _made_of(cast("Row", said.pop("source")))
        rows.append(said)
    return rows


def _made_of(source: Row) -> dict[str, object]:
    """What a background or an asset is made of: a kept picture by its ``library_id``, as
    save_catalog_entry takes it, or a frame set by its name."""
    return {"library_id" if source["kind"] == "library" else "frame_set": source["ref"]}


def _notes_cut(row: Row) -> dict[str, object]:
    """``row``, its notes cut to their start and said so."""
    notes = str(row.get("notes") or "")
    if len(notes) <= CUT_AT:
        return dict(row)
    said = f"{notes[:CUT_AT]}… (cut: {len(notes)} characters; narrow with q to read them whole)"
    return {**row, "notes": said}


def _gaps(args: JsonObject, caller: Caller) -> list[dict[str, object]]:
    scope = "project"
    if "character" in args:
        scope = f"character:{character_named(boards_of(caller), str(args['character']))['id']}"
    listed = _routes(caller).ask("GET", "/catalog/gaps.json", scope=scope)
    return [_only(row, GAP) for row in _rows(listed, "items")]


def _has_words(row: Row, words: Sequence[str]) -> bool:
    """Whether what ``row`` says, never the names of its fields, has every one of ``words``."""
    said = " ".join(str(value) for value in row.values()).casefold()
    return all(word in said for word in words)


def read_catalog(args: JsonObject, caller: Caller) -> Answer:
    what = str(args["what"])
    if what == "gaps":
        rows = _gaps(args, caller)
    else:
        rows = _named_rows(_routes(caller).ask("GET", "/catalog.json"), what)
    wanted = str(args.get("q") or "").casefold().split()
    fitting = [row for row in rows if _has_words(row, wanted)]
    shown = fitting[: cast("int", args.get("limit") or 100)]
    if len(shown) > WHOLE:
        shown = [_notes_cut(row) for row in shown]
    text = "\n".join(" · ".join(f"{k} {v}" for k, v in row.items()) for row in shown)
    more = f"\n{len(fitting) - len(shown)} more; narrow with q" if len(fitting) > len(shown) else ""
    return Answer(
        {"what": what, "rows": shown, "total": len(fitting)}, text=(text or f"no {what}") + more
    )


def _check_voice(caller: Caller, asked: Row) -> None:
    if VOICES not in caller.parts:
        raise Invalid(
            "agent.no_part",
            "{tool} needs {part}, which this caller cannot reach",
            tool="edit_character",
            part=VOICES,
        )
    if len(asked) != 1 or asked.get("back") is False:
        raise _bad("edit_character", "voice takes one of take, speaker and back")


def _change_voice(caller: Caller, character_id: str, asked: Row) -> Mapping[str, object]:
    """``edit_character``'s ``voice``: one of the voices made for it (``take``), a built-in
    ``speaker``, or the one it had before (``back``)."""
    if "back" in asked:
        return _routes(caller).ask("POST", "/voices/take-back", {"character_id": character_id})
    return _routes(caller).ask("POST", "/voices/choose", {"character_id": character_id, **asked})


def edit_character(args: JsonObject, caller: Caller) -> Answer:
    routes = _routes(caller)
    held = character_named(boards_of(caller), str(args["character"]))
    pictures = cast("list[Mapping[str, object]]", args.get("pictures") or [])
    fields = {name: args[name] for name in CHARACTER if name in args}
    voice = cast("Row | None", args.get("voice"))
    if not fields and not pictures and voice is None:
        raise _bad("edit_character", "say what to change, or the pictures to add")
    if "portrait" in args and cast("int", args["portrait"]) >= len(pictures):
        raise _bad("edit_character", "portrait is the place in pictures, from 0")
    for picture in pictures:
        _check_picture(caller, picture)
    if voice is not None:
        _check_voice(caller, voice)
    if fields:
        routes.ask("POST", "/catalog/characters/save", {"id": held["id"], **fields})
    changed = list(fields)
    if pictures:
        links = [{"kind": "library", "ref": _library_id(caller, each)} for each in pictures]
        sent = {"id": held["id"], "pictures": links, "portrait": args.get("portrait")}
        routes.ask("POST", "/catalog/characters/add-references", sent)
        changed += ["pictures"] + (["portrait"] if "portrait" in args else [])
    # Last: said again after a refusal, the rest comes to the same, and a voice given back would
    # not.
    chosen = None if voice is None else _change_voice(caller, held["id"], voice)
    name = str(args.get("name") or held["name"])
    text = ""
    done: JsonObject = {"character_id": held["id"], "character": name, "changed": changed}
    if chosen is not None:
        changed.append("voice")
        done |= {"stale": chosen["stale"], "to_record": chosen["to_record"]}
        text = f"; {chosen['stale']} lines went stale, {chosen['to_record']} to record"
    return Answer(done, text=f"{name}: changed {', '.join(changed)}{text}")


def _entry_fields(args: JsonObject, held: Mapping[str, object], caller: Caller) -> JsonObject:
    """save_catalog_entry's fields as the catalog's route takes them; one the kind has not is
    refused."""
    tool, kind = "save_catalog_entry", str(args["kind"])
    given = [name for name in args if name not in ("kind", "entry", "name")]
    if wrong := [name for name in given if name not in FIELDS[kind]]:
        raise _bad(tool, f"an entry of the kind {kind} has no {', '.join(wrong)}")
    sent: JsonObject = {name: args[name] for name in given if name not in ("area", "picture")}
    if "area" in args:
        sent["area_id"] = _found(tool, _rows(held, "areas"), str(args["area"]), "area")["id"]
    if "type" in args and kind == "area":
        sent["kind"] = sent.pop("type")
    if "type" in args and kind == "asset":
        named = str(sent.pop("type"))
        sent["type_id"] = _found(tool, _rows(held, "asset_types"), named, "asset type")["id"]
    if "picture" in args:
        picture = cast("Mapping[str, object]", args["picture"])
        sent["source"] = {"kind": "library", "ref": _library_id(caller, picture)}
    return sent


def save_catalog_entry(args: JsonObject, caller: Caller) -> Answer:
    tool, routes, kind = "save_catalog_entry", _routes(caller), str(args["kind"])
    held = routes.ask("GET", "/catalog.json")
    old = None
    if "entry" in args:
        old = _found(tool, _rows(held, TABLES[kind]), str(args["entry"]), kind)
    elif "name" not in args:
        raise _bad(tool, "a new entry needs a name; to change one, name it with entry")
    elif kind == "background" and "area" not in args:
        raise _bad(tool, "a new background needs its area")
    sent = _entry_fields(args, held, caller)
    if "name" in args:
        sent["name"] = args["name"]
    if old is not None:
        sent["id"] = old["id"]
    saved = routes.ask("POST", f"/catalog/{TABLES[kind]}/save", sent)
    name = str(args.get("name") or (old or {}).get("name"))
    done: JsonObject = {"kind": kind, "id": saved["id"], "name": name, "new": old is None}
    return Answer(done, text=f'{kind} {saved["id"]} "{name}" {"changed" if old else "made"}')


def take_back(args: JsonObject, caller: Caller) -> Answer:
    """A tie between two characters taken away, or an item taken from a character's slot."""
    tool, routes = "take_back", _routes(caller)
    boards = boards_of(caller)
    who = character_named(boards, str(args["character"]))
    if ("tied_to" in args) == ("slot" in args):
        raise _bad(tool, "name tied_to (a tie) or slot (an item), one of the two")
    held = routes.ask("GET", "/catalog.json")
    if "slot" in args:
        slot = _found(tool, _rows(held, "item_slots"), str(args["slot"]), "slot")
        row = next(c for c in _rows(held, "characters") if c["id"] == who["id"])
        if not any(each["slot_id"] == slot["id"] for each in _rows(row, "items")):
            raise _bad(tool, f"{who['name']} has nothing in {slot['name']}")
        sent = {"character_id": who["id"], "slot_id": slot["id"], "asset_id": None}
        routes.ask("POST", "/catalog/characters/items/save", sent)
        return Answer({"taken": 1}, text=f"{who['name']}: {slot['name']} is empty now")
    other = character_named(boards, str(args["tied_to"]))
    ends = {who["id"], other["id"]}
    ties = [
        tie
        for tie in _rows(held, "character_relations")
        if {tie["from_id"], tie["to_id"]} == ends and args.get("tie", tie["kind"]) == tie["kind"]
    ]
    if not ties:
        raise _bad(tool, f"no such tie between {who['name']} and {other['name']}")
    for tie in ties:
        routes.ask("POST", "/catalog/relations/remove", {"id": tie["id"]})
    kinds = ", ".join(str(tie["kind"]) for tie in ties)
    return Answer({"taken": len(ties)}, text=f"{who['name']} and {other['name']} untied ({kinds})")


PLANNED = ("animation_id", "id", "state", "frames", "size", "on", "exportable", "files", "note")
PLANNED_SOUND = ("id", "state", "on", "exportable", "words", "dialog", "note")


def _left_out(plan: Mapping[str, object], args: JsonObject) -> tuple[int, str]:
    """How many sheets the statuses asked for (``which``) leave out, and that in words."""
    counts, which = cast("Mapping[str, int]", plan["which_counts"]), args.get("which") or "approved"
    count = counts["all"] - counts[str(which)]
    if not count:
        return 0, ""
    wider = "`review` or `all`" if which == "approved" else "`all`"
    said = f"{count} more left out by status: the person approves a sheet in the catalog, "
    return count, said + f"or `which` {wider} takes them as they are"


def _planned_text(rows: Sequence[Row]) -> str:
    ticked = [row for row in rows if row.get("on")]
    lines = [
        f"{'+' if row.get('on') else '-'} {row['id']} (animation_id {row['animation_id']}) "
        f"{row.get('state', '')} {row.get('note', '')}".rstrip()
        for row in rows
    ]
    return "\n".join([f"{len(ticked)} of {len(rows)} sheets would be written", *lines])


def _ticked(rows: Sequence[dict[str, object]], only: Sequence[str]) -> list[dict[str, object]]:
    """The plan's ``rows`` with the ones a write of ``only`` packs ticked: the plan itself ticks
    what it would by itself, whatever is asked for. An id it has not is refused, or a write would
    leave that sheet out without a word."""
    if unknown := set(only) - {row["animation_id"] for row in rows}:
        named = ", ".join(sorted(unknown))
        why = f"the plan has no sheet {named}; `only` takes the animation_id of its sheets"
        raise _bad("export_game", why)
    return [{**row, "on": bool(row["exportable"]) and row["animation_id"] in only} for row in rows]


def _exported(done: Mapping[str, object], folder: str) -> tuple[JsonObject, str]:
    """What a write did, and that in words. One stopped by files changed there, or never the
    export's, wrote nothing and names them in ``refused``."""
    if done.get("stopped"):
        changed = [str(row["path"]) for row in _rows(done, "rows") if row["state"] == "changed"]
        why = (
            f"nothing written: not as an export left them: {', '.join(changed)}; "
            "ask the person, then say `conflicts`: keep or replace"
        )
        return {"wrote": False, "refused": changed, "why": why}, why
    said: JsonObject = {name: done.get(name) for name in ("written", "skipped", "manifest")}
    written = cast("list[object]", done["written"])
    return {"wrote": True, **said}, f"{len(written)} sheets written into {folder}"


def _planned_sounds(planned: Mapping[str, object], args: JsonObject) -> tuple[JsonObject, str]:
    """The plan's sounds and lines, those of ``only_sounds`` ticked when it is given, and that in
    words."""
    rows = [_only(row, PLANNED_SOUND) for row in _rows(planned, "rows")]
    if "only_sounds" in args:
        only = cast("list[str]", args["only_sounds"])
        if unknown := set(only) - {str(row["id"]) for row in rows}:
            named = ", ".join(sorted(unknown))
            why = f"the plan has no sound {named}; `only_sounds` takes the id of its sounds"
            raise _bad("export_game", why)
        rows = [{**row, "on": bool(row["exportable"]) and row["id"] in only} for row in rows]
    lines = [
        f"{'+' if row['on'] else '-'} {row['id']} {row['state']} {row.get('note', '')}".rstrip()
        for row in rows
    ]
    ticked = sum(1 for row in rows if row["on"])
    text = "\n".join([f"{ticked} of {len(rows)} sounds and lines would be written", *lines])
    waiting = cast("Mapping[str, int]", planned["to_pick"])
    if any(waiting.values()):
        said = f"{waiting['sounds']} sounds and {waiting['lines']} lines"
        text += f"\n{said} more wait for a take to be picked"
    return {"rows": rows, "to_pick": waiting}, text


def _with_sounds(
    plan: Mapping[str, object], wrote: Mapping[str, object] | None, args: JsonObject
) -> tuple[JsonObject, str]:
    """The answer's ``sounds`` and its words, of the ``plan`` or of what was written; nothing when
    they were not asked for."""
    planned = cast("Mapping[str, object] | None", plan["sounds"])
    if planned is None:
        return {}, ""
    said, text = _planned_sounds(planned, args)
    if wrote is None:
        return {"sounds": said}, f"\n{text}"
    if wrote.get("stopped"):
        return {"sounds": said}, ""
    done = cast("Mapping[str, object]", wrote["sounds"])
    said |= {name: done[name] for name in ("written", "skipped", "manifest")}
    count = len(cast("list[object]", done["written"]))
    return {"sounds": said}, f"\n{count} sounds and lines written"


def export_game(args: JsonObject, caller: Caller) -> Answer:
    """What an export would write; written only with ``write``."""
    routes = _routes(caller)
    sent = {name: value for name, value in args.items() if name != "write"}
    if "only_sounds" in sent:
        sent["sounds"] = True
    plan = routes.ask("POST", "/catalog/export/game/plan", sent)
    rows = [_only(row, PLANNED) for row in _rows(plan, "rows")]
    if "only" in args:
        rows = _ticked(rows, cast("list[str]", args["only"]))
    # Refuses an `only_sounds` the plan has not, so before anything is written.
    sounds, heard = _with_sounds(plan, None, args)
    done: JsonObject = {"wrote": False}
    text = _planned_text(rows)
    if args.get("write"):
        wrote = routes.ask("POST", "/catalog/export/game", sent)
        done, text = _exported(wrote, str(args["folder"]))
        sounds, heard = _with_sounds(plan, wrote, args)
    text += heard
    left_out, why = _left_out(plan, args)
    if left_out:
        text += f"\n{why}"
    return Answer({**done, "sheets": rows, "left_out": left_out, **sounds}, text=text)


# ---- prompts, palettes, boards ---------------------------------------------------------------


def list_saved(args: JsonObject, caller: Caller) -> Answer:
    routes, what = _routes(caller), str(args["what"])
    limit, offset = cast("int", args.get("limit") or 40), cast("int", args.get("offset") or 0)
    q = str(args.get("q") or "")
    if what == "prompts":
        held = routes.ask("GET", "/prompt-library.json", q=q, limit=limit, offset=offset)
        total = cast("int", held["total"])
        rows = [
            _only(row, ("id", "label", "prompt", "tags", "parent_id"))
            for row in _rows(held, "entries")
        ]
    else:
        words = q.casefold().split()
        every = [
            row
            for row in _rows(routes.ask("GET", "/palettes.json"), "palettes")
            if all(word in str(row["name"]).casefold() for word in words)
        ]
        total = len(every)
        rows = [_only(row, ("id", "name", "colours")) for row in every[offset : offset + limit]]
    lines = [
        f"{row['id']} {row.get('label') or row.get('name') or ''}: {_said(row, len(rows) <= WHOLE)}"
        for row in rows
    ]
    return Answer({"rows": rows, "total": total}, text="\n".join(lines) or f"no saved {what}")


def _said(row: Row, whole: bool) -> str:
    """A saved prompt's words, cut and said so unless ``whole``; a palette's colours."""
    if "prompt" in row:
        prompt = str(row["prompt"])
        if whole or len(prompt) <= CUT_AT:
            return prompt
        return f"{prompt[:CUT_AT]}… (cut: {len(prompt)} characters; narrow with q to read it whole)"
    return " ".join(str(c["hex"]) for c in _rows(row, "colours"))


def save_prompt(args: JsonObject, caller: Caller) -> Answer:
    routes = _routes(caller)
    prompt, tags = str(args["prompt"]), args.get("tags") or []
    if "parent_id" in args:  # refuses one there is not before anything is saved
        routes.ask("GET", "/prompt-library/versions", id=args["parent_id"])
    if "id" in args:
        changed: JsonObject = {
            "id": args["id"],
            "prompt": prompt,
            "label": args.get("label"),
            "add_tags": tags,
            "parent_id": args.get("parent_id"),
        }
        saved = routes.ask("POST", "/prompt-library/edit", changed)  # all of it, or nothing
        return Answer({"id": args["id"], "new": False}, text=f"prompt {saved['id']} changed")
    sent = {"prompt": prompt, "label": args.get("label") or "", "tags": tags}
    if "parent_id" in args:
        sent["parent_id"] = args["parent_id"]
    done = routes.ask("POST", "/prompt-library/add", {"prompts": [sent]})
    saved_id = cast("list[str | None]", done["ids"])[0]
    if saved_id is None:
        raise _bad("save_prompt", "the prompt is blank")
    new = bool(done["added"])
    text = f"prompt {saved_id} saved" if new else f"it was saved already, as {saved_id}"
    return Answer({"id": saved_id, "new": new}, text=text)


def save_palette(args: JsonObject, caller: Caller) -> Answer:
    saved = _routes(caller).ask("POST", "/palettes/save", args)
    text = f'palette {saved["id"]} "{saved["name"]}" saved'
    return Answer({"id": saved["id"], "name": saved["name"]}, text=text)


def rename_board(args: JsonObject, caller: Caller) -> Answer:
    board, name = str(args["board"]), str(args["name"])
    _routes(caller).ask("PATCH", f"/board/boards/{board}", {"name": name})
    return Answer({"board": board, "name": name}, text=f'board {board} is "{name}" now')


# ---- pictures and files ----------------------------------------------------------------------


def edit_picture(args: JsonObject, caller: Caller) -> Answer:
    """A picture turned, flipped or cropped, or its colours changed by a look."""
    tool, routes = "edit_picture", _routes(caller)
    if ("steps" in args) == ("look" in args):
        raise _bad(tool, "say the steps or the look, one of the two")
    if ("library_id" in args) == ("render_id" in args):
        raise _bad(tool, "name one picture: a library_id or a render_id")
    library_id = _library_id(caller, args)
    if "steps" in args:
        sent: JsonObject = {
            "library_id": library_id,
            "steps": args["steps"],
            "keep": args.get("keep", "new"),
        }
        made = routes.ask("POST", "/assets/picture/turn", sent)
    else:
        if args.get("keep") == "replace":
            raise _bad(tool, "a look always makes a new picture")
        look = cast("Mapping[str, object]", args["look"])
        table = look.get("table")
        if table is None:
            found = routes.ask("GET", "/recolour/picture/groups.json", library_id=library_id)
            table = found["table"]
        recolour: JsonObject = {
            "library_id": library_id,
            "name": look.get("name"),
            "groups": look["groups"],
            "table": table,
        }
        answer = routes.ask("POST", "/recolour/picture", recolour)
        made = cast("dict[str, object]", answer["picture"])
    done: JsonObject = {"library_id": made["id"], "label": made["label"], "from": library_id}
    return Answer(done, text=f'library {made["id"]} "{made["label"]}"')


def _picture_groups(caller: Caller, picture: Mapping[str, object]) -> Mapping[str, object]:
    """The colour groups of one picture; nothing is kept."""
    found = _routes(caller).ask(
        "GET",
        "/recolour/picture/groups.json",
        library_id=picture.get("library_id"),
        render_id=picture.get("render_id"),
    )
    return cast("Mapping[str, object]", found["table"])


def read_colour_groups(args: JsonObject, caller: Caller) -> Answer:
    """The colours of a frame set or a picture gathered by hue, for a look to name."""
    if sum(key in args for key in ("set", "library_id", "render_id")) != 1:
        raise _bad("read_colour_groups", "name one of set, library_id and render_id")
    if "set" in args:
        table = cast("SpriteMaker", caller.part(SPRITES)).colour_groups(str(args["set"]))
    else:
        table = _picture_groups(caller, args)
    groups = cast("list[Mapping[str, object]]", table["groups"])
    text = "\n".join(
        f"{group['id']} {group.get('tone', '')} {group['colour']}, {group['count']} px"
        for group in groups
    )
    return Answer({"table": dict(table)}, text=text)


def _brought(routes: Routes, path: str, tags: object, check: bool) -> dict[str, object]:
    """One file brought in, what became of it said by its path; one that cannot be is refused
    alone, so the others still come in."""
    file = Path(path)
    try:
        # The largest any file may be, a picture's limit; the route holds a sound to its own.
        if file.stat().st_size > MAX_UPLOAD_BYTES:
            why = f"it is over {MAX_UPLOAD_BYTES // MB} MB"
            return {"file": path, "outcome": "refused", "why": why}
        data = base64.b64encode(file.read_bytes()).decode("ascii")
    except OSError as error:
        why = error.strerror or type(error).__name__
        return {"file": path, "outcome": "refused", "why": why}
    sent: dict[str, object] = {"files": [{"name": file.name, "data": data}]}
    if not check:
        sent["tags"] = tags
    try:
        answer = routes.ask("POST", "/assets/import/check" if check else "/assets/import", sent)
    except Refusal as refused:
        return {"file": path, "outcome": "refused", "why": refused.message}
    (row,) = _rows(answer, "files")
    said: dict[str, object] = {"file": path, "outcome": row["outcome"]}
    if row.get("id"):
        said["library_id"] = row["id"]
    if row.get("error"):
        said["why"] = cast("Mapping[str, object]", row["error"])["message"]
    return said


def import_files(args: JsonObject, caller: Caller) -> Answer:
    routes, check = _routes(caller), bool(args.get("dry_run"))
    rows = [
        _brought(routes, path, args.get("tags") or [], check)
        for path in cast("list[str]", args["files"])
    ]
    text = "\n".join(
        f"{row['file']}: {row['outcome']}"
        + (f" as library {row['library_id']}" if "library_id" in row else "")
        + (f", {row['why']}" if "why" in row else "")
        for row in rows
    )
    refused = [row["file"] for row in rows if row["outcome"] == "refused"]
    done: JsonObject = {"files": rows, "kept": not check}
    return Answer({**done, "refused": refused} if refused else done, text=text)
