"""What a frame set holds on disk and what removing it deletes, for any project's folder.

The set bar asks this of the open project; the frame sets place asks it of every known
project, open or not, so it works from a folder and its output root rather than a Studio.
"""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING, cast
from uuid import uuid4

from sprite_workbench import versions
from sprite_workbench import work as kept_work
from sprite_workbench.compose import ANIM
from sprite_workbench.web.errors import Exists, Missing
from workbench_events import Removed
from workbench_fs import read_text_shared, write_atomic

from .. import frameset
from ..events import EventLog
from ..set_rows import SetRows
from ..sources import norm_file
from . import sheets
from .carried import carried

if TYPE_CHECKING:
    from ..catalog.repository.framesets import SetRow
    from .registry import KnownFolder, Registry


def _of_another(file: str, name: str, others: set[str]) -> bool:
    """Whether ``file`` (``<name>.<rest>``) is another set's or sheet's, whose name starts with
    ``name.`` (set names may hold dots: ``fox`` and ``fox.2``)."""
    return any(o != name and len(o) > len(name) and file.startswith(o + ".") for o in others)


def named_files(folder: Path, name: str, others: set[str]) -> list[Path]:
    """The files of ``folder`` (``sheets/``, ``anims/``) the name ``name`` starts: a sheet's
    picture, atlas and engine files, or its animations (``<sheet>.<animation>.<ext>``), not
    another's whose name starts ``name.``. ``others`` are the game's set names; every sheet's
    name is added."""
    if not folder.is_dir():
        return []
    taken = set(others) | sheets.names(folder.parent)
    return [
        f
        for f in sorted(folder.iterdir())
        if f.is_file()
        and f.name != sheets.OWNERS
        and f.name.startswith(name + ".")
        and not _of_another(f.name, name, taken)
    ]


def _keyed_paths(root: Path, name: str) -> dict[str, list[Path]]:
    """The paths under ``root`` the stages key by the set's (or a sheet's) name ``name``, by
    kind: whether they are there or not."""
    return {
        # Every version after the set's own frames (and picks kept from before versions).
        "versions": [versions.root_of(root, name), root / "picked" / name],
        "cutouts": [root / "cutouts" / name],
        # Compose's scene of the set (its layers file, the pictures dropped on it, its drawn
        # cache) and the pictures added to its sheets in pack.
        "scenes": [root / "compose" / f"{name}{end}" for end in (".json", "-images", "-drawn")],
        "pictures": [root / "pack" / f"{name}-pictures"],
    }


def outputs(
    output_root: Path, name: str, others: Iterable[str] = (), set_id: str | None = None
) -> dict[str, list[Path]]:
    """What the stages wrote for a set, by kind: they key their folders by the set's name, and
    its sheets' (``services/sheets.py``: its own and the ones started from it) by theirs.
    ``others`` are the game's set names, so one named ``<name>.<more>`` keeps its own; ``set_id``
    is the set's catalog id, which the sheets started from it name.

    Everything here goes with the set, so a new set of the same name starts with nothing."""
    root = Path(output_root)
    held = set(others)
    owned = sheets.of_set(root, name, set_id)
    keyed = _keyed_paths(root, name)
    found = {
        "versions": keyed["versions"],
        "cutouts": keyed["cutouts"],
        "sheets": [f for s in owned for f in named_files(root / "sheets", s, held)],
        "animations": [f for s in owned for f in named_files(root / "anims", s, held)],
        "scenes": keyed["scenes"],
        "pictures": [
            p for s in dict.fromkeys([name, *owned]) for p in _keyed_paths(root, s)["pictures"]
        ],
    }
    return {kind: [p for p in paths if p.exists()] for kind, paths in found.items()}


def set_names(folder: Path) -> set[str]:
    """The names of the sets built in ``folder``."""
    return {s["name"] for s in frameset.list_sets(folder)}


def older_versions(output_root: Path, name: str, *, keep_current: bool = True) -> list[Path]:
    """The folders of the set's versions after its first: with ``keep_current``, not the ones the
    set's versions protect (the current, the one edit works on, what the current pick was made
    from): what a prune may clear away. Read without reading a set from before versions in."""
    held = versions.stored(output_root, name)
    if held is None:
        return []
    kept = versions.protected(held) if keep_current else {1}
    root = versions.root_of(output_root, name)
    return [root / str(v["n"]) for v in held["versions"] if v["n"] not in kept]


