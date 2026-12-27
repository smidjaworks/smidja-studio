"""Export game assets: the catalog's finished animations, packed and written into the game's folder.

An animation of a character (or an asset) that links to a frame set is a *sheet* once the set is
packed: one png with a json atlas beside it, the pivots and boxes set in edit under each frame's
``data``, and -- for Godot or Unity -- the file that engine loads. This plans which sheets would be
written and writes them, under one id the game loads by (``knight/walk_down``), and keeps an
``assets.json`` of them. A sheet is held back, and shown as such, when its frames' height drifts
from the character's (a set never normalised; only a type that loops is held to it, as in the
line-up: an attack or a death is meant to stand taller or shorter), when the animation it names is
not on its sheet any more, or when its set, or the version of it that is meant, is gone; one that
still has frames to pack can still be ticked.

The frames packed, counted and measured, with the pivots and boxes beside them, are one version of
the set (``_frames_folder``): the one the slot's sheet was packed from when the slot names one of
its animations, since that is what plays; else the one the link names; else the set's current one.

The game's folder is a ``workbench_export.GameFolder``: a ledger (``.workbench.json`` at its root)
records what was written, so each sheet's files are planned as new, an update of what was written
last, or changed in the game since (or never written by the workbench). A changed file stops the
export (``conflicts`` ask), is left (keep) or is written over (replace); a sheet whose bytes are the
same is not written again, so the engine does not import it again. The sheets are packed into a
temporary folder first, under their own names, so the atlas and the engine's file come out as they
would beside the game's copy.

A slot that names one of its sheet's animations (``walk`` on ``fox.png``) exports that animation:
its frames, in its order, at its own milliseconds and loop, read from the sheet's atlas in the
library. A slot from before sheets named animations plays every frame at the slot's fps. One whose
animation, or a frame of it, is not found is held back and says so: ticked all the same, it is
written with every frame.

A character's variations (``variant_of``) go under the base's name, each in a folder of its own
(``{variation}``: its own name, the base's ``variation_label`` or ``base`` for the base itself;
empty, and no folder, for a character with no variations). With ``variations`` ``base_only`` only
the bases are written. A variation's own animations are written as its own; the ones it follows
are the base's, written again under its folder with ``write_followed``, else only named in the
manifest; the ones it does not need are not written.

Nothing outside the game folder is written: an id is made of ``a-z 0-9 _ -`` parts, so a pattern
cannot climb out of it, and the target holds back a path that would.
"""

from __future__ import annotations

import json
import re
import tempfile
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping
from functools import cache
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast

from export_model import whole_sheet
from sprite_workbench import anchors
from sprite_workbench.pack import PackStage, marked
from sprite_workbench.size import DEFAULT_FLAG
from sprite_workbench.web.errors import Invalid, Missing
from workbench_core.jsonstore import read_json
from workbench_export import (
    FileSet,
    GameFolder,
    Wrote,
    make_id,
    slug,
)
from workbench_export.target import Row
from workbench_fs import current

from .... import frameset
from ....catalog import coverage, family
from ....catalog.repository.items import ItemRow
from ....catalog.repository.mapper import LinkRow
from ....catalog.rows import AnimationRow, AnimTypeRow, CharacterRow, Snapshot, find_character
from ....frameset import ListedSet
from ....services import picture_file, sheets
from ....services.registry import Registry
from ....sources import same_path
from ..catalog_assign import fps_of
from ..catalog_links import linked_set, version_folder
from ..character_sizes import measures
from . import check_conflicts, game_root, marks
from .engines import ENGINES, PLAIN, sheet_engines, sheet_suffixes

# The tokens a sheet's id is made of (the export's id pattern, settings in its dialog). A
# variation's sheets go in a folder of their own under the character's; a character with no
# variations has an empty {variation}, and the empty part goes (``knight/walk_down``).
TOKENS = ("character", "variation", "animation", "direction")
DEFAULT_PATTERN = "{character}/{variation}/{animation}_{direction}"

# Which statuses a sheet must have reached, by the dialog's "which".
WHICH = {
    "approved": ("approved",),
    "review": ("approved", "needs_review"),
    "all": ("approved", "needs_review", "in_progress", "planned", "missing"),
}
MANIFEST = "assets.json"
# Which characters an export writes: each base and each of its variations, or the bases alone.
VARIATIONS = ("each", "base_only")
_STATE = {
    "approved": "approved",
    "needs_review": "to review",
    "in_progress": "in progress",
    "planned": "planned",
    "missing": "missing",
}


class ExportSent(TypedDict, total=False):
    """The export dialog's options as sent (the route's body, less ``only``)."""

    engine: str
    folder: str
    pattern: str
    which: str
    variations: str
    write_followed: bool
    frame_data: bool
    manifest: bool
    hold_drift: bool
    conflicts: str | None
    replace: bool


class Options(TypedDict):
    """The options checked, each with its default."""

    engine: str
    which: str
    variations: str
    write_followed: bool
    pattern: str
    folder: str
    frame_data: bool
    manifest: bool
    hold_drift: bool
    conflicts: str


class Place(TypedDict):
    """A character's place in its family (``families``): a base's ``followers``, a variation's
    ``base_id``, ``follows`` and ``not_needed``."""

    character: str
    variation: str
    is_variation: bool
    portrait: LinkRow | None
    followers: NotRequired[dict[str, list[str]]]
    base_id: NotRequired[str]
    follows: NotRequired[list[str]]
    not_needed: NotRequired[list[str]]


