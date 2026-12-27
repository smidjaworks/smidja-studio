"""The sprite tools: what a model (an MCP agent, the board's chat) may do to make a sprite sheet
of the open game's frames (docs/spec/agent-tools.md), the chain the build pages and the sheet
recipes run: a frame set from a clip, pictures or a folder (``make_frame_set``), the sets read
(``list_frame_sets``), the frames picked (``pick_frames``) or named in the order they play
(``sequence_frames``), the background removed (``remove_background``), the strays cleaned
(``clean_frames``), each frame cut at its own place (``place_frames``), one size with the feet on
one line (``size_frames``), laid on a room's floor or wall (``warp_frames``), the sheet packed with its animation (``make_sheet``), and that animation
put into a catalog character's slot or taken out (``assign_animation``, ``unassign_animation``).

The pixel work is the frames area's (``features/frames/sprite_work.py``): the routes take it from
``web/deps`` and hand it in as the caller's part ``sprites`` (:class:`SpriteMaker`), so this area
never imports that one. The catalog's slot is written here, as the other catalog tools write it
(``board_animations.py`` over ``Live``).

Every take writes at once (a set's next version, a sheet, a slot), so a proposed turn (ask first,
or a line with the web) is not offered them, and a call is refused; listing only reads.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol, cast

from sprite_packer.json_list import on_another_computer
from sprite_workbench.web.errors import Invalid
from workbench_agent import JsonObject

from ....agent_tools import FILES, Answer, Caller
from ....sprite_args import (
    clean_knobs,
    crop_knobs,
    place_of,
    resize_knobs,
    size_of,
    warp_knobs,
)
from ..board_animations import AssignSent
from .characters import character_named
from .workbench import SPRITES, Live, Scratch, boards_of

# The tools a proposed turn is not offered: each writes at once.
WRITES = frozenset(
    {
        "make_frame_set",
        "pick_frames",
        "sequence_frames",
        "remove_background",
        "clean_frames",
        "place_frames",
        "size_frames",
        "warp_frames",
        "make_sheet",
        "assign_animation",
        "unassign_animation",
    }
)
# The sources a frame set is made from; exactly one is given.
SOURCES = ("render_id", "render_ids", "folder")


class SpriteMaker(Protocol):
    """The sprite work of the open game (``features/frames/sprite_work.SpriteAsks``): each answers
    what it made, in the tool's words."""

    def made_set(
        self,
        name: str,
        *,
        render_id: str | None,
        render_ids: Sequence[str],
        folder: str | None,
        start: float | None,
        end: float | None,
        max_frames: int | None,
    ) -> Mapping[str, object]: ...

    def sets(self, name: str | None) -> Sequence[Mapping[str, object]]: ...

    def pick(
        self, name: str, *, keep: int, way: str, loop: bool, indices: Sequence[int] | None
    ) -> Mapping[str, object]: ...

    def remove_background(self, name: str, key: Mapping[str, object]) -> Mapping[str, object]: ...

    def clean(self, name: str, knobs: Mapping[str, object]) -> Mapping[str, object]: ...

    def size(
        self, name: str, *, height: int | None, anchor: str, resample: str
    ) -> Mapping[str, object]: ...

    def resize(self, name: str, size: Mapping[str, object]) -> Mapping[str, object]: ...

    def crop(self, name: str, crop: Mapping[str, object]) -> Mapping[str, object]: ...

    def place(
        self, name: str, size: Sequence[int], at: Sequence[Sequence[int]]
    ) -> Mapping[str, object]: ...

    def warp(self, name: str, warp: Mapping[str, object]) -> Mapping[str, object]: ...

    def sequence(self, name: str, frames: str) -> Mapping[str, object]: ...

    def sheet(
        self, name: str, knobs: Mapping[str, object], animation: str, *, fps: int, loop: bool
    ) -> Mapping[str, object]: ...

    def frames_of(self, name: str, version: int | None) -> tuple[int, Sequence[Path]]: ...

    def copied(self, name: str, to: str, flip: str | None) -> Mapping[str, object]: ...

    def renamed(self, name: str, to: str) -> Mapping[str, object]: ...

    def recoloured(self, name: str, look: Mapping[str, object]) -> Mapping[str, object]: ...

    def colour_groups(self, name: str) -> Mapping[str, object]: ...

    def make_current(self, name: str, version: int) -> Mapping[str, object]: ...


def _maker(caller: Caller) -> SpriteMaker:
    return cast("SpriteMaker", caller.part(SPRITES))