def _legacy_picks(folder: Path) -> bool:
    """Whether picks saved before versions are there (one version, read in on next opening)."""
    return folder.is_dir() and _files([folder]) > 0


def _files(paths: list[Path]) -> int:
    return sum(frameset.picture_count(p) if p.is_dir() else 1 for p in paths)


def path_bytes(path: Path) -> int:
    """A file's size, or everything under a folder; 0 for a path that is not there."""
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def footprint(folder: Path, output_root: Path, name: str) -> dict:
    """What removing a set would delete, for the page to say before it asks. ``frameset.missing`` if
    none."""
    frames = len(frameset.read_set(folder, name)["frames"])
    found = outputs(output_root, name, set_names(folder), SetRows(folder).id_of(name))
    return {
        "name": name,
        "frames": frames,
        # Picks kept from before versions are one version, read in when the set is next opened.
        "versions": len(older_versions(output_root, name, keep_current=False))
        or int(_legacy_picks(Path(output_root) / "picked" / name)),
        "cutouts": _files(found["cutouts"]),
        # Frames edit keeps hand work for, beside the cutouts (and gone with them).
        "hand_work": sum(kept_work.frames_kept(p) for p in found["cutouts"]),
        # The pictures: not the atlas or an engine's files beside each.
        "sheets": sum(p.suffix == ".png" for p in found["sheets"]),
        "animations": sum(p.suffix != ".json" for p in found["animations"]),
        "scenes": sum(p.suffix == ".json" for p in found["scenes"]),
        # The pictures a person added: on the sheet in pack, on the scene in compose.
        "pictures": _files(
            [*found["pictures"], *(p for p in found["scenes"] if p.name.endswith("-images"))]
        ),
        "made_from": [s["name"] for s in frameset.list_sets(folder) if s.get("from") == name],
        "joined_into": sheets.joined_into(output_root, name),
        "bytes": disk_bytes(folder, output_root, name),
    }


def disk_bytes(folder: Path, output_root: Path, name: str) -> int:
    """What the set and everything the stages built from it take on disk."""
    held = [
        frameset.set_path(folder, name),
        *(
            p
            for paths in outputs(
                output_root, name, set_names(folder), SetRows(folder).id_of(name)
            ).values()
            for p in paths
        ),
    ]
    return sum(path_bytes(p) for p in held if p.exists())


def breakdown(folder: Path, output_root: Path, name: str) -> dict[str, int]:
    """Bytes a set takes, by what holds them: its own frames and each stage's output."""
    found = outputs(output_root, name, set_names(folder), SetRows(folder).id_of(name))
    return {
        "frames": path_bytes(frameset.set_path(folder, name))
        if frameset.set_path(folder, name).exists()
        else 0,
        "versions": sum(path_bytes(p) for p in found["versions"]),
        "cutouts": sum(path_bytes(p) for p in found["cutouts"]),
        # A sheet's added pictures count with the sheet, a composed scene with the animations.
        "sheets": sum(path_bytes(p) for p in [*found["sheets"], *found["pictures"]]),
        "animations": sum(path_bytes(p) for p in [*found["animations"], *found["scenes"]]),
    }


@contextmanager
def _put_away(
    folder: Path,
    output_root: Path,
    name: str,
    goes: Iterable[Path],
    moves: Iterable[tuple[Path, Path]] = (),
) -> Iterator[Path]:
    """The set ``name`` and what ``goes`` with it (paths under the output root) out of the way for
    as long as what runs inside succeeds, then deleted. Refused, for a file open in another
    program, or failed inside: all of it is back where it was. ``moves`` are carried with it and
    stay where they went. Answers the folder it all waits in, laid out as a game's (``frames/``,
    ``out/``), so the set can be read there."""
    root = Path(output_root)
    aside = root / f".removing-{uuid4().hex[:8]}"
    carry = [
        *((path, aside / "out" / path.relative_to(root)) for path in dict.fromkeys(goes)),
        *moves,
        (frameset.set_path(folder, name), frameset.set_path(aside, name)),
    ]
    try:
        with frameset.put_away(folder, name, carry):
            yield aside
    except BaseException:
        # Something that could not be put back is still here: never deleted then.
        if not any(f.is_file() for f in aside.rglob("*")):
            shutil.rmtree(aside, ignore_errors=True)
        raise
    shutil.rmtree(aside, ignore_errors=True)


