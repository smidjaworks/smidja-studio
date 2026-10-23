"""Export game assets: the catalog's finished animations, packed and written into the game's folder.

An animation of a character (or an asset) that links to a frame set is a *sheet* once the set is
packed: one png with a json atlas beside it, the pivots and boxes set in edit under each frame's
``data``, and -- for Godot or Unity -- the file that engine loads. This plans which sheets would be
written and writes them, under one id the game loads by (``knight/walk_down``), and keeps an
``assets.json`` of them. A sheet is held back, and shown as such, when its frames' height drifts
from the character's (a set never normalised), when its files are already there, or when its set
is gone; a held-back sheet can still be ticked.

A slot that names one of its sheet's animations (``walk`` on ``fox.png``) exports that animation:
its frames, in its order, at its own milliseconds and loop, read from the sheet's atlas in the
library. A slot from before sheets named animations plays every frame at the slot's fps.

Nothing outside the game folder is written: an id is made of ``a-z 0-9 _ -`` parts, so a pattern
cannot climb out of it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image
from sprite_workbench import anchors
from sprite_packer import whole_sheet
from sprite_workbench.pack import PackStage
from sprite_workbench.size import DEFAULT_FLAG

from ..studio import IMAGE_SUFFIXES
from .catalog_links import known_project, sets_of
from .character_sizes import _measures
from .registry import Registry

ENGINES = {"godot": (".tres",), "unity": (".png.meta",), "plain": ()}
# Which statuses a sheet must have reached, by the dialog's "which".
WHICH = {
    "approved": ("approved",),
    "review": ("approved", "needs_review"),
    "all": ("approved", "needs_review", "in_progress", "planned", "missing"),
}
DEFAULT_PATTERN = "{character}/{animation}_{direction}"
MANIFEST = "assets.json"
_TOKENS = ("character", "animation", "direction")
_STATE = {"approved": "approved", "needs_review": "review", "in_progress": "in progress", "planned": "planned", "missing": "missing"}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")


def make_id(pattern: str, character: str, animation: str, direction: str) -> str:
    """The id a pattern gives: its tokens filled with slugs, empty parts and separators tidied away.

    ValueError for a pattern with no token (every sheet would share one id) or an unknown ``{token}``.
    """
    used = re.findall(r"\{(\w*)\}", pattern)
    unknown = [t for t in used if t not in _TOKENS]
    if unknown:
        raise ValueError(f"id pattern has no {{{unknown[0]}}}; use {', '.join('{' + t + '}' for t in _TOKENS)}")
    if not used:
        raise ValueError("id pattern needs at least one of {character}, {animation}, {direction}")
    filled = pattern.format(character=_slug(character), animation=_slug(animation), direction=_slug(direction))
    parts = []
    for part in filled.replace("\\", "/").split("/"):
        part = re.sub(r"[^a-z0-9_-]+", "", part.lower()).strip("_-")
        # A direction left empty (a one-direction character) leaves a dangling "walk_": tidy it.
        part = re.sub(r"_{2,}", "_", part)
        if part:
            parts.append(part)
    if not parts:
        raise ValueError("id pattern gives an empty id")
    return "/".join(parts)


def _options(body: dict) -> dict:
    engine = body.get("engine") or "godot"
    if engine not in ENGINES:
        raise ValueError(f"engine must be one of {', '.join(ENGINES)}")
    which = body.get("which") or "approved"
    if which not in WHICH:
        raise ValueError(f"which must be one of {', '.join(WHICH)}")
    return {
        "engine": engine,
        "which": which,
        "pattern": (body.get("pattern") or DEFAULT_PATTERN).strip(),
        "folder": (body.get("folder") or "").strip(),
        "frame_data": body.get("frame_data", True) is not False,
        "manifest": body.get("manifest", True) is not False,
        "hold_drift": body.get("hold_drift", True) is not False,
        "replace": bool(body.get("replace")),
    }


def _frames(folder: Path) -> list[Path]:
    try:
        return sorted(f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_SUFFIXES)
    except OSError:
        return []


def _drift(folder: Path, reference: int | None) -> tuple[int, int]:
    """How far the character's height strays inside a set: (percent of the reference, the reference px).

    The reference is the character's standing height, or the set's own median when it has none."""
    heights = [m.height for m in _measures(folder) if m.height]
    if not heights:
        return 0, reference or 0
    ordered = sorted(heights)
    middle = ordered[len(ordered) // 2] if len(ordered) % 2 else round((ordered[len(ordered) // 2 - 1] + ordered[len(ordered) // 2]) / 2)
    target = reference or middle
    worst = max(abs(h - target) for h in heights)
    return round(worst * 100 / target) if target else 0, target


def _owner(snapshot: dict, animation: dict) -> tuple[str, dict | None]:
    if animation.get("character_id"):
        found = next((c for c in snapshot["characters"] if c["id"] == animation["character_id"]), None)
    else:
        found = next((a for a in snapshot["assets"] if a["id"] == animation.get("asset_id")), None)
    return (found["name"] if found else ""), found


def _sheet_animation(animation: dict, atlas_of) -> dict | None:
    """The slot's named animation on its sheet, with the frames it plays as file stems; None for
    a slot that names none, or whose sheet no longer carries it."""
    if atlas_of is None or not animation.get("anim_name") or not animation.get("sheet_ref"):
        return None
    atlas = atlas_of(animation["sheet_ref"]) or {}
    found = next((a for a in atlas.get("animations") or [] if a.get("name") == animation["anim_name"]), None)
    frames = atlas.get("frames") or []
    if found is None or not found.get("frames"):
        return None
    try:
        stems = [Path(frames[i].get("file") or frames[i]["name"]).stem for i in found["frames"]]
    except (IndexError, KeyError, TypeError):
        return None
    return {"name": found["name"], "stems": stems, "durations": [int(ms) for ms in found.get("durations") or []],
            "loop": int(found.get("loop", 0))}


def plan(snapshot: dict, registry: Registry, body: dict, only: list[str] | None = None, *, atlas_of=None) -> dict:
    """What an export with these options would write: a row per sheet, and the ``assets.json`` text.

    A row: ``animation_id``, ``id``, ``files``, ``size`` ("6 × 96 px"), ``state`` with its ``tone``
    ("ok" or "warn"), ``on`` (ticked by default) and ``exportable`` (false when there is nothing to
    pack: the set is gone, or has no frames). ``only`` names the animations ticked, which the manifest
    previews; left out, the rows the plan ticks itself. ``atlas_of(entry_id)`` reads a library
    sheet's atlas, for the slots that name one of its animations."""
    opts = _options(body)
    make_id(opts["pattern"], "a", "b", "c")  # a bad pattern fails once, before any row
    anim_types = {a["id"]: a for a in snapshot["anim_types"]}
    folder = Path(opts["folder"]) if opts["folder"] else None
    taken: dict[str, str] = {}
    rows = []
    for animation in snapshot["animations"]:
        source = animation.get("source")
        if animation["status"] not in WHICH[opts["which"]] or not source or source["kind"] != "frameset":
            continue
        owner, entity = _owner(snapshot, animation)
        kind = anim_types.get(animation["anim_type_id"], {})
        sheet_id = make_id(opts["pattern"], owner, kind.get("name", ""), animation.get("direction", ""))
        row = {
            "animation_id": animation["id"],
            "id": sheet_id,
            "owner": owner,
            "animation": kind.get("name", ""),
            "direction": animation.get("direction", ""),
            "files": [".png", ".json", *ENGINES[opts["engine"]]],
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
        named = _sheet_animation(animation, atlas_of)
        if named:
            row["sheet_animation"] = named
            row["frames_played"] = len(named["stems"])
            if named["durations"] and sum(named["durations"]):
                row["fps"] = max(1, round(len(named["durations"]) * 1000 / sum(named["durations"])))
            row["loop"] = named["loop"] == 0
        held = None
        try:
            held = next((s for s in sets_of(known_project(registry, source.get("project") or "")) if s["name"] == source["ref"]), None)
        except KeyError:
            pass
        frames = _frames(Path(held["path"])) if held else []
        if not frames:
            row.update(state="set gone" if held is None else "no frames", tone="warn", on=False, exportable=False)
            rows.append(row)
            continue
        row["folder"] = held["path"]
        row["frames"] = len(frames)
        with Image.open(frames[0]) as first:
            cell = first.size
        row["size"] = f"{len(frames)} × {cell[1]} px"
        row["cell"] = list(cell)
        percent, target = _drift(Path(held["path"]), (entity or {}).get("effective_height") if animation.get("character_id") else None)
        row["drift"] = percent
        if percent > DEFAULT_FLAG:
            row["note"] = f"frames stand up to {percent}% off {target} px"
            if opts["hold_drift"]:
                row.update(state=f"height off {percent}%", tone="warn", on=False)
        if sheet_id in taken:
            row.update(state="id taken", tone="warn", on=False, exportable=False, note=f"{taken[sheet_id]} already has this id")
        else:
            taken[sheet_id] = f"{owner} {kind.get('name', '')} {animation.get('direction', '')}".strip()
        if folder is not None and not opts["replace"] and (folder / f"{sheet_id}.png").exists() and row["on"]:
            row.update(state="exists", tone="warn", on=False)
        rows.append(row)
    rows.sort(key=lambda r: r["id"])
    return {"rows": rows, "manifest": manifest_text(_manifest({}, [r for r in rows if (r["on"] if only is None else r["animation_id"] in only)], opts)), "engine": opts["engine"]}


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
        parts = (_slug(row["owner"]) or "owner", _slug(row["animation"]) or "animation", _slug(row["direction"]) or "default")
        node = doc
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = entry
    return doc


def manifest_text(document: dict) -> str:
    """The manifest as the dialog previews it: the same text the file holds."""
    text = json.dumps(document, indent=2)
    # A pivot or a box reads better on one line than as a column of numbers.
    return re.sub(r"\[\s+(-?\d+(?:,\s+-?\d+)*)\s+\]", lambda m: "[" + ", ".join(re.split(r",\s+", m.group(1))) + "]", text)


def _animations(row: dict, paths: list[Path]) -> list[dict]:
    """The one animation an exported sheet carries, named after the slot's id: the slot's sheet
    animation where its frames are all in the set, else every frame at the slot's fps."""
    name = row["id"].rsplit("/", 1)[-1]
    named = row.get("sheet_animation")
    index = {p.stem: i for i, p in enumerate(paths)}
    if named and all(stem in index for stem in named["stems"]) and len(named["durations"]) == len(named["stems"]):
        return [{"name": name, "frames": [index[s] for s in named["stems"]], "durations": named["durations"], "loop": named["loop"]}]
    return [whole_sheet(len(paths), name, fps=row["fps"], loop=bool(row["loop"]))]


def export(snapshot: dict, registry: Registry, body: dict, only: list[str] | None = None, *, atlas_of=None) -> dict:
    """Write the sheets. ``only`` names the animations ticked (the plan's own ticks when None).

    Returns ``written`` (id, files), ``skipped`` (id, why) and the manifest's path. ValueError for
    a folder that is not there; a sheet whose files exist is skipped unless ``replace``."""
    opts = _options(body)
    if not opts["folder"]:
        raise ValueError("choose the game's folder")
    root = Path(opts["folder"])
    if not root.is_dir():
        raise ValueError(f"{root} is not a folder")
    root = root.resolve()
    rows = plan(snapshot, registry, {**body, "replace": True}, atlas_of=atlas_of)["rows"]
    chosen = {r["animation_id"] for r in rows if r["on"]} if only is None else set(only)
    written, skipped, done = [], [], []
    for row in rows:
        if row["animation_id"] not in chosen:
            continue
        if not row["exportable"]:
            skipped.append({"id": row["id"], "why": row["state"]})
            continue
        output = (root / f"{row['id']}.png").resolve()
        if root not in output.parents:
            skipped.append({"id": row["id"], "why": "outside the game folder"})
            continue
        if not opts["replace"] and output.exists():
            skipped.append({"id": row["id"], "why": "exists"})
            continue
        output.parent.mkdir(parents=True, exist_ok=True)
        knobs = {
            "mode": "grid",
            "frame_data": opts["frame_data"],
            "exports": [] if opts["engine"] == "plain" else [opts["engine"]],
        }
        stage = PackStage(row["folder"])
        stage.save(knobs, output, force=True, animations=_animations(row, stage.paths))
        files = [str(output.relative_to(root)).replace("\\", "/")]
        files += [str(p.relative_to(root)).replace("\\", "/") for p in sorted(output.parent.glob(output.stem + ".*")) if p != output]
        written.append({"id": row["id"], "files": files})
        done.append(row)
    manifest = None
    if opts["manifest"] and done:
        path = root / MANIFEST
        try:
            existing = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (OSError, ValueError):
            existing = {}
        if not isinstance(existing, dict):
            existing = {}
        path.write_text(manifest_text(_manifest(existing, done, opts)), encoding="utf-8")
        manifest = str(path)
    return {"written": written, "skipped": skipped, "manifest": manifest}
