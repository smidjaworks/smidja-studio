"""Export game assets: the catalog's finished animations, packed and written into the game's folder.

An animation of a character (or an asset) that links to a frame set is a *sheet* once the set is
packed: one png with a json atlas beside it, the pivots and boxes set in edit under each frame's
``data``, and -- for Godot or Unity -- the file that engine loads. This plans which sheets would be
written and writes them, under one id the game loads by (``knight/walk_down``), and keeps an
``assets.json`` of them. A sheet is held back, and shown as such, when its frames' height drifts
from the character's (a set never normalised) or when its set is gone; a held-back sheet can still
be ticked.

The game's folder is a ``workbench_export.GameFolder``: a ledger (``.workbench.json`` at its root)
records what was written, so each sheet's files are planned as new, an update of what was written
last, or changed in the game since (or never written by the workbench). A changed file stops the
export (``conflicts`` ask), is left (keep) or is written over (replace); a sheet whose bytes are the
same is not written again, so the engine does not import it again. The sheets are packed into a
temporary folder first, under their own names, so the atlas and the engine's file come out as they
would beside the game's copy.

A slot that names one of its sheet's animations (``walk`` on ``fox.png``) exports that animation:
its frames, in its order, at its own milliseconds and loop, read from the sheet's atlas in the
library. A slot from before sheets named animations plays every frame at the slot's fps.

Nothing outside the game folder is written: an id is made of ``a-z 0-9 _ -`` parts, so a pattern
cannot climb out of it, and the target holds back a path that would.
"""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from PIL import Image

from export_model import whole_sheet
from sprite_workbench import anchors
from sprite_workbench.pack import PackStage, marked
from sprite_workbench.size import DEFAULT_FLAG
from sprite_workbench.web.errors import Invalid
from workbench_export import (
    CONFLICTS,
    DEFAULT_PATTERN,
    TOKENS,
    FileSet,
    GameFolder,
    Wrote,
    make_id,
    slug,
)

from .... import frameset
from ....services.registry import Registry
from ..catalog_assign import fps_of
from ..catalog_links import known_project, set_named
from ..character_sizes import measures
from .engines import PLAIN, sheet_engines, sheet_suffixes

# Which statuses a sheet must have reached, by the dialog's "which".
WHICH = {
    "approved": ("approved",),
    "review": ("approved", "needs_review"),
    "all": ("approved", "needs_review", "in_progress", "planned", "missing"),
}
MANIFEST = "assets.json"
_STATE = {
    "approved": "approved",
    "needs_review": "to review",
    "in_progress": "in progress",
    "planned": "planned",
    "missing": "missing",
}