def _live(caller: Caller) -> Live:
    """The live boards, for a tool that writes; refused in a turn that only proposes."""
    boards = boards_of(caller)
    if isinstance(boards, Scratch):
        raise Invalid(
            "sprites.ask_first",
            "sprite work is kept at once, and this turn only proposes; "
            "ask for it in a line without the web, with ask first off",
        )
    return boards


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _number(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _seconds(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _answer(made: Mapping[str, object], text: str) -> Answer:
    return Answer(dict(made), text=text)


# ---- a frame set -----------------------------------------------------------------------------


def _folder(args: JsonObject, caller: Caller) -> str | None:
    """The folder asked for, when it may be read: a folder on this computer, named by an agent."""
    folder = _text(args.get("folder"))
    if folder is None:
        return None
    if not caller.allows(FILES):
        raise Invalid(
            "agent.no_files",
            "files on this computer are not offered here; use a library_id or a render_id",
        )
    if on_another_computer(folder):
        raise Invalid(
            "agent.remote_file",
            "{path} is on another computer; a frame set is made of a folder on this one only",
            path=folder,
        )
    return folder


def make_frame_set(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    given = [key for key in SOURCES if args.get(key)]
    if len(given) != 1:
        raise Invalid(
            "sprites.choose_source", "give exactly one of render_id, render_ids and folder"
        )
    made = _maker(caller).made_set(
        _text(args.get("name")) or "sprite",
        render_id=_text(args.get("render_id")),
        render_ids=[str(one) for one in cast("list[object]", args.get("render_ids") or [])],
        folder=_folder(args, caller),
        start=_seconds(args.get("start")),
        end=_seconds(args.get("end")),
        max_frames=_number(args.get("max_frames")),
    )
    cut_off = ""
    if made.get("clip_frames"):
        part = "part asked for" if args.get("start") or args.get("end") else "clip"
        cut_off = (
            f": the first {made['frames']} of the {part}'s {made['clip_frames']}, cut off there by "
            "max_frames"
        )
    return _answer(
        made,
        f"made frame set {made['set']} of {made['frames']} frames from the {made['made_from']}"
        f"{cut_off}; pick_frames keeps the ones that stand out",
    )


def _set_line(row: Mapping[str, object]) -> str:
    sheets = cast("list[Mapping[str, object]]", row.get("sheets") or [])
    said = (
        f"{row['name']}: {row['frames']} frames, version {row['version']} "
        f"of {len(cast('list[object]', row.get('versions') or []))}"
    )
    for sheet in sheets:
        names = ", ".join(cast("list[str]", sheet.get("animations") or [])) or "no animations"
        said += f"; sheet {sheet['name']} ({names}"
        said += f", library {sheet['library_id']})" if sheet.get("library_id") else ")"
    return said


def list_frame_sets(args: JsonObject, caller: Caller) -> Answer:
    rows = list(_maker(caller).sets(_text(args.get("set"))))
    text = "\n".join(_set_line(row) for row in rows)
    return Answer({"sets": [dict(row) for row in rows]}, text=text or "the game has no frame sets")


# ---- the takes -------------------------------------------------------------------------------


def _set(args: JsonObject) -> str:
    return str(args["set"])


def pick_frames(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    indices = args.get("indices")
    made = _maker(caller).pick(
        _set(args),
        keep=_number(args.get("keep")) or 12,
        way=_text(args.get("way")) or "spread",
        loop=bool(args.get("loop")),
        indices=[int(cast("int", one)) for one in cast("list[object]", indices)]
        if isinstance(indices, list)
        else None,
    )
    return _answer(
        made,
        f"kept {made['frames']} frames of {made['set']} as version {made['version']}; "
        "remove_background cuts them out",
    )


def sequence_frames(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    made = _maker(caller).sequence(_set(args), str(args["frames"]))
    return _answer(
        made,
        f"{made['set']} plays {made['frames']} frames in the order given, as version "
        f"{made['version']}; remove_background cuts them out",
    )


def remove_background(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    key: dict[str, object] = {"method": _text(args.get("method")) or "smooth"}
    for knob in (
        *("tolerance", "color", "everywhere", "one_color"),
        *("sample_from", "halo_width", "halo_tolerance"),
    ):
        if args.get(knob) is not None:
            key[knob] = args[knob]
    made = _maker(caller).remove_background(_set(args), key)
    return _answer(
        made,
        f"removed the background of {made['frames']} frames of {made['set']} "
        f"as version {made['version']}; clean_frames takes out what it left"
        + (f", with background {made['color']}" if made.get("color") else ""),
    )


def clean_frames(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    made = _maker(caller).clean(_set(args), clean_knobs(args))
    strays = _number(made.get("strays")) or 0
    text = (
        f"took {strays} strays out of {made['set']} as version {made['version']}"
        if strays
        else f"{made['set']} has no strays; it stays at version {made['version']}"
    )
    return _answer(made, text + "; size_frames brings it to one size")


def place_frames(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    at = [place_of(place) for place in cast("list[object]", args["at"])]
    made = _maker(caller).place(_set(args), size_of(args["size"]), at)
    return _answer(
        made,
        f"cut the {made['frames']} frames of {made['set']} to {_dims(made)}, "
        f"{'all at one place' if len(at) == 1 else 'each at its own place'}, as version "
        f"{made['version']}; size_frames brings them to the size the game wants",
    )


def _dims(made: Mapping[str, object]) -> str:
    return "x".join(str(side) for side in cast("list[int]", made.get("cell") or []))


def _one_size(args: JsonObject, caller: Caller) -> Answer:
    """``size_frames`` with ``to`` or ``crop``: the set resized or cut as one, no figure measured."""
    maker = _maker(caller)
    if args.get("to"):
        made, did = maker.resize(_set(args), resize_knobs(args)), "brought"
    else:
        made, did = maker.crop(_set(args), crop_knobs(args)), "cut"
    return _answer(
        made,
        f"{did} the {made['frames']} frames of {made['set']} to {_dims(made)}, as version "
        f"{made['version']}; make_sheet packs it",
    )


def size_frames(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    ways = [way for way in ("height", "to", "crop") if args.get(way) is not None]
    if len(ways) > 1:
        raise Invalid(
            "sprites.choose_size",
            "give one of height, to and crop, not {given}",
            given=", ".join(ways),
        )
    if ways and ways != ["height"]:
        return _one_size(args, caller)
    made = _maker(caller).size(
        _set(args),
        height=_number(args.get("height")),
        anchor=_text(args.get("anchor")) or "feet",
        resample=_text(args.get("resample")) or "nearest",
    )
    cell = cast("list[int]", made.get("cell") or [])
    on = f" on {cell[0]}x{cell[1]} frames" if len(cell) == 2 else ""
    return _answer(
        made,
        f"every frame of {made['set']} is {made['height']} px tall{on}, feet on one line, "
        f"as version {made['version']}; make_sheet packs it",
    )


def warp_frames(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    made = _maker(caller).warp(_set(args), warp_knobs(args))
    if args.get("floor"):
        did = f"laid on the floor over {args['floor']} tiles"
    elif args.get("wall"):
        did = f"hung on the {args['wall']} wall, {args.get('wide')} tiles wide"
    else:
        did = "pulled to four corners" if args.get("corners") else "made flat"
    return _answer(
        made,
        f"the {made['frames']} frames of {made['set']} are {did}, {_dims(made)}, as version "
        f"{made['version']}; make_sheet packs it",
    )


def make_sheet(args: JsonObject, caller: Caller) -> Answer:
    _live(caller)
    knobs: dict[str, object] = {
        "mode": _text(args.get("mode")) or "grid",
        "padding": _number(args.get("padding")) or 0,
        "trim": bool(args.get("trim")),
    }
    if _number(args.get("columns")):
        knobs["columns"] = args["columns"]
    made = _maker(caller).sheet(
        _set(args),
        knobs,
        _text(args.get("animation")) or "walk",
        fps=_number(args.get("fps")) or 8,
        loop=args.get("loop", True) is not False,
    )
    entry = made.get("library_id")
    return _answer(
        made,
        f"packed {made['set']} into a sheet with the animation {made['animation']} "
        f"({made['frames']} frames at {made['fps']} fps)"
        + (f", kept as library {entry}; assign_animation puts it in the catalog" if entry else ""),
    )


# ---- the catalog's slot ----------------------------------------------------------------------


def assign_animation(args: JsonObject, caller: Caller) -> Answer:
    live = _live(caller)
    character = character_named(live, str(args["character"]))
    sent: dict[str, object] = {
        "library_id": str(args["library_id"]),
        "character_id": character["id"],
        "anim_type": str(args["anim_type"]),
    }
    for key in ("animation", "directions", "replace", "create"):
        if args.get(key) is not None:
            sent[key] = args[key]
    made = live.assign_animation(cast(AssignSent, sent))
    created = " (made now)" if made["created_type"] else ""
    return Answer(
        {**dict(made), "character": character["name"]},
        text=f"{character['name']}'s {made['anim_type']}{created} is "
        + (f"the sheet's {made['animation']}" if made["animation"] else "the animation")
        + f" of library {made['library_id']}, in {len(made['slots'])} slot(s)",
    )


def unassign_animation(args: JsonObject, caller: Caller) -> Answer:
    live = _live(caller)
    character = character_named(live, str(args["character"]))
    directions = [str(one) for one in cast("list[object]", args.get("directions") or [])]
    made = live.unassign_animation(character["id"], str(args["anim_type"]), directions)
    return Answer(
        {**dict(made), "character": character["name"]},
        text=f"took {len(made['removed'])} slot(s) of {character['name']}'s "
        f"{made['anim_type']} out of the catalog",
    )
