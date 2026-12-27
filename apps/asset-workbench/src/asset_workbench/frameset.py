"""Frame sets: the renders chosen for the build half, copied into a folder.

A set is ``<project>/frames/<name>/`` holding ``frame_000.png`` and so on, the
folder sprite-workbench's stages read, plus ``frameset.json`` recording where
every frame came from (render id, seed, prompt, size, marks). The renders
themselves are never touched: a set is a copy, so deleting or replacing one
cannot lose a render, and a render can be in any number of sets.

Building is the hand-off between the two halves, so it is strict about what it
overwrites. A name already used is refused unless the caller says what to do
about it: ``add`` appends, ``replace`` swaps the whole set (the old one kept
until the new one is complete), ``new`` insists on a fresh name.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import threading
from collections.abc import Callable, Iterable, Iterator
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import NotRequired, TypedDict

from PIL import Image

from frame_sequencer import own_name
from sprite_workbench import anchors, operations
from sprite_workbench.web.errors import Exists, Invalid, Missing
from workbench_fs import current, name_problem, read_json, read_text_shared, same_name, write_atomic

from .services.carried import carried

FRAMES_DIR = "frames"
MANIFEST = "frameset.json"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}

ORDERS = ("given", "prompt", "seed")
MODES = ("new", "add", "replace")
FLIPS = ("horizontal", "vertical")

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}")


# Folders the builder makes beside a set; a set called "x.building" would be wiped
# when "x" is built.
_STAGING = (".building", ".replaced", ".extracting", ".removing")


def clean_name(name: object) -> str:
    """A set name that is safe as a folder name on every platform."""
    if not isinstance(name, str) or not _NAME.fullmatch(name.strip()):
        raise Invalid(
            "frameset.bad_name",
            "a set name is 1-64 letters, digits, spaces, dots, dashes or underscores, "
            "starting with a letter or digit",
        )
    cleaned = name.strip()
    # What Windows takes for something else (a device name, a trailing dot) is refused on
    # every system, so a game moves between them.
    if cleaned.endswith(_STAGING) or name_problem(cleaned) is not None:
        raise Invalid(
            "frameset.name_reserved", "set name {name!r} is reserved; pick another", name=cleaned
        )
    return cleaned


def natural_key(name: str) -> list:
    """Sort key putting frame_2 before frame_10."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def slug(name: str, room: int = 40) -> str:
    """A set-name stem from any text, e.g. the name of a folder opened as a set:
    what a name may not hold becomes a dash, and it is cut to leave room for a suffix."""
    text = re.sub(r"[^A-Za-z0-9 _.-]+", "-", name).strip(" .-_")
    return (text[:room].rstrip(" .-_")) or "set"


def image_files(folder: Path) -> list[Path]:
    """A folder's images in natural order (frame_2 before frame_10). Raises OSError when
    the folder cannot be listed."""
    return sorted(
        (f for f in Path(folder).iterdir() if f.suffix.lower() in IMAGE_SUFFIXES and f.is_file()),
        key=lambda f: natural_key(f.name),
    )


def picture_count(folder: Path) -> int:
    """How many images a folder holds, by suffix as :func:`image_files` reads them. Raises
    OSError when the folder cannot be listed."""
    return sum(
        1 for f in Path(folder).iterdir() if f.suffix.lower() in IMAGE_SUFFIXES and f.is_file()
    )


def folder_frames(folder: Path) -> list[dict]:
    """The frames of a folder opened as a set, which has no manifest: its images in
    natural order, each recording only its file name."""
    return [
        {
            "file": f.name,
            "render_id": None,
            "seed": None,
            "prompt": "",
            "prompt_index": None,
            "starred": False,
            "source_file": f.name,
        }
        for f in image_files(folder)
    ]


def frames_root(project: Path) -> Path:
    return Path(project) / FRAMES_DIR


def set_path(project: Path, name: str) -> Path:
    return frames_root(project) / clean_name(name)


