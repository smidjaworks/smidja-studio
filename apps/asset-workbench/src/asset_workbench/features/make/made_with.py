"""What a render was asked with, kept on it so it can be asked again (assets canvas 2026-12-16, 4).

Every render holds its ``made_with`` inside its ``params`` (``params.made_with``), where a sweep's
cell already is, so its assets row and the library entry it is kept as carry it without a column
of their own. It is the request, not its result: the pipeline by its ref, the pictures by node,
the knobs that were changed, and which dialog asked (``maker``). The words and the seed are the
render's own ``prompt``, ``lyrics`` and ``seed``, and are not said twice.

A render from before this was kept has none: :func:`made_with_of` answers what its entry still
says (the pipeline's file name, the picture it was edited from) and that it was not recorded.
Pure: dicts in, dicts out.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Literal, Required, TypedDict, cast, get_args

from .backdrop import still_asked

# The place or dialog that asked: generate, edit with a pipeline (a render, or frames of a set), a
# variant, change view, make moves, the catalog's missing directions, a character's variation.
Maker = Literal["generate", "edit", "frames", "variant", "view", "moves", "directions", "variation"]
# The makers an edit's body may name (``EditBody.maker``).
EditMaker = Literal["edit", "frames", "variant", "view", "moves", "directions", "variation"]

VERSION = 1


class MadeWith(TypedDict, total=False):
    """One render's request. A key it was not asked with is left out."""

    v: Required[int]
    maker: Required[Maker]
    workflow: Required[str]
    # The picture an edit works on: a held render, or a kept ``ref:`` (a frame's copy).
    picture: str
    # The frame it was, when the edit was of a set.
    set: str
    frame: int
    # A generate render's pictures, by Load Image node.
    sources: dict[str, str]
    # What each Load Image node of an edit got, as ``EditBody.slots`` says it.
    slots: dict[str, str]
    # Like 768x768, or ``source`` for the picture's own.
    size: str
    max_side: int
    node_map: dict[str, str]
    overrides: dict[str, dict[str, object]]
    # How many of its picture's colours an edit was moved to.
    snap: int
    # The colours a generate render was moved to.
    snap_to: list[str]
    skip_enhancer: bool
    # The background it was asked for (a name or a hex); a generate render's prompt says it too.
    backdrop: str
    # The whole prompt its pipeline wrote from the words before the render: what was sent.
    written: str
    canvas: dict[str, object]


class MadeAnswer(TypedDict):
    """``GET /generate/made-with``: what made a picture, as far as it is known."""

    # Whether the render kept what it was asked with; otherwise ``made_with`` is only what its
    # entry still says, and is None for a picture no pipeline made.
    recorded: bool
    made_with: MadeWith | None
    prompt: str
    lyrics: str | None
    seed: int | None
    # The pictures it was made from that the open project no longer holds.
    missing: list[str]


# What of an edit's body is kept as it was sent.
_EDIT_KEYS = ("slots", "size", "max_side", "overrides", "snap", "canvas", "written", "backdrop")
# Words an edit is tagged with that say which dialog made it, for one from before it was kept.
_TAGGED: dict[str, Maker] = {"rotate": "view", "moves": "moves", "variation": "variation"}


def _edit_maker(edit: Mapping[str, object]) -> Maker:
    if edit.get("variant"):
        return "variant"
    return "frames" if edit.get("set") is not None else "edit"


def generated(plan: Mapping[str, object], sources: Mapping[str, str]) -> MadeWith:
    """A generate render's: ``plan`` is how its run renders, ``sources`` its own prompt's pictures."""
    kept = {
        "size": plan.get("size"),
        "node_map": plan.get("node_map"),
        "overrides": plan.get("overrides"),
        "sources": dict(sources),
        "snap_to": plan.get("snap"),
        "backdrop": plan.get("backdrop"),
    }
    return _whole("generate", plan.get("workflow"), kept)


