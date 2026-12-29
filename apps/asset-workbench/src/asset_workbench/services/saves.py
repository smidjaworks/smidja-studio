"""What saving the kept images does: copy them out, record them, report.

The kept images already sit in the project's ``renders/`` folder. Saving copies
each into the library folder (when one is set) under a project-labelled name and
records a library entry; with no library folder the render itself is what the
entry points at. An image already in the library (its file, or its copy in the
library folder held by a kept entry) is skipped, and the answer says how many were: saving
the same kept images again adds nothing. Skipping rather than refusing loses nothing, since
the render is already on disk. A copy in the library folder that no kept entry holds (its
entry forgotten) is the image's again when it is the same picture; another picture under
that name is left alone and the copy takes the next free name.
"""

from __future__ import annotations

import filecmp
import uuid
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

from sprite_workbench.web.errors import Gone, Invalid
from workbench_fs import current, portable_part

from .. import clock, gallery
from ..frameset import IMAGE_SUFFIXES
from ..sources import norm_file
from ..studio import Studio
from .file_facts import file_facts
from .gallery_service import Entry, GalleryService, shown_name
from .library_keeper import LibraryKeeper, library_node, write_whole
from .references import AUDIO_SUFFIXES, reference_file, resolve_reference, store_reference
from .registry import Registry
from .settings_service import SettingsService

# The stage, how many were kept, and where they landed.
OnSave = Callable[[str, int, Path | None], None]
# How far a save has got: images done, of how many.
Report = Callable[[int, int], None]

# A file from the person's disk: its name, its bytes and its media (``image`` or ``audio``).
DiskFile = tuple[str, bytes, str]
# What a file from disk may be stored as, by media.
_DISK_MEDIA: dict[str, Collection[str]] = {"image": IMAGE_SUFFIXES, "audio": AUDIO_SUFFIXES}


# A picture to have in the library: a render (its id), a library entry (its id), a board picture
# (its stored name) or a file on the disk (a frame of a set: its path).
PickKind = Literal["render", "library", "board", "file"]
Pick = tuple[PickKind, str]


class Marks(TypedDict, total=False):
    """What a file kept from disk carries beside its name."""

    imported: bool
    tags: list[str]


class Made(TypedDict):
    """How a picture kept from bytes was made: what it was made from (history nodes, each with
    its ``role``), by which step, and the step's detail."""

    parents: list[dict]
    op: str
    detail: str | None


class Copied(TypedDict):
    """What copying another game's entries came to: how many came in, how many were here already
    and how many had no file left to copy."""

    copied: int
    already: int
    gone: int


def _stored(
    studio: Studio, uploads: list[tuple[str, bytes]], suffixes: Collection[str]
) -> list[tuple[Path, str]]:
    """Each file handed in, ``(name, bytes)``, copied into the project's references (as a board
    picture is), with the label its entry takes: the name it came by, without its suffix."""
    return [
        (
            resolve_reference(
                studio.folder, store_reference(studio.folder, data, Path(name).suffix, suffixes)
            ),
            Path(name).stem[:120],
        )
        for name, data in uploads
    ]