def case_twin(project: Path, name: str) -> str | None:
    """The set whose name differs from ``name`` only by case (``Hero`` for ``hero``), or None:
    one folder on Windows and macOS, two on Linux, so a game holding both would not move."""
    root = frames_root(project)
    if not root.is_dir():
        return None
    return next(
        (
            folder.name
            for folder in sorted(root.iterdir())
            if folder.name != name
            and same_name(folder.name, name)
            and folder.is_dir()
            and folder.suffix not in _STAGING
        ),
        None,
    )


def refuse_case_twin(project: Path, name: str, own: str | None = None) -> None:
    """``frameset.exists`` when another set's name differs from ``name`` only by case; ``own``
    is the set being renamed, which may change the case of its own name."""
    twin = case_twin(project, name)
    if twin is not None and twin != own:
        raise Exists(
            "frameset.exists", "a set called {name} already exists in this project", name=twin
        )


def read_set(project: Path, name: str) -> dict:
    """One set's manifest. ``frameset.missing`` when there is no such set."""
    held = read_json(set_path(project, name) / MANIFEST)
    if not held:
        raise Missing("frameset.missing", "no frame set {name}", name=name)
    return held


def as_built(project: Path, name: str, folder: Path) -> dict[str, object]:
    """The set ``name`` (its frames in ``folder``) as a build answers a set: its manifest with
    where it is and no notes; a folder opened as a set, which has none, as one made of it now."""
    try:
        manifest = read_set(project, name)
    except Missing:
        manifest = dict(_manifest(name, folder_frames(folder), "given", None, None))
    return {**manifest, "path": str(folder), "notes": []}


def update_manifest(
    project: Path, name: str, change: Callable[[dict[str, object]], dict[str, object] | None]
) -> dict[str, object]:
    """Fold ``change(manifest)`` into the set ``name``'s manifest, under the project's set lock:
    it answers the new manifest, or None when it changed the one handed in. Written only when
    something changed; the manifest as it is now. ``frameset.missing`` when there is no such set."""
    with _lock_for(project):
        held = read_set(project, name)
        changed: dict[str, object] = copy.deepcopy(held)
        result = change(changed)
        changed = changed if result is None else result
        if changed != held:
            write_atomic(set_path(project, name) / MANIFEST, json.dumps(changed, indent=2))
        return changed


def _origin(source: dict) -> str | None:
    """The name of what a set's frames were taken from, for one taken in bulk: the clip's or
    the folder's (the assets' *by source*, build places rethink canvas 2026-11-17, B)."""
    path = source.get("path") if source.get("kind") in ("video", "folder") else None
    return Path(str(path)).name if path else None


# A set as the listings answer it: its name, folder and frame count, when it was made and changed,
# the set it was made from ("from", a keyword, hence the call form), and how. A folder of frames a
# project was opened on is listed as ``external``, without kind or origin.
ListedSet = TypedDict(
    "ListedSet",
    {
        "name": str,
        "path": str,
        "count": int,
        "created": str | None,
        "updated": str | None,
        "from": str | None,
        "kind": NotRequired[str],
        "origin": NotRequired[str | None],
        "external": NotRequired[bool],
    },
)


def list_sets(project: Path) -> list[ListedSet]:
    """Every set in the project, newest first, with what the page needs."""
    lock = _lock_for(project)
    # Held, a ``.replaced`` folder is a set being swapped now, not what a crash left.
    if lock.acquire(blocking=False):
        try:
            recover_sets(project)
        finally:
            lock.release()
    root = frames_root(project)
    if not root.is_dir():
        return []
    found: list[ListedSet] = []
    for folder in sorted(root.iterdir()):
        manifest = folder / MANIFEST
        # A staging folder is a build, extract or removal in flight, or its leftover.
        if folder.suffix in _STAGING:
            continue
        if not folder.is_dir() or not manifest.is_file():
            continue
        try:
            data = json.loads(read_text_shared(manifest))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        found.append(
            {
                "name": folder.name,
                "path": str(folder),
                "count": len(data.get("frames", [])),
                "created": data.get("created"),
                "updated": data.get("updated"),
                # What it was made from, when it was made from another set.
                "from": (data.get("source") or {}).get("set"),
                # How: "video", "folder", a derivation ("mirror", "resize", ...), or
                # "renders" for one built from chosen renders.
                "kind": (data.get("source") or {}).get("kind") or "renders",
                # The file or folder its frames were taken from (a clip, a folder), by name.
                "origin": _origin(data.get("source") or {}),
            }
        )
    return sorted(found, key=lambda s: s.get("updated") or s.get("created") or "", reverse=True)