def remove(folder: Path, output_root: Path, name: str) -> dict:
    """Delete a set and what the stages built from it; the answer is what went. ``frameset.missing``
    if none. One a file refuses to move for (open in another program) stays whole."""
    gone = footprint(folder, output_root, name)
    rows = SetRows(folder)
    set_id = rows.id_of(name)
    found = outputs(output_root, name, set_names(folder), set_id)
    with _put_away(folder, output_root, name, chain.from_iterable(found.values())):
        # The sheets started from it go with it: a new set of its name inherits none.
        sheets.drop_owner(output_root, name, set_id)
        # Its row stays, stamped: its links say "removed", a new set of its name is another row.
        rows.removed(name)
    return gone


def scene_counts(output_root: Path, name: str) -> tuple[int, int]:
    """The composed scene the set ``name`` has (0 or 1), and how many pictures were dropped on it."""
    document, pictures, _ = _keyed_paths(Path(output_root), name)["scenes"]
    return int(document.is_file()), _files([pictures]) if pictures.is_dir() else 0


def scene_moves(output_root: Path, name: str, into: str) -> list[tuple[Path, Path]] | None:
    """The composed scene of the set ``name`` (its layers file, the pictures dropped on it), each
    file with where it goes as the set ``into``'s; [] when ``name`` has none, None when ``into``
    has a scene of its own, so it cannot move. Its drawn cache is drawn again."""
    olds, news = (_keyed_paths(Path(output_root), n)["scenes"][:2] for n in (name, into))
    moves = [(old, new) for old, new in zip(olds, news, strict=True) if old.exists()]
    return None if moves and any(new.exists() for new in news) else moves


def folded_moves(
    folder: Path, output_root: Path, name: str, into: str, numbers: Mapping[int, int]
) -> list[tuple[Path, Path]]:
    """Where the frames of the set ``name`` are once it is folded into ``into``: each version's
    folder with the one of its number there (``numbers``), and its picks and cutouts from before
    versions as a rename moves them. What names a folder (an atlas) is repointed by these."""
    root = Path(output_root)

    def frames(set_name: str, n: int) -> Path:
        own = frameset.set_path(folder, set_name)
        return own if n == 1 else versions.root_of(root, set_name) / str(n)

    olds, news = _keyed_paths(root, name), _keyed_paths(root, into)
    return [
        *((frames(name, n), frames(into, there)) for n, there in numbers.items()),
        (olds["versions"][1], news["versions"][1]),
        *zip(olds["cutouts"], news["cutouts"], strict=True),
    ]


@contextmanager
def folding(folder: Path, output_root: Path, name: str, into: str) -> Iterator[tuple[Path, Path]]:
    """The set ``name`` out of the way while it is folded into the set ``into`` (A1), before
    anything else changes, so a file of it open in another program stops the fold with nothing
    done: its frames, versions and cutouts, and its scene, which is ``into``'s when that has none.
    Answers its frames' folder and the output root they are read from meanwhile; all of it is
    deleted once what runs inside is done, and back when that fails."""
    root = Path(output_root)
    keyed = _keyed_paths(root, name)
    scene = scene_moves(root, name, into) or []
    moving = {old for old, _ in scene}
    goes = [*keyed["versions"], *keyed["cutouts"], *keyed["scenes"]]
    goes = [path for path in goes if path.exists() and path not in moving]
    with _put_away(folder, root, name, goes, scene) as aside:
        yield frameset.set_path(aside, name), aside / "out"


def hand_over_folded(
    folder: Path, output_root: Path, name: str, into: SetRow, moves: list[tuple[Path, Path]]
) -> list[str]:
    """What the set ``name`` had is the set ``into``'s once it was folded into it (``folding``);
    ``moves`` say where its frames are now (``folded_moves``): its sheets (its own and the ones
    started from it) become that set's, kept with their animations and added pictures, and what
    names it on disk (atlases, animation records, scenes) names ``into``, as a rename does. Its
    row is stamped removed. Answers the sheets that moved."""
    rows, root = SetRows(folder), Path(output_root)
    moved = sheets.of_set(root, name, rows.id_of(name))
    for sheet in moved:
        sheets.record_owner(root, sheet, into["id"])
    renamed_outputs(root, {name: into["name"]}, moves)
    rows.removed(name)
    return moved