class SaveFlow:
    """What keeping does: a render, a board picture or a rotate's view into the library."""

    def __init__(
        self,
        registry: Registry,
        gallery_service: GalleryService,
        settings: SettingsService,
        on_save: OnSave | None = None,
    ) -> None:
        self._registry = registry
        self._gallery = gallery_service
        self._keeper = LibraryKeeper(gallery_service)
        self._settings = settings
        self._on_save = on_save

    def keep_rows(
        self, studio: Studio, rows: list[tuple[str, dict]], report: Report | None = None
    ) -> dict:
        """Keep renders that wait in the assets: each ``(row id, render)`` is copied to the
        library folder (when one is set) and its row becomes the library entry, keeping the id.
        ``report`` hears each one done. Which row ids were kept, which could not be copied
        (``failed``), and the notes."""
        if not rows:
            return {"saved": 0, "kept": [], "failed": [], "notes": []}
        entries, notes, failed = self._copy_in(
            studio, [image for _, image in rows], report, ids=[row_id for row_id, _ in rows]
        )
        result = self._record(studio, entries, notes)
        return {
            **result,
            "kept": [entry["id"] for entry in entries],
            "failed": [rows[at][0] for at in failed],
        }

    def library_entries(self, studio: Studio, render_ids: list[str]) -> list[dict]:
        """The library entry of each render, in order; one not there yet is saved first.

        A character is drawn from library entries, which outlive the render and the server.
        """
        here = str(studio.folder.resolve())
        library = self._library(studio).annotated_entries()
        held = {
            (e["render_id"], e["project_path"]): e
            for e in library
            if e.get("render_id") and e.get("project_path")
        }
        # A render's own file, when it was saved with no library folder.
        by_file = {norm_file(e["file"]): e for e in library}
        found: dict[str, dict] = {}
        missing: list[dict] = []
        for render_id in dict.fromkeys(render_ids):
            entry = held.get((render_id, here))
            if entry is None:
                image = studio.generate.image(render_id)  # one not held: render.missing
                entry = by_file.get(norm_file(image["file"]))
                if entry is None:
                    missing.append(image)
                    continue
            found[render_id] = entry
        if missing:
            entries, notes, _ = self._copy_in(studio, missing)
            if len(entries) != len(missing):
                raise Invalid(
                    "library.save_failed",
                    notes[0] if notes else "could not save the images to the library",
                )
            self._record(studio, entries, notes)
            found.update({e["render_id"]: e for e in entries})
        return [found[render_id] for render_id in render_ids]

    def into_library(self, studio: Studio, picks: Sequence[Pick]) -> list[str]:
        """The library id of each pick, in order: a render's entry (kept now when it has none,
        ``library_entries``), a library id as it is, and a board picture or a file kept as a
        picture file is (``library_files``). The renders are kept first, then the files. A board
        picture that is gone raises KeyError before anything is kept."""
        files = [
            studio.boards.picture_file(ref) if kind == "board" else Path(ref)
            for kind, ref in picks
            if kind in ("board", "file")
        ]
        renders = [ref for kind, ref in picks if kind == "render"]
        rendered = iter(self.library_entries(studio, renders) if renders else [])
        filed = iter(self.library_files(studio, files) if files else [])
        return [
            ref if kind == "library" else next(rendered if kind == "render" else filed)["id"]
            for kind, ref in picks
        ]

    def library_files(self, studio: Studio, files: list[Path]) -> list[dict]:
        """The library entry of each picture file (a board picture), in order; one not there yet is kept.

        Each is copied into the project's references first, where nothing prunes it: with no library
        folder that copy is what the entry points at, and the board may let go of its own file.
        """
        pictures = [
            resolve_reference(
                studio.folder, store_reference(studio.folder, f.read_bytes(), f.suffix)
            )
            for f in files
        ]
        return self._kept_files(studio, [(p, p.stem) for p in pictures], "image")

    def made_picture(
        self, studio: Studio, data: bytes, *, label: str, tags: list[str], made: Made
    ) -> dict:
        """A picture made from another (a recolour) into the library, as its PNG ``data``: its
        entry, labelled ``label``, carrying ``tags`` and linked to what it was made from. It is
        copied into the project's references first, as a board picture is; the same picture
        made again is the entry there already."""
        stored = resolve_reference(studio.folder, store_reference(studio.folder, data, ".png"))
        (entry,) = self._kept_files(studio, [(stored, label)], "image", {"tags": tags}, made)
        return entry

    def replaced_picture(
        self, studio: Studio, entry: dict, data: bytes, *, detail: str
    ) -> tuple[dict, dict]:
        """``entry`` showing the picture ``data`` (a PNG) from now on, under its own id, marks
        and links; the picture it showed is kept as an entry of its own, dropped, labelled
        ``<label> · before``, and linked as what ``entry`` was made from (op ``edit``). The new
        picture is copied into the project's references, and into the library folder when there
        is one. Either picture may be one another entry shows (the same edit kept as new, a turn
        there and back): that entry keeps its file, and this takes a copy under the next free
        name. Answers the entry as it is now and the one that keeps the old picture."""
        library = self._library(studio)
        old = Path(entry["file"])
        try:
            kept_old = store_reference(studio.folder, old.read_bytes(), old.suffix)
        except OSError:
            raise Gone("library.file_gone", "that picture's file is gone from the disk") from None
        before_file = resolve_reference(studio.folder, kept_old)
        before_file = _land(
            before_file,
            before_file,
            # The entry lets go of its own file, so what it showed may stay where it is.
            free=lambda file: library.shown_by(file.resolve()) in (None, entry["id"]),
        )
        stored = resolve_reference(studio.folder, store_reference(studio.folder, data, ".png"))
        root = self._settings.library_root()
        stored = _land(
            stored,
            stored if root is None else root / f"{self._landing_stem(studio.folder)}{stored.name}",
            free=lambda file: library.shown_by(file.resolve()) is None,
        )
        before = _before_entry(entry, before_file)
        now = library.replace_file(entry["id"], stored.resolve(), before)
        parent = {**library_node(before), "role": "before the edit"}
        self._keeper.link(dict(now), [parent], op="edit", detail=detail, game=studio.folder)
        return now, before

    def library_sounds(self, studio: Studio, uploads: list[tuple[str, bytes]]) -> list[dict]:
        """The library entry (a track) of each sound file handed in, ``(name, bytes)``, in order;
        one there already is not added again. Each is copied into the project's references
        first, as a board picture is; its entry is labelled with the name it came by."""
        return self._kept_files(studio, _stored(studio, uploads, AUDIO_SUFFIXES), "audio")

    def track_file(self, folder: Path, entry_id: str, data: bytes) -> Path | None:
        """A file for the track ``entry_id`` of the game in ``folder`` to show from now on, holding
        ``data`` (a WAV): kept in the project's references, and in the library folder when there
        is one, as a sound handed in is. The entry is not changed here. None when it is gone."""
        library = self._gallery.pinned(folder)
        if library.entry(entry_id) is None:
            return None

        def free(file: Path) -> bool:
            return library.shown_by(file.resolve()) in (None, entry_id)

        name = store_reference(folder, data, ".wav", AUDIO_SUFFIXES)
        stored = resolve_reference(folder, name)
        root = self._settings.library_root()
        landed = stored if root is None else root / f"{self._landing_stem(folder)}{stored.name}"
        return _land(stored, landed, free=free).resolve()

    def imported_files(
        self, studio: Studio, uploads: list[DiskFile], tags: list[str]
    ) -> list[tuple[dict, bool]]:
        """Files from the person's disk into the library (import into the assets): the entry of
        each, in order, and whether it was added now (False for one there already, or met
        earlier in ``uploads``). Each is copied into the project's references first, as a
        board picture is; a new entry is labelled with the file's name, says it was
        ``imported`` and carries ``tags``."""
        before = self._library(studio).files()
        marks: Marks = {"imported": True, "tags": tags}
        entries: dict[int, dict] = {}
        for media, suffixes in _DISK_MEDIA.items():
            chosen = [(at, upload) for at, upload in enumerate(uploads) if upload[2] == media]
            stored = _stored(studio, [(name, data) for _, (name, data, _) in chosen], suffixes)
            kept = self._kept_files(studio, stored, media, marks) if stored else []
            entries.update({at: entry for (at, _), entry in zip(chosen, kept, strict=True)})
        met: set[str] = set()
        answer = []
        for at in range(len(uploads)):
            entry = entries[at]
            answer.append(
                (entry, entry["id"] not in met and norm_file(entry["file"]) not in before)
            )
            met.add(entry["id"])
        return answer

    def copied_entries(self, studio: Studio, entries: Sequence[Entry], made_in: Path) -> Copied:
        """Entries of another game's library (the game in ``made_in``) into this one, each with a
        copy of its file, under an id of its own. The file goes into the project's references, and
        into the library folder when there is one, as an imported one does; a sheet's manifest
        goes beside it. The copy keeps all the entry says of itself: its label, prompt, star and
        tags, and how it was made.

        One this library already shows is skipped and nothing of it changes. That is asked of the
        files' bytes, not their paths: a copy is under another name than what it was copied from.
        One dropped here is not shown: it comes back. A copy made before copying brought the file
        still shows the other game's own: it gets a file of this game's and stays as it is
        otherwise, counted as copied."""
        library = self._library(studio)
        kept = library.annotated_entries()
        here = _KeptFiles(kept)
        shared = {
            (norm_file(e["file"]), str(e["kind"])): e
            for e in kept
            if not self._is_own(studio, Path(e["file"]))
        }
        taken = set(library.files())
        landed = self._landing(studio)
        files: list[tuple[Path, str]] = []
        carried: dict[Path, Entry] = {}
        already = gone = mended = 0
        for entry in entries:
            source, kind = Path(entry["file"]), str(entry.get("kind") or "still")
            theirs = shared.pop((norm_file(source), kind), None)
            try:
                if theirs is None and here.holds(source, kind):
                    already += 1
                    continue
                data = source.read_bytes()
            except OSError:
                gone += 1
                continue
            named = reference_file(studio.folder, data, source.suffix, (source.suffix.lower(),))
            # A picture and a sheet may be the same bytes: each entry has a file of its own.
            file = _land(source, named, free=lambda file: landed(file) not in taken)
            here.add(file, kind)
            taken.add(landed(file))
            if theirs is not None:
                self._point_at_copy(studio, theirs, file)
                mended += 1
                continue
            files.append((file, str(entry.get("label") or "")))
            carried[file] = {
                "project_path": str(made_in.resolve()),
                **{k: v for k, v in entry.items() if k not in _NOT_CARRIED},
                "kind": kind,
            }
        if files:
            self._kept_files(studio, files, "image", carried=carried)
        return {"copied": len(files) + mended, "already": already, "gone": gone}

    def _is_own(self, studio: Studio, file: Path) -> bool:
        """Whether ``file`` is this game's: in its folder or its output, or in the library folder
        under its name."""
        here = file.resolve()
        if any(here.is_relative_to(Path(r).resolve()) for r in (studio.folder, studio.output_root)):
            return True
        root = self._settings.library_root()
        return (
            root is not None
            and here.is_relative_to(root.resolve())
            and here.name.startswith(self._landing_stem(studio.folder))
        )

    def _point_at_copy(self, studio: Studio, entry: Entry, stored: Path) -> None:
        """``entry``, which shows another game's file, shows this game's copy of it, ``stored``
        (its copy in the library folder when there is one), with its manifest beside it."""
        library, root = self._library(studio), self._settings.library_root()
        if root is not None:
            stored = _land(
                stored,
                root / f"{self._landing_stem(studio.folder)}{stored.name}",
                free=lambda file: library.shown_by(file.resolve()) is None,
            )
        manifest = _manifest_beside(entry, stored) if entry.get("manifest_file") else None
        library.point_at_copy(entry["id"], stored.resolve(), manifest)

    def holds_files(self, studio: Studio, uploads: list[DiskFile]) -> list[bool]:
        """Whether the library already holds each file ``imported_files`` would be handed, in
        order (one met earlier in ``uploads`` counts as held); nothing is written."""
        landed = self._landing(studio)
        held = set(self._library(studio).files())
        answer = []
        for name, data, media in uploads:
            file = landed(
                reference_file(studio.folder, data, Path(name).suffix, _DISK_MEDIA[media])
            )
            answer.append(file in held)
            held.add(file)
        return answer

    def _landing(self, studio: Studio) -> Callable[[Path], str]:
        """Where ``_copy_in`` puts a stored file's entry: its copy in the library folder, or itself."""
        root = self._settings.library_root()
        stem = self._landing_stem(studio.folder)
        return lambda picture: norm_file((root / f"{stem}{picture.name}") if root else picture)

    def _landing_stem(self, folder: Path) -> str:
        """What a file copied into the library folder is named with first: ``<project label>-``."""
        _, label = self._registry.project_identity(folder.name)
        return portable_part(label) + "-"

    def _kept_files(
        self,
        studio: Studio,
        files: list[tuple[Path, str]],
        media: str,
        marks: Marks | None = None,
        made: Made | None = None,
        carried: Mapping[Path, Entry] | None = None,
    ) -> list[dict]:
        """The library entry of each stored file ``(file, label)``, in order; one not there yet
        is copied into the library folder (when there is one) and recorded, with ``marks``, and
        linked as ``made`` says. ``carried`` is what the entry of a file copied from another game
        says of itself, by the file."""
        pictures = [file for file, _ in files]
        labels = dict(files)
        landed = self._landing(studio)

        def held() -> dict[str, dict]:
            return {current().fold(e["file"]): e for e in self._library(studio).annotated_entries()}

        library = held()
        where = {p: landed(p) for p in dict.fromkeys(pictures)}
        missing = [p for p, file in where.items() if file not in library]
        if missing:
            entries, notes, _ = self._copy_in(
                studio,
                [
                    {
                        "file": str(p),
                        "label": labels[p],
                        "media": media,
                        **(marks or {}),
                        **({"carried": carried[p]} if carried else {}),
                    }
                    for p in missing
                ],
                made=made,
            )
            if len(entries) != len(missing):
                raise Invalid(
                    "library.keep_failed",
                    notes[0] if notes else "could not keep the files in the library",
                )
            self._record(studio, entries, notes)
            # A copy may have landed under another name than ``landed`` guessed (see ``_land``).
            where.update({p: norm_file(e["file"]) for p, e in zip(missing, entries, strict=True)})
            library = held()
        return [library[where[p]] for p in pictures]

    def _copy_in(
        self,
        studio: Studio,
        images: list[dict],
        report: Report | None = None,
        ids: list[str] | None = None,
        made: Made | None = None,
    ) -> tuple[list[dict], list[str], list[int]]:
        """Copy ``images`` into the library folder and make their entries (not yet recorded),
        each with its id in ``ids`` when given (the assets row it becomes). Each is linked to
        the render it was kept from, or as ``made`` says.

        One already in the library is left out, and counted in the first note. The places in
        ``images`` of those that could not be copied come last.
        """
        root = self._settings.library_root()
        _, label = self._registry.project_identity(studio.folder.name)
        safe_label = portable_part(label)
        library = self._library(studio)
        held = library.files()

        entries: list[dict] = []
        notes: list[str] = []
        failed: list[int] = []
        already = 0
        for done, image in enumerate(images):
            _progress(report, done, len(images))
            source = Path(image["file"])
            recorded = source
            if root is None and norm_file(source) in held:
                already += 1
                continue
            if root is not None:
                # Every run reuses names like prompt-000_0.png, so the run folder
                # is part of the name or a second run's image would read as a duplicate.
                run = source.parent.name if source.parent.name.startswith("run-") else None
                stem = f"{safe_label}-{run}-" if run else f"{safe_label}-"
                destination = root / f"{stem}{source.name}"
                if norm_file(destination) in held:
                    already += 1
                    continue
                try:
                    recorded = _land(source, destination)
                except OSError as exc:
                    notes.append(f"could not copy {source.name}: {exc}")
                    failed.append(done)
                    continue
            entry = gallery.make_entry(
                image, recorded, project_label=label, project_path=studio.folder
            )
            if image.get("carried"):
                entry = _with_carried(entry, image["carried"])
            if ids is not None:
                entry["id"] = ids[done]
            elif image.get("id"):
                entry["id"] = _render_row_id(library, studio, image, entry)
            entries.append(self._linked(studio, entry, image, made))
        _progress(report, len(images), len(images))
        if already:
            notes.insert(0, f"{already} already in the library")
        return entries, notes, failed

    def _linked(self, studio: Studio, entry: dict, image: dict, made: Made | None) -> dict:
        """``entry`` linked to the render it was kept from, or to what ``made`` it."""
        if made is None:
            return self._keeper.link(
                entry, _kept_from(studio, image), op="keep", game=studio.folder
            )
        return self._keeper.link(
            entry, made["parents"], op=made["op"], detail=made["detail"], game=studio.folder
        )

    def _library(self, studio: Studio) -> GalleryService:
        """The library of ``studio``'s game, whichever game is open by the time a keep writes."""
        return self._gallery.pinned(studio.folder)

    def _record(self, studio: Studio, entries: list[dict], notes: list[str]) -> dict:
        root = self._settings.library_root()
        if entries:
            self._library(studio).append(entries)
        if self._on_save is not None:
            self._on_save("keep", len(entries), root)
        return {"saved": len(entries), "library": str(root) if root else None, "notes": notes}