def build_set(
    project: Path,
    renders: list[dict],
    name: str,
    *,
    order: str = "given",
    mode: str = "new",
    source: dict | None = None,
) -> dict:
    """Copy `renders` (stage image dicts) into the set `name`.

    Returns the manifest plus ``path`` and ``notes``: remarks about what the
    caller might not expect (frames of different sizes, renders the set
    already held). Every refusal is raised before anything is written.
    ``source`` is where the whole set came from, when the renders were made
    from another set (an edit of it).
    """
    name = clean_name(name)
    if order not in ORDERS:
        raise Invalid(
            "frameset.order_unknown", "order must be one of {allowed}", allowed=", ".join(ORDERS)
        )
    if not renders:
        raise Invalid("frameset.nothing_picked", "pick at least one image to build from")
    entries: list[Entry] = [
        {
            "source": Path(render["file"]),
            "key": render["id"],
            "meta": {
                "render_id": render["id"],
                "seed": render.get("seed"),
                "prompt": render.get("prompt", ""),
                "prompt_index": render.get("prompt_index"),
                "starred": bool(render.get("starred")),
            },
        }
        for render in _ordered(renders, order)
    ]
    return _write_set(project, name, entries, "render_id", mode=mode, order=order, source=source)


def import_set(
    project: Path,
    files: list[Path],
    name: str,
    *,
    source: dict,
    mode: str = "new",
) -> dict:
    """Copy plain image files (a folder's, or a video's decoded frames) into a set.

    The same refusals and the same swap as `build_set`; the frames just carry
    no render, only where each file came from, and the manifest says where the
    whole set came from.
    """
    name = clean_name(name)
    if not files:
        raise Invalid("frameset.no_images", "there are no images to build a set from")
    entries: list[Entry] = [
        {
            "source": Path(file),
            "key": f"{source.get('path', '')}|{Path(file).name}",
            "meta": {
                "render_id": None,
                "seed": None,
                "prompt": "",
                "prompt_index": None,
                "starred": False,
                "source_file": f"{source.get('path', '')}|{Path(file).name}",
            },
        }
        for file in files
    ]
    return _write_set(
        project, name, entries, "source_file", mode=mode, order="given", source=source
    )


# What a frame copied into another set does not take: its file and size are the copy's own, and
# a manifest written before frames derived their tags kept them (a frame's tags are its render's,
# read when it is packed: ``gallery.frame_tags``).
_NOT_COPIED = ("file", "size", "tags")


def frame_records(frames: Iterable[Frame]) -> Callable[[str], Frame]:
    """What the manifest rows ``frames`` of a set record, asked by the file name of a frame of any
    of its versions: a version keeps its frames' names, but may hold them as PNGs, or (put in
    order) with their place before the name (``003_frame_007.png``). Empty for a frame the
    manifest does not know."""
    rows: dict[str, Frame] = {}
    for frame in frames:
        file = str(frame["file"])
        rows[Path(file).stem] = rows[file] = frame

    def recorded(name: str) -> Frame:
        key: str | None = name if name in rows else Path(name).stem
        while key is not None and key not in rows:
            key = own_name(key)
        return {} if key is None else rows[key]

    return recorded


def _copied(recorded: Frame) -> Frame:
    """What a frame copied into another set takes of what its source's ``recorded``."""
    return {k: v for k, v in recorded.items() if k not in _NOT_COPIED}