def _options(body: dict) -> dict:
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
    return {
        "engine": engine,
        "which": which,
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
        make_id(pattern, "a", "b", "c")
    except ValueError as exc:
        raise Invalid("export.pattern_empty", "id pattern gives an empty id") from exc


def _conflicts(body: dict) -> str:
    """What to do with a file changed in the game; ``replace: true`` from before conflicts means replace."""
    conflicts = body.get("conflicts") or ("replace" if body.get("replace") else "ask")
    if conflicts not in CONFLICTS:
        raise Invalid(
            "export.conflicts_unknown",
            "conflicts is one of {allowed}",
            allowed=", ".join(CONFLICTS),
        )
    return conflicts


# How bad a file's state is for its row: the row says its worst file's.
_WORST = ("new", "unchanged", "update", "changed")


def _files_of(row: dict) -> list[str]:
    return [f"{row['id']}{ext}" for ext in row["files"]]


def _target(folder: str) -> GameFolder | None:
    """The game's folder to plan against, when it is there."""
    return GameFolder(folder) if folder and Path(folder).expanduser().is_dir() else None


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


def _look(snapshot: dict, animation: dict) -> dict | None:
    """The look a slot is one of, for a look's own (drawn-in) animation."""
    if not animation.get("look_id"):
        return None
    return next((k for k in snapshot.get("looks") or [] if k["id"] == animation["look_id"]), None)


def _owner(snapshot: dict, animation: dict) -> tuple[str, dict | None]:
    look = _look(snapshot, animation)
    character_id = animation.get("character_id") or (look["character_id"] if look else None)
    if character_id or animation.get("look_id"):
        found = next((c for c in snapshot["characters"] if c["id"] == character_id), None)
    else:
        found = next((a for a in snapshot["assets"] if a["id"] == animation.get("asset_id")), None)
    return (found["name"] if found else ""), found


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


def _sheet_animation(animation: dict, atlas_of) -> dict | None:
    """The slot's named animation on its sheet, with the frames it plays as file stems; None for
    a slot that names none, or whose sheet no longer carries it. On a sheet other sets joined
    (canvas C2), an animation of one of them names that set's ``folder``, where its frames are;
    one playing frames of several sets is ``mixed``, and a flip (canvas C6) plays mirrored copies
    no frame on disk is: this export can pack neither."""
    if atlas_of is None or not animation.get("anim_name") or not animation.get("sheet_ref"):
        return None
    atlas = atlas_of(animation["sheet_ref"]) or {}
    found = next(
        (a for a in atlas.get("animations") or [] if a.get("name") == animation["anim_name"]), None
    )
    if found is None:
        found = _joined_parts(atlas, animation["anim_name"])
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
    folder = {"folder": spans[home]["folder"]} if home is not None and home != own else {}
    return {
        "name": found["name"],
        **folder,
        "stems": stems,
        "durations": [int(ms) for ms in found.get("durations") or []],
        "loop": int(found.get("loop", 0)),
    }


def plan(
    snapshot: dict, registry: Registry, body: dict, only: list[str] | None = None, *, atlas_of=None
) -> dict:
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
    taken: dict[str, str] = {}
    rows = []
    for animation in snapshot["animations"]:
        if not _exported(animation, opts):
            continue
        owner, entity = _owner(snapshot, animation)
        kind = anim_types.get(animation["anim_type_id"], {})
        row = _row(animation, kind, owner, opts, _look(snapshot, animation))
        if _fill(row, animation, entity, registry, opts, atlas_of):
            _claim_id(row, taken, f"{owner} {row['animation']} {row['direction']}".strip())
            if game is not None and row["exportable"]:
                _plan_files(game, row)
        rows.append(row)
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
    }


def _exported(animation: dict, opts: dict) -> bool:
    """Whether the options' ``which`` takes this animation, and it is made from a frame set."""
    source = animation.get("source")
    return (
        animation["status"] in WHICH[opts["which"]]
        and bool(source)
        and source["kind"] == "frameset"
    )


def _row(animation: dict, kind: dict, owner: str, opts: dict, look: dict | None = None) -> dict:
    """A sheet's row before its frames are read: ticked, exportable, its id from the pattern. A
    look's own animation is the base's name and ``@`` the look's slug (``walk@frost-staff``), in
    its id's last part too (``fox/walk_down@frost-staff``)."""
    try:
        sheet_id = make_id(
            opts["pattern"], owner, kind.get("name", ""), animation.get("direction", "")
        )
    except (
        ValueError
    ) as exc:  # checked once already; only this sheet's names can fill it to nothing
        raise Invalid("export.pattern_empty", "id pattern gives an empty id") from exc
    suffix = f"@{look['slug']}" if look else ""
    return {
        "animation_id": animation["id"],
        "id": sheet_id + suffix,
        "owner": owner,
        "animation": kind.get("name", "") + suffix,
        "look": look["slug"] if look else None,
        "direction": animation.get("direction", ""),
        "files": sheet_suffixes(opts["engine"], sheet_id),
        "size": "",
        "frames": 0,
        "state": _STATE.get(animation["status"], animation["status"]),
        "tone": "ok",
        "on": True,
        "exportable": True,
        "drift": 0,
        "folder": None,
        "fps": animation.get("fps") or kind.get("fps") or 12,
        "loop": kind.get("loops", True),
    }


def _held_back(row: dict, state: str) -> None:
    row.update(state=state, tone="warn", on=False, exportable=False)