def _progress(report: Report | None, done: int, total: int) -> None:
    """Tell ``report`` how far a copy has come, when someone listens."""
    if report is not None:
        report(done, total)


def _render_row_id(library: GalleryService, studio: Studio, image: Entry, entry: Entry) -> str:
    """The id of the entry that keeps the render ``image``.

    A render waiting in the assets becomes its row, which keeps its id. With no row yet, the
    entry takes the render's id as the assets' mirror would (see AssetsService._mirror): a read
    that mirrors the renders meanwhile then makes the same row, not one of another id that the
    kept entry is folded into.
    """
    return (
        library.row_of(image["id"], studio.folder)
        or (None if library.entry(image["id"]) else image["id"])
        or entry["id"]
    )


class _KeptFiles:
    """The files a library's kept entries show, asked by their bytes and the entry's kind (a sheet
    and a still of the same picture are two things)."""

    def __init__(self, entries: Iterable[Entry]) -> None:
        self._files: dict[tuple[str, int], list[Path]] = {}
        for entry in entries:
            try:
                self.add(Path(entry["file"]), str(entry["kind"]))
            except OSError:
                continue  # its file is gone: it shows nothing

    def add(self, file: Path, kind: str) -> None:
        self._files.setdefault((kind, file.stat().st_size), []).append(file)

    def holds(self, file: Path, kind: str) -> bool:
        """Whether an entry of ``kind`` shows ``file``, or another of the same bytes. OSError when
        ``file`` is not there."""
        return any(
            _same_bytes(file, held) for held in self._files.get((kind, file.stat().st_size), [])
        )