def mirror_set(
    project: Path,
    source: str,
    name: str,
    *,
    flip: str = "horizontal",
    mode: str = "new",
    folder: Path | None = None,
    files: list[Path] | None = None,
) -> dict:
    """A copy of the set `source` with every frame flipped, as the set `name`.

    A right-facing walk becomes a left-facing one. Each frame keeps what it
    records (render, seed, prompt, marks) and says which frame it mirrors;
    the manifest says which set it was mirrored from. `folder` is where the
    frames are when the set is a folder opened as one: no manifest, and a
    name that need not be one this app would give a set. `files` flips those
    pictures instead of the set's own frames (a version of it), each keeping
    what the frame of its name records.
    """
    if flip not in FLIPS:
        raise Invalid(
            "frameset.flip_unknown", "flip must be one of {allowed}", allowed=", ".join(FLIPS)
        )
    name = clean_name(name)
    try:
        source = clean_name(source)
        held = read_set(project, source)
        folder = set_path(project, source)
    except (KeyError, ValueError):
        if folder is None:
            raise Missing("frameset.missing", "no frame set {name}", name=source) from None
        held = {"frames": folder_frames(folder), "order": "given"}
    if name == source:
        raise Invalid("frameset.mirror_same_name", "a mirrored copy needs a name of its own")
    recorded = frame_records(held["frames"])
    pictures = files if files is not None else [folder / frame["file"] for frame in held["frames"]]
    entries: list[Entry] = [
        {
            "source": picture,
            "key": f"{source}/{picture.name}",
            "flip": flip,
            "meta": {
                **_copied(recorded(picture.name)),
                "mirrored_from": f"{source}/{picture.name}",
            },
        }
        for picture in pictures
    ]
    return _write_set(
        project,
        name,
        entries,
        "mirrored_from",
        mode=mode,
        order=held.get("order", "given"),
        source={"kind": "mirror", "set": source, "flip": flip},
    )


def duplicate_set(
    project: Path, source: str, name: str, *, mode: str = "new", files: list[Path] | None = None
) -> dict[str, object]:
    """An unchanged copy of the set `source` as the set `name` (``mode`` as building takes it).

    Frames keep everything they record; the manifest says which set it was copied
    from, which is also what makes the page offer "from <set>" on the copy. ``files`` copies
    those pictures instead of the set's own frames (a version of the set: its picks, its
    cutouts), each keeping what the frame of its name records.
    """
    name = clean_name(name)
    source = clean_name(source)
    if name == source:
        raise Invalid("frameset.copy_same_name", "a copy needs a name of its own")
    held = read_set(project, source)
    folder = set_path(project, source)
    recorded = frame_records(held["frames"])
    pictures = files if files is not None else [folder / frame["file"] for frame in held["frames"]]
    entries: list[Entry] = [
        {
            "source": picture,
            "key": f"{source}/{picture.name}",
            "meta": {
                **_copied(recorded(picture.name)),
                "copied_from": f"{source}/{picture.name}",
            },
        }
        for picture in pictures
    ]
    return _write_set(
        project,
        name,
        entries,
        "copied_from",
        mode=mode,
        order=held.get("order", "given"),
        source={"kind": "copy", "set": source},
    )


@contextmanager
def put_away(project: Path, name: str, moves: list[tuple[Path, Path]]) -> Iterator[None]:
    """The set `name` out of its place for as long as what runs inside succeeds: ``moves`` say
    where its folder goes, and what the stages built from it, which only the caller knows. All of
    it goes or, when one is refused (a file open in another program), none (``carried``); what was
    carried away is the caller's to delete. A staging or retired folder beside the set goes too.

    KeyError when there is no such set.
    """
    name = clean_name(name)
    folder = set_path(project, name)
    with ExitStack() as held:
        with _lock_for(project):
            recover_sets(project)
            if not (folder / MANIFEST).is_file():
                raise Missing("frameset.missing", "no frame set {name}", name=name)
            held.enter_context(carried(moves))
        yield
    for leftover in (".building", ".replaced", ".removing"):
        shutil.rmtree(folder.with_name(folder.name + leftover), ignore_errors=True)