class Played(TypedDict):
    """A slot's named animation on its sheet, its frames as file stems; ``folder`` when they are
    another set's that joined the sheet."""

    name: str
    folder: NotRequired[str]
    stems: list[str]
    durations: list[int]
    loop: int


class Unplayable(TypedDict):
    """A named animation this export cannot pack: a flip, or one playing several sets' frames."""

    name: str
    flip_of: NotRequired[object]
    mixed: NotRequired[bool]


class PathState(TypedDict):
    path: str
    state: str
    recorded: bool


class Follower(TypedDict):
    variation: str
    portrait: str | None


class Said(TypedDict):
    """What a row's ``state`` and ``note`` say, for the page to put in its own words: a stable
    key each (a slot's status, or why the row is held back or warned of) and the values their
    English is built from."""

    state: str
    note: NotRequired[str]
    params: dict[str, str | int]


class ExportRow(TypedDict):
    """One sheet of a plan: its id and files, how it is said, whether it is ticked and why not."""

    animation_id: str
    id: str
    owner: str
    character: str
    variation: str | None
    is_variation: bool
    portrait: str | None
    follows: bool
    animation: str
    direction: str
    files: list[str]
    size: str
    frames: int
    state: str
    tone: str
    on: bool
    exportable: bool
    drift: int
    folder: str | None
    fps: int
    loop: bool
    sheet_animation: NotRequired[Played]
    frames_played: NotRequired[int]
    cell: NotRequired[list[int]]
    note: NotRequired[str]
    said: Said
    paths: NotRequired[list[PathState]]
    write: NotRequired[str]
    followed_by: NotRequired[list[Follower]]


class WhichCounts(TypedDict):
    """How many sheets each ``which`` would list, the other options as sent."""

    approved: int
    review: int
    all: int


class Planned(TypedDict):
    rows: list[ExportRow]
    manifest: str
    engine: str
    counts: dict[str, int]
    which_counts: WhichCounts


class Skipped(TypedDict):
    id: str
    why: str


class WrittenSheet(TypedDict):
    id: str
    files: list[str]


class Exported(TypedDict):
    rows: list[Row]
    counts: dict[str, int]
    stopped: bool
    written: list[WrittenSheet]
    skipped: list[Skipped]
    manifest: str | None


def _options(body: ExportSent) -> Options:
    engine = body.get("engine") or "godot"
    if engine not in sheet_engines():
        raise Invalid(
            "export.engine_unknown",
            "engine must be one of {allowed}",
            allowed=", ".join(sheet_engines()),
        )
    which = body.get("which") or "approved"
    if which not in WHICH:
        raise Invalid(
            "export.which_unknown", "which must be one of {allowed}", allowed=", ".join(WHICH)
        )
    variations = body.get("variations") or "each"
    if variations not in VARIATIONS:
        raise Invalid(
            "export.variations_unknown",
            "variations must be one of {allowed}",
            allowed=", ".join(VARIATIONS),
        )
    return {
        "engine": engine,
        "which": which,
        "variations": variations,
        "write_followed": body.get("write_followed") is True,
        "pattern": (body.get("pattern") or DEFAULT_PATTERN).strip(),
        "folder": (body.get("folder") or "").strip(),
        "frame_data": body.get("frame_data", True) is not False,
        "manifest": body.get("manifest", True) is not False,
        "hold_drift": body.get("hold_drift", True) is not False,
        "conflicts": _conflicts(body),
    }


def _check_pattern(pattern: str) -> None:
    """Refuse an id pattern that names an unknown token, names none (every sheet would share one
    id) or fills to nothing: what ``make_id`` raises a ValueError for, said with a code."""
    allowed = ", ".join("{" + t + "}" for t in TOKENS)
    used = re.findall(r"\{(\w*)\}", pattern)
    unknown = [t for t in used if t not in TOKENS]
    if unknown:
        raise Invalid(
            "export.pattern_token_unknown",
            "id pattern has no {token}; use {allowed}",
            token="{" + unknown[0] + "}",
            allowed=allowed,
        )
    if not used:
        raise Invalid(
            "export.pattern_no_token", "id pattern needs at least one of {allowed}", allowed=allowed
        )
    try:
        make_id(pattern, dict.fromkeys(TOKENS, "a"))
    except ValueError as exc:
        raise Invalid("export.pattern_empty", "id pattern gives an empty id") from exc


def _conflicts(body: ExportSent) -> str:
    """What to do with a file changed in the game; ``replace: true`` from before conflicts means replace."""
    return check_conflicts(body.get("conflicts") or ("replace" if body.get("replace") else "ask"))


# How bad a file's state is for its row: the row says its worst file's.
_WORST = ("new", "unchanged", "update", "changed")


AtlasOf = Callable[[str], Mapping[str, object] | None]


def _read_once(atlas_of: AtlasOf | None) -> AtlasOf | None:
    """``atlas_of`` with each sheet's atlas read once a plan, however many slots name it."""
    return None if atlas_of is None else cache(atlas_of)


def _files_of(row: ExportRow) -> list[str]:
    return [f"{row['id']}{ext}" for ext in row["files"]]


def _target(folder: str) -> GameFolder | None:
    """The game's folder to plan against, when it is there."""
    chosen = current().typed(folder)
    return GameFolder(chosen) if folder and chosen.is_dir() else None


def _frames(folder: Path) -> list[Path]:
    try:
        return frameset.image_files(folder)
    except OSError:
        return []