def _same_bytes(file: Path, held: Path) -> bool:
    try:
        return filecmp.cmp(file, held, shallow=False)
    except OSError:
        return False


# What a copy of another game's entry does not take from it: its id, its file and that file's
# size, and its review state (a copy is kept).
_NOT_CARRIED = ("id", "file", "file_size", "state")
# What is said of a copy's file as it is on the disk now, whatever the entry it is of said.
_FILE_FACTS = ("file_size", "width", "height")


def _with_carried(entry: Entry, carried: Entry) -> Entry:
    """``entry`` saying of itself what ``carried`` does (the other game's entry it is a copy of),
    with that one's manifest copied beside its own file."""
    copy = {**entry, **carried, **{k: entry[k] for k in _FILE_FACTS if k in entry}}
    if carried.get("manifest_file"):
        copy["manifest_file"] = str(_manifest_beside(carried, Path(entry["file"])))
    return copy


def _manifest_beside(entry: Entry, copy: Path) -> Path:
    """The manifest of ``entry`` copied beside ``copy``, a copy of its file; where it goes."""
    manifest, beside = Path(entry["manifest_file"]), copy.with_suffix(".json")
    if manifest.is_file():
        write_whole(manifest, beside)
    return beside


# What an entry that keeps a replaced picture does not take from the entry it was: its id and
# file, the render it mirrors, its link back and its review state.
_NOT_BEFORE = (
    "id",
    "file",
    "render_id",
    "origin",
    "state",
    "edited",
    "file_size",
    "width",
    "height",
)