# ---- renaming ------------------------------------------------------------------------------

# The folders under the output root whose files a set's name starts (``<name>.png``, ``<name>.gif``,
# an engine's ``<name>.tres``), and the files written as JSON there.
_NAMED_FILES = ("sheets", "anims")
_REWRITTEN = ("sheets", "anims", "compose")
# What a sheet's knobs keep by set: ``{set: [its files]}``.
_BY_SET = ("frame_order", "left_out")


def _renamed_ref(ref: str, names: dict[str, str]) -> str:
    """What a ``set`` names (a set, or one's sheet animation, ``anim:<set>:<name>``, in a scene)
    with the set by its new name. ``anim:<name>`` is the open sheet's and names no set."""
    if ref.startswith(ANIM) and ":" in ref[len(ANIM) :]:
        owner, animation = ref[len(ANIM) :].rsplit(":", 1)
        return f"{ANIM}{names.get(owner, owner)}:{animation}"
    return names.get(ref, ref)


def renamed_sets(
    value: object, names: dict[str, str], repoint: Callable[[str], str] | None = None
) -> object:
    """A stage's JSON (a sheet's atlas or knobs, an animation's record, a composed scene) with
    the sets in ``names`` called by their new names wherever one is named: a ``set``
    (``_renamed_ref``), a key of ``frame_order`` or ``left_out``. ``repoint`` changes any other
    text, a path to what moved."""
    if isinstance(value, list):
        return [renamed_sets(row, names, repoint) for row in cast("list[object]", value)]
    if isinstance(value, str):
        return repoint(value) if repoint is not None else value
    if not isinstance(value, dict):
        return value
    out: dict[str, object] = {}
    for key, inner in cast("dict[str, object]", value).items():
        if key == "set" and isinstance(inner, str):
            out[key] = _renamed_ref(inner, names)
        elif key in _BY_SET and isinstance(inner, dict):
            order = cast("dict[str, object]", inner)
            out[key] = {names.get(n, n): renamed_sets(f, names, repoint) for n, f in order.items()}
        else:
            out[key] = renamed_sets(inner, names, repoint)
    return out


def repointer(base: Path, moves: list[tuple[Path, Path]]) -> Callable[[str], str]:
    """``repoint(text)``: a path (absolute, or from ``base``) into something in ``moves`` as a
    path to where it went, written as it was (absolute stays absolute); a moved file's bare
    name (an atlas's ``image``) as its new name; any other text as it is."""
    olds = [(norm_file(old), Path(new)) for old, new in moves]
    # Files only: a folder's bare name is the set's name, which may also be an animation's.
    names = {old.name: new.name for old, new in moves if old.parent == new.parent and new.is_file()}

    def repoint(text: str) -> str:
        if text in names:
            return names[text]
        if "/" not in text and "\\" not in text:
            return text
        absolute = os.path.isabs(text)
        full = norm_file(text if absolute else Path(base) / text)
        for old, new in olds:
            if full == old or full.startswith(old + os.sep):
                moved = str(new) + full[len(old) :]
                return moved if absolute else Path(os.path.relpath(moved, base)).as_posix()
        return text

    return repoint


def _taken_by_another(old: Path, new: Path) -> bool:
    """Whether ``new`` is a file or folder of its own, not ``old`` under another case (a change
    of case where the file system does not tell case apart)."""
    if not new.exists():
        return False
    try:
        return not new.samefile(old)
    except OSError:
        return True


def rename_moves(
    output_root: Path, name: str, to: str, others: set[str]
) -> list[tuple[Path, Path]]:
    """What the stages wrote for the set ``name``, each with where it goes as ``to``'s: the folders
    keyed by its name, and every file of ``sheets/`` and ``anims/`` its name starts (the sheet,
    its atlas and engine files, the animations). ``others`` are the game's set names."""
    root = Path(output_root)
    olds, news = _keyed_paths(root, name), _keyed_paths(root, to)
    pairs = [pair for kind in olds for pair in zip(olds[kind], news[kind], strict=True)]
    for kind in _NAMED_FILES:
        folder = root / kind
        pairs += [
            (f, folder / (to + f.name[len(name) :])) for f in named_files(folder, name, others)
        ]
    return [(old, new) for old, new in pairs if old.exists()]