def _fill(
    row: dict, animation: dict, entity: dict | None, registry: Registry, opts: dict, atlas_of
) -> bool:
    """The row's frames, size and drift from its set; False (and the row held back, saying why)
    when there is nothing to pack."""
    named = _sheet_animation(animation, atlas_of)
    if named and named.get("mixed"):
        _held_back(row, "plays frames of several sets")
        return False
    if named and named.get("flip_of"):
        _held_back(row, f"a flip of {named['flip_of']}: give the slot that, the game mirrors it")
        return False
    if named:
        row["sheet_animation"] = named
        row["frames_played"] = len(named["stems"])
        if fps_of(named["durations"]):
            row["fps"] = fps_of(named["durations"])
        row["loop"] = named["loop"] == 0
    held = _held_set(registry, animation["source"], named)
    frames = _frames(Path(held["path"])) if held else []
    if not frames:
        _held_back(row, "set gone" if held is None else "no frames")
        return False
    row["folder"] = held["path"]
    row["frames"] = len(frames)
    with Image.open(frames[0]) as first:
        cell = first.size
    row["size"] = f"{len(frames)} × {cell[1]} px"
    row["cell"] = list(cell)
    percent, target = _drift(
        Path(held["path"]),
        (entity or {}).get("effective_height")
        if animation.get("character_id") or animation.get("look_id")
        else None,
    )
    row["drift"] = percent
    if percent > DEFAULT_FLAG:
        row["note"] = f"frames stand up to {percent}% off {target} px"
        if opts["hold_drift"]:
            row.update(state=f"height off {percent}%", tone="warn", on=False)
    return True


def _held_set(registry: Registry, source: dict, named: dict | None) -> dict | None:
    """The frame set the slot is made from, or None when it is gone. An animation of a set that
    joined the sheet plays that set's frames, not the slot's own."""
    try:
        held = set_named(known_project(registry, source.get("project") or ""), source["ref"])
    except KeyError:
        return None
    if held and named and named.get("folder"):
        held = {**held, "path": named["folder"]}
    return held


def _claim_id(row: dict, taken: dict[str, str], label: str) -> None:
    """The row's id, unless an earlier row has it: then this one is held back."""
    if row["id"] in taken:
        row.update(
            state="id taken",
            tone="warn",
            on=False,
            exportable=False,
            note=f"{taken[row['id']]} already has this id",
        )
    else:
        taken[row["id"]] = label


def _plan_files(target: GameFolder, row: dict) -> None:
    """Each of the row's files as the game's folder has it, and the row's state from its worst: planned
    without packing, so a file that is there is an update or changed, never unchanged."""
    planned = target.plan(FileSet(files=dict.fromkeys(_files_of(row), b"")), compare=False)
    row["paths"] = [
        {"path": r["path"], "state": r["state"], "recorded": r["recorded"]} for r in planned["rows"]
    ]
    worst = max((r["state"] for r in planned["rows"]), key=_WORST.index, default="new")
    row["write"] = worst
    if worst == "changed":
        foreign = not all(r["recorded"] for r in planned["rows"] if r["state"] == "changed")
        row.update(
            state="not written here" if foreign else "changed in game",
            tone="warn",
            note="already in the game's folder, not written by the workbench"
            if foreign
            else "changed in the game's folder since it was exported",
        )


def _first_marks(folder: str) -> dict:
    """The pivot and hurtbox of a set's first frame, as the atlas will carry them."""
    document = anchors.read(folder)
    paths = _frames(Path(folder))
    if not paths:
        return {}
    with Image.open(paths[0]) as first:
        size = first.size
    data = anchors.frame_data(document, [(p.stem, size) for p in paths])
    return data.get(paths[0].stem, {})


def _manifest(existing: dict, rows: list[dict], opts: dict) -> dict:
    """``assets.json``: owner -> animation -> direction -> the sheet, merged into what was there."""
    doc = json.loads(json.dumps(existing))
    for row in rows:
        if not row.get("folder"):
            continue
        entry = {
            "sheet": f"{row['id']}.png",
            "frames": row.get("frames_played") or row["frames"],
            "fps": row["fps"],
            "loop": bool(row["loop"]),
            "cell": row.get("cell"),
        }
        if row.get("sheet_animation"):
            entry["animation"] = row["sheet_animation"]["name"]
        if opts["frame_data"]:
            marks = _first_marks(row["folder"])
            for key in ("pivot", "hurtbox", "hitbox"):
                if marks.get(key):
                    entry[key] = marks[key]
        # A look's animation keeps its name as the game reads it: walk@frost-staff.
        animation = slug(row["animation"].split("@")[0], "animation")
        parts = (
            slug(row["owner"], "owner"),
            f"{animation}@{row['look']}" if row.get("look") else animation,
            slug(row["direction"], "default"),
        )
        node = doc
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = entry
    return doc


def manifest_text(document: dict) -> str:
    """The manifest as the dialog previews it: the same text the file holds."""
    text = json.dumps(document, indent=2)
    # A pivot or a box reads better on one line than as a column of numbers.
    return re.sub(
        r"\[\s+(-?\d+(?:,\s+-?\d+)*)\s+\]",
        lambda m: "[" + ", ".join(re.split(r",\s+", m.group(1))) + "]",
        text,
    )