def _before_entry(entry: dict, file: Path) -> dict:
    """The entry that keeps the picture ``entry`` showed before a replace: dropped (restorable
    from *dropped*), labelled ``<label> · before``, its file ``file``."""
    label = shown_name(entry)
    return {
        **{k: v for k, v in entry.items() if k not in _NOT_BEFORE},
        "id": uuid.uuid4().hex[:8],
        "file": str(file.resolve()),
        "label": f"{label} · before"[:120],
        "state": "dropped",
        "created": clock.now(),
        **file_facts(file),
    }


def _land(
    source: Path, destination: Path, free: Callable[[Path], bool] = lambda file: True
) -> Path:
    """Where ``source``'s copy is: ``destination`` (in the library folder), written now or the
    same picture already there (left by an entry since forgotten, whose row the record then
    revives). Another picture under that name is left alone, and so is a file that is not
    ``free`` (another entry shows it); the copy takes the next name that is."""
    candidate = destination
    number = 1
    while True:
        if free(candidate):
            if not candidate.exists():
                return write_whole(source, candidate)
            if filecmp.cmp(source, candidate, shallow=False):
                return candidate
        number += 1
        candidate = destination.with_name(f"{destination.stem}-{number}{destination.suffix}")


def _kept_from(studio: Studio, image: dict) -> list[dict]:
    """The render a library entry was kept from, as its one parent; none for a picture that is
    no render (a board picture), which has nothing to lead back to."""
    if not image.get("id"):
        return []
    return [{**studio.generate.history_node(image), "role": "kept from"}]