def _drift(folder: Path, reference: int | None) -> tuple[int, int]:
    """How far the character's height strays inside a set: (percent of the reference, the reference px).

    The reference is the character's standing height, or the set's own median when it has none."""
    heights = [m.height for m in measures(folder) if m.height]
    if not heights:
        return 0, reference or 0
    ordered = sorted(heights)
    middle = (
        ordered[len(ordered) // 2]
        if len(ordered) % 2
        else round((ordered[len(ordered) // 2 - 1] + ordered[len(ordered) // 2]) / 2)
    )
    target = reference or middle
    worst = max(abs(h - target) for h in heights)
    return round(worst * 100 / target) if target else 0, target


Owner = CharacterRow | ItemRow


def _owner(snapshot: Snapshot, animation: AnimationRow) -> tuple[str, Owner | None]:
    character_id = animation.get("character_id")
    found: Owner | None
    if character_id:
        found = find_character(snapshot, character_id)
    else:
        found = next((a for a in snapshot["assets"] if a["id"] == animation.get("asset_id")), None)
    return (found["name"] if found else ""), found


def _own_label(variation: CharacterRow, base: CharacterRow) -> str:
    """A variation's name in its family: its own, without a "<base> · " it was named with."""
    return variation["name"].removeprefix(base["name"] + family.SEPARATOR)


def families(snapshot: Snapshot) -> dict[str, Place]:
    """Each character's place in its family, by id: ``character`` (the base's name, what the id
    starts with), ``variation`` (its folder's name; empty for a character with no variations),
    ``is_variation``, ``portrait``, and for a variation ``base_id``, ``follows`` (the types it
    follows) and ``not_needed`` (the types it does not need); for a base ``followers`` (the
    variations following each type, by type)."""
    characters = {c["id"]: c for c in snapshot["characters"]}
    templates = {t["id"]: t for t in snapshot["templates"]}
    own: dict[str, set[str]] = defaultdict(set)
    for animation in snapshot["animations"]:
        if character_id := animation.get("character_id"):
            own[character_id].add(animation["anim_type_id"])
    kin: dict[str, list[CharacterRow]] = defaultdict(list)
    for character in characters.values():
        kin[family.base_of(character, characters) or ""].append(character)
    followers: dict[str, dict[str, list[str]]] = {}
    found: dict[str, Place] = {
        base["id"]: {
            "character": base["name"],
            "variation": family.label_of(base) if kin.get(base["id"]) else "",
            "is_variation": False,
            "portrait": base.get("portrait"),
            "followers": followers.setdefault(base["id"], defaultdict(list)),
        }
        for base in kin.pop("", [])
    }
    for base_id, variations in kin.items():
        if base_id not in found:
            continue  # a variation of a variation, from before they were refused
        base = characters[base_id]
        base_required = coverage.required_types(base, templates)
        for variation in variations:
            required = coverage.required_of(variation, base, templates)
            follows = sorted(required & base_required - own[variation["id"]])
            found[variation["id"]] = {
                "character": base["name"],
                "variation": _own_label(variation, base),
                "is_variation": True,
                "portrait": variation.get("portrait"),
                "base_id": base_id,
                "follows": follows,
                "not_needed": sorted(base_required - required),
            }
            for type_id in follows:
                followers[base_id][type_id].append(variation["id"])
    return found


def _joined_parts(atlas: dict, name: str) -> dict | None:
    """An animation kept in parts (``name_start``, ``name_loop``, ``name_end``: a run until the
    game says), played once through as one; None when the atlas has no parts of ``name``."""
    order = {"start": 0, "loop": 1, "end": 2}
    parts = sorted(
        (a for a in atlas.get("animations") or [] if a.get("part_of") == name),
        key=lambda a: order.get(a.get("part"), 3),
    )
    if not parts:
        return None
    return {
        "name": name,
        "frames": [i for part in parts for i in part.get("frames") or []],
        "durations": [ms for part in parts for ms in part.get("durations") or []],
        "loop": 0,
    }


def _sheet_animation(animation: AnimationRow, atlas_of) -> Played | Unplayable | None:
    """The slot's named animation on its sheet, with the frames it plays as file stems; None for
    a slot that names none, or whose sheet no longer carries it. On a sheet other sets joined
    (canvas C2), an animation of one of them names that set's ``folder``, where its frames are;
    one playing frames of several sets is ``mixed``, and a flip (canvas C6) plays mirrored copies
    no frame on disk is: this export can pack neither."""
    anim_name, sheet_ref = animation.get("anim_name"), animation.get("sheet_ref")
    if atlas_of is None or not anim_name or not sheet_ref:
        return None
    atlas = atlas_of(sheet_ref) or {}
    found = next((a for a in atlas.get("animations") or [] if a.get("name") == anim_name), None)
    if found is None:
        found = _joined_parts(atlas, anim_name)
    frames = atlas.get("frames") or []
    if found is None or not found.get("frames"):
        return None
    if found.get("flip_of"):
        return {"name": found["name"], "flip_of": found["flip_of"]}
    try:
        stems = [Path(frames[i].get("file") or frames[i]["name"]).stem for i in found["frames"]]
    except (IndexError, KeyError, TypeError):
        return None
    # The open set's span is the one marked ``own`` (packing may put it after the others).
    spans = marked(atlas.get("sets") or [])
    own = next((at for at, s in enumerate(spans) if s["own"]), None)
    homes = {
        next((at for at, s in enumerate(spans) if s["first"] <= i < s["first"] + s["count"]), own)
        for i in found["frames"]
    }
    if len(homes) > 1:
        return {"name": found["name"], "mixed": True}
    (home,) = homes
    played: Played = {
        "name": found["name"],
        "stems": stems,
        "durations": [int(ms) for ms in found.get("durations") or []],
        "loop": int(found.get("loop", 0)),
    }
    if home is not None and home != own:
        played["folder"] = spans[home]["folder"]
    return played


def plan(
    snapshot: Snapshot,
    registry: Registry,
    body: ExportSent,
    only: list[str] | None = None,
    *,
    atlas_of=None,
) -> Planned:
    """What an export with these options would write: a row per sheet, and the ``assets.json`` text.

    A row: ``animation_id``, ``id``, ``files``, ``size`` ("6 × 96 px"), ``state`` with its ``tone``
    ("ok" or "warn"), ``on`` (ticked by default) and ``exportable`` (false when there is nothing to
    pack: the set is gone, or has no frames). ``only`` names the animations ticked, which the manifest
    previews; left out, the rows the plan ticks itself. ``atlas_of(entry_id)`` reads a library
    sheet's atlas, for the slots that name one of its animations."""
    opts = _options(body)
    _check_pattern(opts["pattern"])  # a bad pattern fails once, before any row
    anim_types = {a["id"]: a for a in snapshot["anim_types"]}
    game = _target(opts["folder"])
    kin = families(snapshot)
    characters = {c["id"]: c for c in snapshot["characters"]}
    taken: dict[str, str] = {}
    rows: list[ExportRow] = []
    atlas_of = _read_once(atlas_of)

    def add(
        animation: AnimationRow,
        who: Place | None,
        entity: Owner | None,
        following: str | None = None,
    ) -> ExportRow:
        kind = anim_types.get(animation["anim_type_id"])
        owner = _said(entity, who)
        row = _row(animation, kind, owner, opts, who)
        if following is not None:
            row["animation_id"] = f"{animation['id']}:{following}"
            row["follows"] = True
        if _fill(row, animation, registry, atlas_of):
            _check_height(row, animation, kind, entity, opts)
            _claim_id(row, taken, f"{owner} {row['animation']} {row['direction']}".strip())
            if game is not None and row["exportable"]:
                _plan_files(game, row)
        rows.append(row)
        return row

    for animation, who, followers in _sheets(snapshot, opts, kin):
        _owner_name, entity = _owner(snapshot, animation)
        row = add(animation, who, entity)
        for variation_id in followers:
            follower = kin[variation_id]
            if opts["write_followed"]:
                add(animation, follower, characters[variation_id], following=variation_id)
            else:
                row.setdefault("followed_by", []).append(_variation_node(follower))
    rows.sort(key=lambda r: r["id"])
    chosen = [r for r in rows if (r["on"] if only is None else r["animation_id"] in only)]
    counts = {
        s: sum(
            1 for r in chosen if r["exportable"] for f in r.get("paths") or [] if f["state"] == s
        )
        for s in _WORST
    }
    return {
        "rows": rows,
        "manifest": manifest_text(_manifest({}, chosen, opts)),
        "engine": opts["engine"],
        "counts": counts,
        "which_counts": _which_counts(snapshot, opts, kin),
    }


def slot_id(row: ExportRow) -> str:
    """The catalog's animation a row's sheet is of: a follower's row (``write_followed``) is keyed
    ``<slot>:<variation>``, the base's slot it follows and who it is written for."""
    return row["animation_id"].split(":", 1)[0]


def _sheets(
    snapshot: Snapshot, opts: Options, kin: dict[str, Place]
) -> Iterator[tuple[AnimationRow, Place | None, list[str]]]:
    """The animations an export with these options writes, each with its place in its family and
    the variations that follow it."""
    for animation in snapshot["animations"]:
        if not _exported(animation, opts):
            continue
        who = kin.get(animation.get("character_id") or "")
        if who is not None and not _written(who, animation, opts):
            continue
        yield animation, who, _following(who, animation, opts)


def _which_counts(snapshot: Snapshot, opts: Options, kin: dict[str, Place]) -> WhichCounts:
    """How many rows each ``which`` would list, the other options as they are: the count on each
    of the dialog's choices. A follower is a row of its own only with ``write_followed``."""

    def rows_at(which: str) -> int:
        at = opts.copy()
        at["which"] = which
        return sum(
            1 + (len(followers) if opts["write_followed"] else 0)
            for _animation, _who, followers in _sheets(snapshot, at, kin)
        )

    return {"approved": rows_at("approved"), "review": rows_at("review"), "all": rows_at("all")}


def _said(entity: Owner | None, who: Place | None) -> str:
    """The owner as a row says it: a variation's full name, else the character's or asset's."""
    if entity is None:
        return ""
    if who is not None and who["is_variation"]:
        return family.full_name(entity["name"], who["character"])
    return entity["name"]


def _written(who: Place, animation: AnimationRow, opts: Options) -> bool:
    """Whether a character's animation is written: a variation's not with ``base_only``, nor of a
    type it does not need."""
    if not who["is_variation"]:
        return True
    return opts["variations"] == "each" and animation["anim_type_id"] not in who.get(
        "not_needed", []
    )


def _following(who: Place | None, animation: AnimationRow, opts: Options) -> list[str]:
    """The variations that follow a base's animation, when variations are written."""
    if who is None or who["is_variation"] or opts["variations"] != "each":
        return []
    return list(who.get("followers", {}).get(animation["anim_type_id"], []))


def _variation_node(who: Place) -> Follower:
    """Who a manifest entry is filed under in its family: the folder's name and its portrait."""
    portrait = who.get("portrait")
    return {"variation": who["variation"], "portrait": portrait.get("ref") if portrait else None}


def _exported(animation: AnimationRow, opts: Options) -> bool:
    """Whether the options' ``which`` takes this animation, and it is made from a frame set."""
    source = animation.get("source")
    return (
        animation["status"] in WHICH[opts["which"]]
        and source is not None
        and source["kind"] == "frameset"
    )


def _row(
    animation: AnimationRow,
    kind: AnimTypeRow | None,
    owner: str,
    opts: Options,
    who: Place | None = None,
) -> ExportRow:
    """A sheet's row before its frames are read: ticked, exportable, its id from the pattern. A
    character's id starts with its base's name (``who``, its place in its family), then its
    variation's folder when the family has variations (``snow_fox/fire_form/walk_down``)."""
    character = who["character"] if who else owner
    variation = who["variation"] if who else ""
    name = kind.get("name", "") if kind else ""
    portrait = who.get("portrait") if who else None
    try:
        sheet_id = make_id(
            opts["pattern"],
            {
                "character": character,
                "variation": variation,
                "animation": name,
                "direction": animation.get("direction", ""),
            },
        )
    except (
        ValueError
    ) as exc:  # checked once already; only this sheet's names can fill it to nothing
        raise Invalid("export.pattern_empty", "id pattern gives an empty id") from exc
    return {
        "animation_id": animation["id"],
        "id": sheet_id,
        "owner": owner,
        "character": character,
        "variation": variation or None,
        "is_variation": bool(who and who["is_variation"]),
        "portrait": portrait.get("ref") if portrait else None,
        "follows": False,
        "animation": name,
        "direction": animation.get("direction", ""),
        "files": sheet_suffixes(opts["engine"], sheet_id),
        "size": "",
        "frames": 0,
        "state": _STATE.get(animation["status"], animation["status"]),
        "said": {"state": animation["status"], "params": {}},
        "tone": "ok",
        "on": True,
        "exportable": True,
        "drift": 0,
        "folder": None,
        "fps": animation.get("fps") or (kind.get("fps") if kind else None) or 12,
        "loop": kind.get("loops", True) if kind else True,
    }


def _held_back(row: ExportRow, key: str, state: str, **params: str | int) -> None:
    row.update({"state": state, "tone": "warn", "on": False, "exportable": False})
    _say(row, "state", key, params)


def _say(
    row: ExportRow, part: Literal["state", "note"], key: str, params: dict[str, str | int]
) -> None:
    """Which of the page's sentences the row's ``state`` or ``note`` is, and its values."""
    row["said"][part] = key
    row["said"]["params"].update(params)


def _fill(
    row: ExportRow,
    animation: AnimationRow,
    registry: Registry,
    atlas_of,
) -> bool:
    """The row's frames and size from its set; False (and the row held back, saying why)
    when there is nothing to pack."""
    found = _sheet_animation(animation, atlas_of)
    if found is not None and "stems" not in found:
        _hold_unplayable(row, found)
        return False
    folder = _frames_folder(row, registry, animation, found, atlas_of)
    if folder is None:
        return False
    frames = _frames(folder)
    if not frames:
        _held_back(row, "no_frames", "no frames")
        return False
    if found is not None and _all_there(found, frames):
        _play(row, found)
    elif atlas_of is not None and (name := animation.get("anim_name")):
        _hold_unfound(row, name)
    row["folder"] = str(folder)
    row["frames"] = len(frames)
    cell = picture_file.measured(frames[0], frames[0].name)
    row["size"] = f"{len(frames)} × {cell[1]} px"
    row["cell"] = list(cell)
    return True


def _hold_unplayable(row: ExportRow, found: Unplayable) -> None:
    """Held back: a flip or a mixed animation, the two that have no stems."""
    if found.get("mixed"):
        _held_back(row, "mixed", "plays frames of several sets")
        return
    flip_of = str(found.get("flip_of"))
    _held_back(
        row,
        "flip",
        f"a flip of {flip_of}: give the slot that, the game mirrors it",
        flip_of=flip_of,
    )


def _all_there(named: Played, frames: list[Path]) -> bool:
    """Whether every frame the animation plays is among ``frames``, each with its milliseconds."""
    stems = {path.stem for path in frames}
    return stems.issuperset(named["stems"]) and len(named["durations"]) == len(named["stems"])


def _play(row: ExportRow, named: Played) -> None:
    row["sheet_animation"] = named
    row["frames_played"] = len(named["stems"])
    if fps := fps_of(named["durations"]):
        row["fps"] = fps
    row["loop"] = named["loop"] == 0


def _hold_unfound(row: ExportRow, name: str) -> None:
    """Held back, but still to be ticked: the animation the slot names is not on its sheet, or a
    frame of it is not in the set. Never written as every frame without a word."""
    row.update(
        {
            "state": "animation not found",
            "tone": "warn",
            "on": False,
            "note": f"{name} is not on its sheet, or its frames are not in the set; "
            "ticked, every frame is written",
        }
    )
    _say(row, "state", "animation_gone", {"name": name})
    _say(row, "note", "animation_gone", {})


def _check_height(
    row: ExportRow,
    animation: AnimationRow,
    kind: AnimTypeRow | None,
    entity: Owner | None,
    opts: Options,
) -> None:
    """How far the filled row's frames stand from the character's height. Only a type that loops
    (idle, walk, run) is noted and held back for it, as in the line-up and the reel: a jump, an
    attack or a death is meant to stand taller or shorter."""
    height = entity.get("effective_height") if entity and animation.get("character_id") else None
    percent, target = _drift(Path(row["folder"] or ""), height if isinstance(height, int) else None)
    row["drift"] = percent
    if percent <= DEFAULT_FLAG or kind is None or not kind["loops"]:
        return
    if not row["on"]:  # held back already, and says why
        return
    row["note"] = f"frames stand up to {percent}% off {target} px"
    _say(row, "note", "drift", {"percent": percent, "target": target})
    if opts["hold_drift"]:
        row.update({"state": f"height off {percent}%", "tone": "warn", "on": False})
        _say(row, "state", "height_off", {})


def _frames_folder(
    row: ExportRow,
    registry: Registry,
    animation: AnimationRow,
    named: Played | None,
    atlas_of: AtlasOf | None,
) -> Path | None:
    """The folder of the frames the slot is made from; None, and the row held back, when its set
    or the version meant is gone. An animation of a set that joined the sheet plays that set's
    frames; one of the sheet's own set, the version the sheet was packed from, as its atlas says.
    Else it is the version the link names, or the set's current one."""
    source = animation["source"]
    linked = linked_set(registry, source) if source is not None else None
    if source is None or linked is None:
        _held_back(row, "set_gone", "set gone")
        return None
    if named is not None and (joined := named.get("folder")):
        return Path(joined)
    project, held = linked
    atlas = atlas_of(animation["sheet_ref"] or "") if named is not None and atlas_of else None
    version = _packed_version(held, atlas or {}) or source.get("version")
    try:
        return version_folder(project, held, version)
    except Missing:
        _held_back(row, "version_gone", f"v{version} of its set is gone", version=version or 0)
        return None


def _packed_version(held: ListedSet, atlas: Mapping[str, object]) -> int | None:
    """The version of the set ``held`` a sheet was packed from (``sheets.packed_version``), a
    footage folder's own frames its first; None when the atlas does not say."""
    source = atlas.get("source")
    folder = cast("dict[str, object]", source).get("dir") if isinstance(source, dict) else None
    if isinstance(folder, str) and folder and same_path(folder, held["path"]):
        return 1
    return sheets.packed_version(Path(held["path"]), atlas, held["name"])


def _claim_id(row: ExportRow, taken: dict[str, str], label: str) -> None:
    """The row's id, unless an earlier row has it: then this one is held back."""
    if row["id"] in taken:
        row.update(
            {
                "state": "id taken",
                "tone": "warn",
                "on": False,
                "exportable": False,
                "note": f"{taken[row['id']]} already has this id",
            }
        )
        _say(row, "state", "id_taken", {"owner": taken[row["id"]]})
        _say(row, "note", "id_taken", {})
    else:
        taken[row["id"]] = label


def _plan_files(target: GameFolder, row: ExportRow) -> None:
    """Each of the row's files as the game's folder has it, and a ticked row's state from its worst: planned
    without packing, so a file that is there is an update or changed, never unchanged."""
    planned = target.plan(FileSet(files=dict.fromkeys(_files_of(row), b"")), compare=False)
    row["paths"] = [
        {"path": r["path"], "state": r["state"], "recorded": r["recorded"]} for r in planned["rows"]
    ]
    worst = max((r["state"] for r in planned["rows"]), key=_WORST.index, default="new")
    row["write"] = worst
    if worst == "changed" and row["on"]:  # a row held back keeps saying why it is
        foreign = not all(r["recorded"] for r in planned["rows"] if r["state"] == "changed")
        row.update(
            {
                "state": "not written here" if foreign else "changed in game",
                "tone": "warn",
                "note": "already in the game's folder, not written by the workbench"
                if foreign
                else "changed in the game's folder since it was exported",
            }
        )
        key = "not_written_here" if foreign else "changed_in_game"
        _say(row, "state", key, {})
        _say(row, "note", key, {})


def _first_marks(folder: str) -> dict:
    """The pivot and hurtbox of a set's first frame, as the atlas will carry them."""
    document = anchors.read(folder)
    paths = _frames(Path(folder))
    if not paths:
        return {}
    size = picture_file.measured(paths[0], paths[0].name)
    data = anchors.frame_data(document, [(p.stem, size) for p in paths])
    return data.get(paths[0].stem, {})


def _manifest(
    existing: Mapping[str, object], rows: list[ExportRow], opts: Options
) -> dict[str, object]:
    """``assets.json``: owner -> animation -> direction -> the sheet, merged into what was there.

    A family with variations says its base's folder (``base``) and keeps each variation under
    ``variations``: its ``portrait`` (a library entry id), its ``own`` animations and the ones it
    ``follows`` (the base's sheet, or its copy under the variation's folder), each as a
    character's animations are."""
    doc: dict[str, object] = json.loads(json.dumps(existing))
    for row in rows:
        folder = row.get("folder")
        if not folder:
            continue
        entry: dict[str, object] = {
            "sheet": f"{row['id']}.png",
            "frames": row.get("frames_played") or row["frames"],
            "fps": row["fps"],
            "loop": bool(row["loop"]),
            "cell": row.get("cell"),
        }
        if sheet_animation := row.get("sheet_animation"):
            entry["animation"] = sheet_animation["name"]
        if opts["frame_data"]:
            marks = _first_marks(folder)
            for key in ("pivot", "hurtbox", "hitbox"):
                if marks.get(key):
                    entry[key] = marks[key]
        _file(doc, row, entry)
    return doc


def _family_node(doc: dict, row: ExportRow) -> dict:
    """The manifest's node of the row's character (its base's name); a family with variations
    says its base's folder."""
    node = doc.setdefault(slug(row.get("character") or row["owner"], "owner"), {})
    variation = row.get("variation")
    if variation and not row.get("is_variation"):
        node["base"] = slug(variation, "base")
    return node


def _variation_of(node: dict, variation: str, portrait: str | None) -> dict:
    held = node.setdefault("variations", {}).setdefault(
        slug(variation, "variation"), {"portrait": None, "own": {}, "follows": {}}
    )
    held["portrait"] = portrait
    return held


def _file(doc: dict, row: ExportRow, entry: dict) -> None:
    """Put one sheet's entry where its character's (or variation's) animations are kept."""
    animation = slug(row["animation"], "animation")
    direction = slug(row["direction"], "default")
    node = _family_node(doc, row)
    if row.get("is_variation"):
        held = _variation_of(node, cast(str, row["variation"]), row.get("portrait"))
        node = held["follows" if row.get("follows") else "own"]
    node.setdefault(animation, {})[direction] = entry
    for follower in row.get("followed_by") or []:
        held = _variation_of(_family_node(doc, row), follower["variation"], follower["portrait"])
        held["follows"].setdefault(animation, {})[direction] = entry


def manifest_text(document: Mapping[str, object]) -> str:
    """The manifest as the dialog previews it: the same text the file holds."""
    text = json.dumps(document, indent=2)
    # A pivot or a box reads better on one line than as a column of numbers.
    return re.sub(
        r"\[\s+(-?\d+(?:,\s+-?\d+)*)\s+\]",
        lambda m: "[" + ", ".join(re.split(r",\s+", m.group(1))) + "]",
        text,
    )


def _animations(row: ExportRow, paths: list[Path]) -> list[dict]:
    """The one animation an exported sheet carries, named after the slot's id: the slot's sheet
    animation (the plan found its frames in the set), else every frame at the row's fps."""
    name = row["id"].rsplit("/", 1)[-1]
    named = row.get("sheet_animation")
    index = {p.stem: i for i, p in enumerate(paths)}
    if named:
        return [
            {
                "name": name,
                "frames": [index[s] for s in named["stems"]],
                "durations": named["durations"],
                "loop": named["loop"],
            }
        ]
    return [whole_sheet(len(paths), name, fps=row["fps"], loop=bool(row["loop"]))]


class Packed(TypedDict):
    """The chosen sheets packed (``pack``): each file's bytes by its path under the game's folder,
    the row each file is of, the rows packed, the chosen ones skipped, the ones the plan held back
    when it chose (``only`` None), and the options read."""

    files: dict[str, bytes]
    owner: dict[str, ExportRow]
    packed: list[ExportRow]
    skipped: list[Skipped]
    held: list[ExportRow]
    opts: Options


def pack(
    snapshot: Snapshot,
    registry: Registry,
    body: ExportSent,
    only: list[str] | None,
    staged: Path,
    *,
    atlas_of=None,
    sheet_path: Callable[[str], str] | None = None,
    game: str | None = None,
) -> Packed:
    """Pack the sheets an export with these options writes into ``staged``, nothing written into
    the game. ``sheet_path(png)`` is how the engine's file names a sheet's png (its path under the
    game's folder): a Godot project's ``res://`` path, or that path itself for Unity
    (``godot_sync.sheet_path_for``); left out, the bare file name beside it, as the pack stage
    writes it. ``game`` is the game's id: each file then says
    whose sheet it is (``marks.py``)."""
    opts = _options(body)
    rows = plan(snapshot, registry, body, atlas_of=atlas_of)["rows"]
    chosen = {r["animation_id"] for r in rows if r["on"]} if only is None else set(only)
    skipped: list[Skipped] = []
    files, owner, packed = _pack_rows(rows, chosen, staged, opts, skipped)
    if sheet_path is not None:
        _name_sheets(files, packed, staged, opts["engine"], sheet_path)
    slots = {a["id"]: a for a in snapshot["animations"]}
    for path, row in owner.items():
        said = marks.of_animation(game, slots.get(slot_id(row)))
        files[path] = marks.marked(path, files[path], said, opts["engine"])
    return {
        "files": files,
        "owner": owner,
        "packed": packed,
        "skipped": skipped,
        "held": [r for r in rows if not r["on"]] if only is None else [],
        "opts": opts,
    }


def _name_sheets(
    files: dict[str, bytes],
    packed: list[ExportRow],
    staged: Path,
    engine: str,
    sheet_path: Callable[[str], str],
) -> None:
    """Each packed sheet's engine file made again from its atlas, naming its png as ``sheet_path``
    says: the same file the pack stage wrote, but for that one path."""
    if engine == PLAIN:
        return
    writer = ENGINES.writer(engine, "sheet")
    for row in packed:
        png = f"{row['id']}.png"
        atlas = json.loads((staged / f"{row['id']}.json").read_text(encoding="utf-8"))
        atlas["sheet"]["file"] = sheet_path(png)
        own = f"{row['id'].rsplit('/', 1)[0]}/" if "/" in row["id"] else ""
        files[own + writer.file_of(png)] = writer.render(atlas).encode("utf-8")


def manifest_bytes(root: Path, packed: list[ExportRow], opts: Options) -> bytes:
    """``assets.json`` as an export into ``root`` would leave it: the packed sheets merged into
    what the game has there already."""
    existing = read_json(root / MANIFEST) if (root / MANIFEST).is_file() else {}
    return manifest_text(_manifest(existing, packed, opts)).encode("utf-8")


def export(
    snapshot: Snapshot,
    registry: Registry,
    body: ExportSent,
    only: list[str] | None = None,
    *,
    atlas_of: Callable[[str], dict[str, object] | None] | None = None,
    sheet_path: Callable[[str], str] | None = None,
    game: str | None = None,
) -> Exported:
    """Write the sheets. ``only`` names the animations ticked (the plan's own ticks when None);
    ``sheet_path`` and ``game`` as ``pack`` takes them.

    Returns ``written`` (id, the files written), ``skipped`` (id, why), the manifest's path, the
    target's file ``rows`` and ``counts``, and ``stopped`` when a file changed in the game stopped
    the write (``conflicts`` ask): then nothing is written. Invalid for a folder that is not there."""
    opts = _options(body)
    target = GameFolder(game_root(opts["folder"]))
    with tempfile.TemporaryDirectory(prefix="game-export-") as staging:
        made = pack(
            snapshot,
            registry,
            body,
            only,
            Path(staging),
            atlas_of=atlas_of,
            sheet_path=sheet_path,
            game=game,
        )
        files, owner, packed, skipped = (
            made["files"],
            made["owner"],
            made["packed"],
            made["skipped"],
        )
        # Nothing to pack leaves the folder as it is, ledger and all.
        done: Wrote = (
            target.write(FileSet(files=files), opts["conflicts"])
            if files
            else {**target.plan(FileSet()), "written": [], "stopped": False}
        )
    answer: Exported = {
        "rows": done["rows"],
        "counts": done["counts"],
        "stopped": done["stopped"],
        "written": [],
        "skipped": skipped,
        "manifest": None,
    }
    if done["stopped"]:
        return answer
    written = _written_by_sheet(done, owner, packed, skipped)
    answer["written"] = [{"id": i, "files": f} for i, f in written.items()]
    answer["manifest"] = (
        _write_manifest(target, packed, opts) if opts["manifest"] and packed else None
    )
    return answer


def _pack_rows(
    rows: list[ExportRow], chosen: set[str], staged: Path, opts: Options, skipped: list[Skipped]
) -> tuple[dict[str, bytes], dict[str, ExportRow], list[ExportRow]]:
    """Pack each chosen row into ``staged``: the files' bytes, the row each file is of, and the
    rows packed. A chosen row with nothing to pack is said in ``skipped``."""
    files: dict[str, bytes] = {}
    owner: dict[str, ExportRow] = {}
    packed: list[ExportRow] = []
    for row in rows:
        if row["animation_id"] not in chosen:
            continue
        if not row["exportable"]:
            skipped.append({"id": row["id"], "why": row["state"]})
            continue
        output = staged / f"{row['id']}.png"
        output.parent.mkdir(parents=True, exist_ok=True)
        knobs = {
            "mode": "grid",
            "frame_data": opts["frame_data"],
            "exports": [] if opts["engine"] == PLAIN else [opts["engine"]],
        }
        stage = PackStage(row["folder"] or "")
        stage.save(knobs, output, force=True, animations=_animations(row, stage.paths))
        for path in sorted(output.parent.glob(output.stem + ".*")):
            rel = path.relative_to(staged).as_posix()
            data = path.read_bytes()
            files[rel] = _without_source(data) if path.suffix == ".json" else data
            owner[rel] = row
        packed.append(row)
    return files, owner, packed


def _without_source(atlas: bytes) -> bytes:
    """An atlas as the game gets it: without the folder its frames were packed from, a path on
    this computer that means nothing in the game and differs from one computer to the next."""
    held = cast("dict[str, object]", json.loads(atlas))
    kept = {key: value for key, value in held.items() if key != "source"}
    return json.dumps(kept, indent=2).encode("utf-8")


def _written_by_sheet(
    done: Wrote, owner: dict[str, ExportRow], packed: list[ExportRow], skipped: list[Skipped]
) -> dict[str, list[str]]:
    """The files written, by sheet id; a sheet the game folder held back, or that wrote nothing,
    is said in ``skipped``."""
    for held in done["held"]:
        if held["name"] in owner:
            skipped.append({"id": owner[held["name"]]["id"], "why": held["why"]})
    written: dict[str, list[str]] = {}
    for rel in done["written"]:
        written.setdefault(owner[rel]["id"], []).append(rel)
    states = {r["path"]: r["state"] for r in done["rows"]}
    for row in packed:
        mine = [f for f, r in owner.items() if r is row]
        if row["id"] in written or not mine:
            continue
        kept = [f for f in mine if states.get(f) == "changed"]
        skipped.append({"id": row["id"], "why": "kept the game's copy" if kept else "unchanged"})
    return written


def _write_manifest(target: GameFolder, packed: list[ExportRow], opts: Options) -> str:
    """``assets.json`` with the packed sheets merged into what the game already has."""
    path = target.root / MANIFEST
    existing = read_json(path)
    # Written over even when the game changed it: the merge already keeps every entry this export
    # does not make. Through the folder, so its ledger knows the file like the sheets beside it.
    text = manifest_text(_manifest(existing, packed, opts))
    target.write(FileSet(files={MANIFEST: text.encode("utf-8")}, primary=MANIFEST), "replace")
    return str(path)