def moved_output(output_root: Path, name: str, to: str) -> Callable[[str], str]:
    """``moved(path)``: a file of ``sheets/`` or ``anims/`` the set ``name`` starts (a library
    entry kept as the project's own output) as where `rename` put it; any other path as it is."""
    folders = {norm_file(Path(output_root) / kind) for kind in _NAMED_FILES}

    def moved(path: str) -> str:
        file = Path(path)
        if norm_file(file.parent) in folders and file.name.startswith(name + "."):
            return str(file.with_name(to + file.name[len(name) :]))
        return path

    return moved


def renamed_folders(folder: Path, output_root: Path, name: str, to: str) -> list[tuple[Path, Path]]:
    """Where the frames of the set ``name`` and its own sheet are, now that it is called ``to``:
    what a copy of a sheet kept elsewhere names (``copies_renamed``)."""
    root, home = Path(output_root), frameset.frames_root(folder)
    olds, news = _keyed_paths(root, name), _keyed_paths(root, to)
    return [
        (home / name, home / to),
        *(p for kind in ("versions", "cutouts") for p in zip(olds[kind], news[kind], strict=True)),
        (root / "sheets" / f"{name}.png", root / "sheets" / f"{to}.png"),
    ]


def copies_renamed(
    files: Iterable[str],
    output_root: Path,
    labels: tuple[str, str],
    names: tuple[str, str],
    moves: list[tuple[Path, Path]],
) -> dict[str, str]:
    """The library folder's copies ``files`` of the sheets and animations of a set renamed
    (``names``: its old and new name) follow it: each is called ``<label>-<file>``, so it goes,
    with what is beside it, to the name the next save of it looks for, and its atlas names the set
    and its folders (``moves``) as they are now, so that save knows it for its own. ``labels`` are
    the game's, before and after (an unlisted game goes by the set's name). A copy whose new name
    is taken, or that is open in another program, keeps its name. Answers where each file went, by
    ``norm_file``."""
    (label, label_now), (name, to) = labels, names
    others = sheets.names(output_root)
    went: dict[str, str] = {}
    for file in map(Path, files):
        kept_as = file.name.removeprefix(f"{label}-")
        if kept_as == file.name or not file.is_file():
            continue  # the project's own file, or one moved already for another game
        if kept_as.startswith(name + ".") and not _of_another(kept_as, name, others):
            kept_as = to + kept_as[len(name) :]
        stem = Path(f"{label_now}-{kept_as}").stem
        pairs = [
            (f, f.with_name(stem + f.name[len(file.stem) :]))
            for f in named_files(file.parent, file.stem, set())
        ]
        if stem == file.stem or not _moved_together(pairs):
            pairs = [(f, f) for f, _ in pairs]
        for old, new in pairs:
            went[norm_file(old)] = str(new)
            if new.suffix.lower() == ".json":
                rewrite_json(new, {name: to}, moves)
            elif new.suffix.lower() not in frameset.IMAGE_SUFFIXES:
                _rewrite_text(new, pairs)
    return went


def _moved_together(pairs: list[tuple[Path, Path]]) -> bool:
    """Each file renamed, or none of them: one's new name is taken, or one is open elsewhere."""
    if any(_taken_by_another(old, new) for old, new in pairs):
        return False
    try:
        with carried(pairs):
            return True
    except OSError:
        return False


def rewrite_json(file: Path, names: dict[str, str], moves: list[tuple[Path, Path]]) -> None:
    """A stage's JSON ``file`` naming the sets in ``names`` by their new names, and what is in
    ``moves`` by where it went; one that is not there, or not JSON, is left."""
    try:
        held = json.loads(read_text_shared(file))
    except (OSError, ValueError):
        return
    changed = renamed_sets(held, names, repointer(file.parent, moves))
    if changed != held:
        write_atomic(file, json.dumps(changed, indent=2))