def edited(body: Mapping[str, object], picture: str, edit: Mapping[str, object]) -> MadeWith:
    """An edit's: ``body`` is the request, ``picture`` the one this render edits, and ``edit``
    what the render keeps of it (which frame, whether it is a variant)."""
    named = body.get("maker")
    maker = cast("Maker", named) if named in get_args(EditMaker) else _edit_maker(edit)
    kept = {
        "picture": picture,
        "set": edit.get("set"),
        "frame": edit.get("frame"),
        **{key: body.get(key) for key in _EDIT_KEYS},
        "skip_enhancer": body.get("skip_enhancer") or None,
    }
    return _whole(maker, body.get("workflow"), kept)


def _whole(maker: Maker, workflow: object, kept: Mapping[str, object]) -> MadeWith:
    said = {key: value for key, value in kept.items() if value is not None and value != {}}
    return cast("MadeWith", {"v": VERSION, "maker": maker, "workflow": str(workflow or ""), **said})


def made_with_of(
    entry: Mapping[str, object],
    is_held: Callable[[str], bool],
    held: Mapping[str, object] | None = None,
) -> MadeAnswer:
    """What made ``entry`` (a held render, or a library entry), and which of its pictures
    ``is_held`` says are gone. ``held`` is the render of the open project it is: a kept copy from
    before ``made_with`` was kept lost what the render still says (the picture an edit or a clip
    was made from), so that is asked of the render."""
    kept = _recorded(entry) or (_recorded(held) if held else None)
    made = kept or _guessed(held or entry)
    seed, lyrics = entry.get("seed"), entry.get("lyrics")
    return {
        "recorded": kept is not None,
        "made_with": made,
        "prompt": str(entry.get("prompt") or ""),
        "lyrics": lyrics if isinstance(lyrics, str) else None,
        "seed": seed if isinstance(seed, int) else None,
        "missing": [one for one in _pictures(made) if not is_held(one)] if made else [],
    }


def written_of(entry: Mapping[str, object]) -> str:
    """The whole prompt ``entry``'s pipeline wrote from its words before it rendered; empty when
    the words went as typed, or were rewritten while it rendered."""
    made = _recorded(entry)
    return str(made.get("written") or "") if made else ""


def backdrop_of(entry: Mapping[str, object]) -> str | None:
    """The background ``entry`` was asked for; None when none was, or when its own words name one
    (then nothing was added to them)."""
    made = _recorded(entry)
    return still_asked([str(entry.get("prompt") or "")], made.get("backdrop")) if made else None


def _params(entry: Mapping[str, object]) -> Mapping[str, object]:
    params = entry.get("params")
    return cast("Mapping[str, object]", params) if isinstance(params, dict) else {}


def _recorded(entry: Mapping[str, object]) -> MadeWith | None:
    kept = _params(entry).get("made_with")
    return cast("MadeWith", cast("object", kept)) if isinstance(kept, dict) else None


def _guessed(entry: Mapping[str, object]) -> MadeWith | None:
    """What an entry without ``made_with`` still says; None when no pipeline made it (a file from
    disk, a recoloured or turned copy)."""
    workflow = _params(entry).get("workflow")
    if not workflow or entry.get("imported"):
        return None
    found = entry.get("edit")
    if not isinstance(found, dict):
        return _whole("generate", workflow, {})
    edit = cast("Mapping[str, object]", found)
    tags = entry.get("tags")
    words = cast("list[object]", tags) if isinstance(tags, list) else []
    found_by: list[Maker] = [
        _TAGGED[word] for word in words if isinstance(word, str) and word in _TAGGED
    ]
    maker = found_by[0] if found_by else _edit_maker(edit)
    kept = {"picture": edit.get("image"), "set": edit.get("set"), "frame": edit.get("frame")}
    return _whole(maker, workflow, kept)


def _pictures(made: MadeWith) -> list[str]:
    """The pictures it was made from, each once: the one edited, then the others by node."""
    slots = [pick for pick in made.get("slots", {}).values() if pick not in ("picture", "none")]
    named = [made.get("picture"), *made.get("sources", {}).values(), *slots]
    return list(dict.fromkeys(one for one in named if one))