def _animations(row: dict, paths: list[Path]) -> list[dict]:
    """The one animation an exported sheet carries, named after the slot's id: the slot's sheet
    animation where its frames are all in the set, else every frame at the slot's fps."""
    name = row["id"].rsplit("/", 1)[-1]
    named = row.get("sheet_animation")
    index = {p.stem: i for i, p in enumerate(paths)}
    if (
        named
        and all(stem in index for stem in named["stems"])
        and len(named["durations"]) == len(named["stems"])
    ):
        return [
            {
                "name": name,
                "frames": [index[s] for s in named["stems"]],
                "durations": named["durations"],
                "loop": named["loop"],
            }
        ]
    return [whole_sheet(len(paths), name, fps=row["fps"], loop=bool(row["loop"]))]


def export(
    snapshot: dict, registry: Registry, body: dict, only: list[str] | None = None, *, atlas_of=None
) -> dict:
    """Write the sheets. ``only`` names the animations ticked (the plan's own ticks when None).

    Returns ``written`` (id, the files written), ``skipped`` (id, why), the manifest's path, the
    target's file ``rows`` and ``counts``, and ``stopped`` when a file changed in the game stopped
    the write (``conflicts`` ask): then nothing is written. Invalid for a folder that is not there."""
    opts = _options(body)
    if not opts["folder"]:
        raise Invalid("export.no_folder", "choose the game's folder")
    if not Path(opts["folder"]).expanduser().is_dir():
        raise Invalid("export.folder_missing", "{path} is not a folder", path=opts["folder"])
    target = GameFolder(opts["folder"])
    rows = plan(snapshot, registry, body, atlas_of=atlas_of)["rows"]
    chosen = {r["animation_id"] for r in rows if r["on"]} if only is None else set(only)
    skipped: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="game-export-") as staging:
        files, owner, packed = _pack_rows(rows, chosen, Path(staging), opts, skipped)
        # Nothing to pack leaves the folder as it is, ledger and all.
        done: Wrote = (
            target.write(FileSet(files=files), opts["conflicts"])
            if files
            else {**target.plan(FileSet()), "written": [], "stopped": False}
        )
    answer = {"rows": done["rows"], "counts": done["counts"], "stopped": done["stopped"]}
    if done["stopped"]:
        return {**answer, "written": [], "skipped": skipped, "manifest": None}
    written = _written_by_sheet(done, owner, packed, skipped)
    manifest = _write_manifest(target, packed, opts) if opts["manifest"] and packed else None
    return {
        **answer,
        "written": [{"id": i, "files": f} for i, f in written.items()],
        "skipped": skipped,
        "manifest": manifest,
    }


def _pack_rows(
    rows: list[dict], chosen: set[str], staged: Path, opts: dict, skipped: list[dict]
) -> tuple[dict[str, bytes], dict[str, dict], list[dict]]:
    """Pack each chosen row into ``staged``: the files' bytes, the row each file is of, and the
    rows packed. A chosen row with nothing to pack is said in ``skipped``."""
    files: dict[str, bytes] = {}
    owner: dict[str, dict] = {}
    packed: list[dict] = []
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
        stage = PackStage(row["folder"])
        stage.save(knobs, output, force=True, animations=_animations(row, stage.paths))
        for path in sorted(output.parent.glob(output.stem + ".*")):
            rel = path.relative_to(staged).as_posix()
            files[rel] = path.read_bytes()
            owner[rel] = row
        packed.append(row)
    return files, owner, packed


def _written_by_sheet(
    done: Wrote, owner: dict[str, dict], packed: list[dict], skipped: list[dict]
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


def _write_manifest(target: GameFolder, packed: list[dict], opts: dict) -> str:
    """``assets.json`` with the packed sheets merged into what the game already has."""
    path = target.root / MANIFEST
    try:
        existing = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError):
        existing = {}
    if not isinstance(existing, dict):
        existing = {}
    # Written over even when the game changed it: the merge already keeps every entry this export
    # does not make. Through the folder, so its ledger knows the file like the sheets beside it.
    text = manifest_text(_manifest(existing, packed, opts))
    target.write(FileSet(files={MANIFEST: text.encode("utf-8")}, primary=MANIFEST), "replace")
    return str(path)