def rename_set(project: Path, name: str, to: str) -> str:
    """Give the set ``name`` the name ``to``: its folder moves and its manifest says the new name.

    Missing when there is no such set, Exists when ``to`` is taken (a set, or a staging folder of
    one); a change of case only is allowed. Answers the new name, cleaned. Only the frames move;
    what the stages built for it is the caller's, as for `put_away`.
    """
    name, to = clean_name(name), clean_name(to)
    if to == name:
        raise Invalid("frameset.rename_same", "{name} is already its name", name=name)
    with _lock_for(project):
        recover_sets(project)
        folder, target = set_path(project, name), set_path(project, to)
        if not (folder / MANIFEST).is_file():
            raise Missing("frameset.missing", "no frame set {name}", name=name)
        # The same folder under another case (Windows, macOS) is a change of case, not a clash.
        same = to.lower() == name.lower() and target.exists() and target.samefile(folder)
        taken = [target, *(target.with_name(target.name + s) for s in _STAGING)]
        if not same and any(p.exists() for p in taken):
            raise Exists(
                "frameset.exists", "a set called {name} already exists in this project", name=to
            )
        refuse_case_twin(project, to, own=name)
        current().move_folder(folder, target)
        try:
            update_manifest(project, to, lambda manifest: {**manifest, "name": to})
        except BaseException:
            current().move_folder(target, folder)
            raise
    return to


# What each way of making a set from another calls the link, in the frames and the history.
# What a set can be made from another by (sprite_workbench.operations), and how the lineage
# names the source: "<role> <source>".
DERIVED = {name: operation.role for name, operation in operations.REGISTRY.items()}


def derive_set(
    project: Path,
    source: str,
    name: str,
    images: list[tuple[str, Image.Image]],
    *,
    op: str,
    detail: dict | None = None,
) -> dict:
    """A new set of ``images`` made from the set ``source``, which is left as it was.

    ``images`` pairs each picture with the name of the frame it was made from
    (the file edit read, which has its set frame's name), so a frame keeps
    what its source recorded (render, seed, prompt) and says which it came
    from; the manifest says which set and how.
    """
    if op not in DERIVED:
        raise Invalid(
            "frameset.op_unknown", "op must be one of {allowed}", allowed=", ".join(DERIVED)
        )
    name = clean_name(name)
    if name == source:
        raise Invalid(
            "frameset.derived_same_name", "a set made from another needs a name of its own"
        )
    try:
        recorded = frame_records(read_set(project, clean_name(source))["frames"])
    except (KeyError, ValueError):
        recorded = frame_records([])  # a folder of frames opened as a set records nothing
    entries: list[Entry] = [
        {
            "source": image,
            "key": f"{source}/{file}",
            "meta": {
                **{k: v for k, v in recorded(file).items() if k not in ("file", "size")},
                "derived_from": f"{source}/{file}",
            },
        }
        for file, image in images
    ]
    return _write_set(
        project,
        name,
        entries,
        "derived_from",
        mode="new",
        order="given",
        source={"kind": op, "set": source, **(detail or {})},
    )


def free_name(project: Path, wanted: str, also: Iterable[str] = ()) -> str:
    """``wanted``, or ``wanted-2``, ``wanted-3`` ... whichever no set has yet, nor is in ``also``."""
    taken = {name.casefold() for name in [*(s["name"] for s in list_sets(project)), *also]}
    name, n = wanted, 1
    while name.casefold() in taken or set_path(project, name).exists():
        n += 1
        name = f"{wanted}-{n}"
    return name


# One writer at a time per project: the check that a name is free, the staging folder
# beside it and the swap into place are separate steps, and two builds of one name
# (or an import beside a build) would wipe each other's staging folder.
_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(project: Path) -> threading.RLock:
    key = str(Path(project).resolve())
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.RLock())