def renamed_outputs(root: Path, names: dict[str, str], moves: list[tuple[Path, Path]]) -> None:
    """Every sheet, animation record and scene under the output root ``root`` (any set's) names
    the sets in ``names`` by their new names and what moved by where it is (``rewrite_json``)."""
    for kind in _REWRITTEN:
        held = root / kind
        for file in sorted(held.glob("*.json")) if held.is_dir() else []:
            if not (kind == "sheets" and file.name == sheets.OWNERS):
                rewrite_json(file, names, moves)


def _rewrite_text(file: Path, moves: list[tuple[Path, Path]]) -> None:
    """An engine's file beside a moved sheet names the sheet's picture by its file name."""
    try:
        text = read_text_shared(file)
    except (OSError, ValueError):
        return  # a picture, or not text
    swapped = text
    for old, new in moves:
        if old.parent == file.parent:
            swapped = swapped.replace(old.name, new.name)
    if swapped != text:
        write_atomic(file, swapped)


def _renamed_in_sets(folder: Path, name: str, to: str) -> None:
    """The other sets that name ``name`` as what they were made from, or a frame of it
    (``mirrored_from``, ``derived_from``, ``copied_from``: ``<set>/<file>``), name ``to``."""

    def renamed(manifest: dict[str, object]) -> None:
        source = manifest.get("source")
        if isinstance(source, dict) and source.get("set") == name:
            source["set"] = to
        for frame in cast("list[dict[str, object]]", manifest.get("frames") or []):
            for key in ("mirrored_from", "derived_from", "copied_from"):
                value = frame.get(key)
                if isinstance(value, str) and value.startswith(name + "/"):
                    frame[key] = to + value[len(name) :]

    for other in frameset.list_sets(folder):
        if other["name"] == to:
            continue
        try:
            frameset.update_manifest(folder, other["name"], renamed)
        except Missing:
            continue


def rename(folder: Path, output_root: Path, name: str, to: str) -> dict:
    """Give a set a new name, and everything the stages wrote for it with it: its picks, cutouts,
    sheet, animations, scene and added pictures move, and what names the set on disk (its own
    and the other sheets' atlases, scenes and animation records, the sets made from it) names
    the new one. The answer is the new name, the old one and how many outputs moved.

    Refused before anything moves: a bad or taken name (a set's, or a sheet's), or output of an earlier set of the new
    name still there. One a file refuses to move for (open in another program) moves nothing."""
    name, to = frameset.clean_name(name), frameset.clean_name(to)
    others = {s["name"] for s in frameset.list_sets(folder)}
    root = Path(output_root)
    sheets.refuse_set_name(root, to)
    moves = rename_moves(root, name, to, others)
    if any(_taken_by_another(old, new) for old, new in moves):
        raise Exists(
            "frameset.outputs_taken",
            "work saved for an earlier set called {name} is still there; remove it first",
            name=to,
        )
    with carried(moves):
        to = frameset.rename_set(folder, name, to)
    # One column: every link names the row's id, so none of them moves.
    SetRows(folder).renamed(name, to)
    everything = [(frameset.frames_root(folder) / name, frameset.frames_root(folder) / to), *moves]
    names = {name: to}
    # The sheets named apart from their set: their owners file names it.
    sheets.renamed_owners(root, names)
    renamed_outputs(root, names, everything)
    for _, new in moves:
        if new.is_file() and new.suffix.lower() not in (".json", *frameset.IMAGE_SUFFIXES):
            _rewrite_text(new, moves)
    _renamed_in_sets(folder, name, to)
    return {"name": to, "was": name, "moved": len(moves)}


def project_root(project: KnownFolder) -> Path:
    """Where a known project's stages write: its own output root, else out/ in its folder."""
    return Path(project.get("output_root") or Path(project["path"]) / "out")


def remove_in(registry: Registry, p: KnownFolder, name: str) -> dict[str, object]:
    """Delete a set and what the stages built from it in a known project: through its studio
    when it is open, straight to the folder when it is not."""
    studio = registry.studio_at(p["path"])
    if studio is not None:
        return studio.remove_set(name)
    gone = remove(Path(p["path"]), project_root(p), name)
    EventLog(Path(p["path"])).record(Removed(set=name, frames=gone["frames"]))
    return gone