def recover_sets(project: Path) -> None:
    """Put back a set a crash left in ``<name>.replaced``.

    Replacing a set moves the old one aside before the new one moves in; stopping
    between the two leaves no set under its name, and the old one waiting here.
    """
    root = frames_root(project)
    if not root.is_dir():
        return
    for retired in root.glob("*.replaced"):
        base = retired.with_name(retired.name[: -len(".replaced")])
        if retired.is_dir() and not base.exists():
            try:
                retired.rename(base)
            except OSError:
                pass  # in use; the next listing tries again


def _write_set(
    project: Path,
    name: str,
    entries: list[Entry],
    key_field: str,
    *,
    mode: str,
    order: str,
    source: dict | None = None,
) -> dict:
    with _lock_for(project):
        recover_sets(project)
        return _write_set_locked(
            project, name, entries, key_field, mode=mode, order=order, source=source
        )


def _write_set_locked(
    project: Path,
    name: str,
    entries: list[Entry],
    key_field: str,
    *,
    mode: str,
    order: str,
    source: dict | None = None,
) -> dict:
    """The shared half of building: refusals, copy, manifest, swap into place.

    Each entry is an ``Entry``: a file to copy or a picture to save, its key and what
    its frame records; `key_field` is the frame field `add` uses to tell what the set
    already holds.
    """
    if mode not in MODES:
        raise Invalid(
            "frameset.mode_unknown", "mode must be one of {allowed}", allowed=", ".join(MODES)
        )
    destination = set_path(project, name)
    exists = destination.exists()
    if exists and mode == "new":
        raise Exists(
            "frameset.exists", "a set called {name} already exists in this project", name=name
        )
    refuse_case_twin(project, name)

    notes: list[str] = []
    previous: dict | None = None
    if exists and mode == "add":
        previous = read_set(project, name)
        entries = _fresh_entries(entries, previous["frames"], key_field, notes)

    # Built beside the destination and moved in, so a replace never leaves a
    # half-written set where a good one was.
    staging = destination.with_name(destination.name + ".building")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        held = list(previous["frames"]) if previous else []
        for frame in held:
            shutil.copy2(destination / frame["file"], staging / frame["file"])
        if held and (destination / anchors.FILE).is_file():
            shutil.copy2(destination / anchors.FILE, staging / anchors.FILE)
        frames: list[Frame] = held
        start = len(frames)
        for offset, entry in enumerate(entries):
            frames.append(_stage_frame(staging, entry, start + offset))
        _note_odd_sizes(frames, notes)
        kept = previous or {}
        manifest = _manifest(
            name,
            frames,
            order,
            kept.get("created"),
            source if source is not None else kept.get("source"),
        )
        write_atomic(staging / MANIFEST, json.dumps(manifest, indent=2))
        _swap(staging, destination)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return {**manifest, "path": str(destination), "notes": notes}


# A frame as the manifest keeps it: its ``file`` and ``size``, and whatever it records of where it
# came from (render, seed, prompt, marks, the frame it was copied, mirrored or made from), which
# differs by how the set was made and is carried along unread.
Frame = dict[str, object]


class Entry(TypedDict):
    """One frame to write: ``source``, a file to copy (turned over when ``flip`` says) or a picture
    to save as PNG; ``key``, what ``add`` tells it from the set's frames by; ``meta``, what its
    frame records."""

    source: Path | Image.Image
    key: str
    meta: dict[str, object]
    flip: NotRequired[str]


class Manifest(TypedDict):
    """A set's ``frameset.json``: its name, when it was made and changed, its order and frames,
    and where the whole set came from when it came from something."""

    name: str
    created: str
    updated: str
    order: str
    frames: list[Frame]
    source: NotRequired[dict[str, object]]


def _manifest(
    name: str,
    frames: list[Frame],
    order: str,
    created: str | None,
    source: dict[str, object] | None,
) -> Manifest:
    """The manifest of a staged set; ``created`` is the set's own when it was added to."""
    # Milliseconds, so two sets built in the same second still sort.
    now = datetime.now(UTC).isoformat(timespec="milliseconds")
    manifest: Manifest = {
        "name": name,
        "created": created or now,
        "updated": now,
        "order": order,
        "frames": frames,
    }
    if source is not None:
        manifest["source"] = source
    return manifest


def _fresh_entries(
    entries: list[Entry], held: list[Frame], key_field: str, notes: list[str]
) -> list[Entry]:
    """The ``entries`` none of the frames ``held`` is yet; refused when there are none."""
    keys = {frame.get(key_field) for frame in held}
    fresh = [e for e in entries if e["key"] not in keys]
    if len(fresh) < len(entries):
        notes.append(f"{len(entries) - len(fresh)} already in the set, so skipped")
    if not fresh:
        raise Invalid("frameset.all_present", "every one of those images is already in the set")
    return fresh


def _stage_frame(staging: Path, entry: Entry, number: int) -> Frame:
    """Write one entry into ``staging`` as frame ``number``; the frame's manifest row."""
    origin = entry["source"]
    if isinstance(origin, Image.Image):
        filename = f"frame_{number:03d}.png"
        origin.save(staging / filename)
        return {"file": filename, **entry["meta"], "size": list(origin.size)}
    filename = f"frame_{number:03d}{origin.suffix.lower() or '.png'}"
    flip = entry.get("flip")
    if flip:
        with Image.open(origin) as opened:
            turn = (
                Image.Transpose.FLIP_LEFT_RIGHT
                if flip == "horizontal"
                else Image.Transpose.FLIP_TOP_BOTTOM
            )
            opened.transpose(turn).save(staging / filename)
    else:
        shutil.copy2(origin, staging / filename)
    with Image.open(origin) as opened:
        size = list(opened.size)
    return {"file": filename, **entry["meta"], "size": size}


def _size_of(frame: Frame) -> tuple[int, ...]:
    size = frame.get("size")
    return tuple(size) if isinstance(size, list) else ()


def _note_odd_sizes(frames: list[Frame], notes: list[str]) -> None:
    """Add a note when the frames are not all one size."""
    sizes = [_size_of(frame) for frame in frames]
    if len(set(sizes)) > 1:
        commonest = _commonest(sizes)
        odd = sum(1 for size in sizes if size != commonest)
        notes.append(
            f"{odd} of {len(frames)} frames differ in size; pack will need to "
            "fit them (centre, scale or crop)"
        )


def _ordered(renders: list[dict], order: str) -> list[dict]:
    if order == "prompt":
        return sorted(
            renders,
            key=lambda r: (
                r.get("prompt_index") if r.get("prompt_index") is not None else 1 << 30,
                r.get("seed") if r.get("seed") is not None else 1 << 62,
            ),
        )
    if order == "seed":
        return sorted(
            renders, key=lambda r: r.get("seed") if r.get("seed") is not None else 1 << 62
        )
    return list(renders)


def _commonest(sizes: list[tuple[int, ...]]) -> tuple[int, ...]:
    counts: dict[tuple[int, ...], int] = {}
    for size in sizes:
        counts[size] = counts.get(size, 0) + 1
    return max(counts, key=counts.__getitem__)


def _swap(staging: Path, destination: Path) -> None:
    """Move the finished set into place, keeping the old one until then. A reader of one of its
    files holds a move up for a moment on Windows (``move_folder`` asks again)."""
    files = current()
    if not destination.exists():
        files.move_folder(staging, destination)
        return
    retired = destination.with_name(destination.name + ".replaced")
    if retired.exists():
        shutil.rmtree(retired)
    files.move_folder(destination, retired)
    try:
        files.move_folder(staging, destination)
    except BaseException:
        files.move_folder(retired, destination)
        raise
    shutil.rmtree(retired, ignore_errors=True)
