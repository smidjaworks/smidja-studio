"""Which workspace folders are open right now, backed by projects.json."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import TypedDict, cast

from sprite_workbench.web.errors import Conflict, Gone, Invalid, Missing
from workbench_core.jsonstore import JsonFile

from .. import clock, godot_project, projects, sources
from ..busy import Busy
from ..lineage import KnownGame
from ..projectdir import state_dir
from ..studio import Studio
from . import catalog_database


class KnownFolder(TypedDict):
    """A folder the open game reads (``Registry.known``): a game's own, or one of its footage
    folders, with the game's folder it belongs to."""

    id: str
    label: str
    path: str
    frames: str | None
    output_root: str | None
    game: str


# The game the request being served names (``/games/<id>/…``, web/game_scope.py), as its id and
# studio; None for a request that names none, which is served on no game (ADR 0009).
_REQUESTED: ContextVar[tuple[str, Studio] | None] = ContextVar("requested_game", default=None)


def _is_gone(folder: str) -> bool:
    """Whether a listed game's folder is not found here."""
    try:
        return not Path(folder).is_dir()
    except OSError:
        return True


def named_game() -> str | None:
    """The id of the game the request being served names in its address (``/games/<id>/…``);
    None for one that names none, and outside a request."""
    requested = _REQUESTED.get()
    return None if requested is None else requested[0]


def requested_folder() -> Path | None:
    """The folder of the game the request being served names in its address; None for one that
    names none, and outside a request. The catalog's file is found by it (``GameDatabase``)."""
    requested = _REQUESTED.get()
    return None if requested is None else requested[1].folder


class Registry:
    """Open studios, keyed by project id, over the persisted projects list.

    A request is served on the game its address names (``serving``, ``current``); there is no
    open game for every window (ADR 0009): a request that names none is served on none.

    The order of locks: a write to a catalog, which holds that file's write lock, may ask for the
    games (``games``, for a row's game id), so this registry's lock is taken inside a catalog's and
    never the other way round. Nothing here waits for a catalog, or moves files, with it held.
    """

    # How many closed projects the tabs' open menu offers to bring back.
    CLOSED_KEPT = 8

    def __init__(self, projects_path: Path) -> None:
        self.projects_path = projects_path
        # Projects closed from their tab, newest first, so the open menu can bring one back.
        self.closed_path = projects_path.with_name("closed_projects.json")
        self._closed_file = JsonFile(self.closed_path, list)
        self._open: dict[str, Studio] = {}
        self._lock = threading.RLock()  # add/remove/open edit projects.json in place
        # The games being moved (``relocate``), each with the folders it moves from and to.
        self._moving: dict[str, list[Path]] = {}
        # Told each studio as it is opened (``when_opened``): the server starts background work.
        self._on_open: list = []

    def bootstrap(self, studio: Studio, id: str = "cli") -> None:
        """Seed with a folder opened directly on the command line.

        Deliberately bypasses projects.json -- opening a folder from the CLI
        should not silently start persisting it.
        """
        self._open[id] = studio

    def current(self) -> Studio | None:
        """The studio of the game the request being served names in its address; None for a
        request that names none, and outside a request."""
        requested = _REQUESTED.get()
        return requested[1] if requested is not None else None

    def current_id(self) -> str | None:
        """The id of the game ``current`` answers, or None."""
        requested = _REQUESTED.get()
        return requested[0] if requested is not None else None

    @contextmanager
    def serving(self, entry_id: str, studio: Studio) -> Iterator[None]:
        """Serve what runs inside on the game ``entry_id`` (web/game_scope.py, for a request)."""
        token = _REQUESTED.set((entry_id, studio))
        try:
            yield
        finally:
            _REQUESTED.reset(token)

    def reach(self, entry_id: str) -> Studio:
        """The studio of the game ``entry_id``, opened when it is listed but not open.
        ``project.missing`` or ``project.folder_gone`` otherwise."""
        with self._lock:
            studio = self._open.get(entry_id)
        if studio is not None:
            return studio
        studio = self._open_entry(entry_id)
        for listener in self._on_open:
            listener(studio)
        return studio

    def studio_at(self, path: str) -> Studio | None:
        """The open studio for a project folder, or None when that project is not open."""
        folder = Path(path).resolve()
        with self._lock:
            return next(
                (s for s in self._open.values() if Path(s.folder).resolve() == folder), None
            )

    def studio_holding(self, bench: object) -> Studio | None:
        """The open studio whose set ``bench`` (its build stages) is."""
        with self._lock:
            studios = list(self._open.values())
        return next((s for s in studios if s.holds(bench)), None)

    def identity_of(self, folder: str | Path, fallback: str) -> tuple[str | None, str]:
        """The listed project in ``folder``'s id and label, or ``(None, fallback)``."""
        here = Path(folder).resolve()
        matched = next(
            (e for e in self.entries() if projects.work_root(e).resolve() == here),
            None,
        )
        if matched is None:
            return None, fallback
        return matched["id"], matched["label"]

    def busy(self) -> str | None:
        """What is running in any open project, in a few words, or None when nothing is. Asked
        without the lock, which opening a game holds: the window asks this before it quits."""
        if self._moving:
            return "a game is being moved"
        studios = list(self._open.values())
        return next((what for s in studios if (what := s.busy())), None)

    def entries(self) -> list[dict]:
        entries = projects.load(self.projects_path)
        for entry in entries:
            # Older entries (and drive roots) were stored with an empty label;
            # backfill from the path so the tab never renders blank.
            entry["label"] = entry.get("label") or Path(entry["path"]).name or entry["path"]
            # Older entries have no output_root; it reads as the work root's out/, as Studio has it.
            entry["output_root"] = entry.get("output_root") or str(
                projects.work_root(entry) / "out"
            )
            entry["is_open"] = entry["id"] in self._open
            # Its folder not found here (moved, another drive, another system's path): the
            # landing page asks where it is now instead of failing to open it.
            entry["missing"] = _is_gone(entry["path"])
        return entries

    def games(self) -> list[KnownGame]:
        """Every game the server knows: each listed one's work root with its id in the list, then
        each open one the list does not hold (one opened from the command line)."""
        listed = [
            KnownGame(projects.work_root(e), e["id"]) for e in projects.load(self.projects_path)
        ]
        with self._lock:
            studios = list(self._open.values())
        unlisted = [
            KnownGame(Path(s.folder), None)
            for s in studios
            if not any(sources.same_path(g.folder, s.folder) for g in listed)
        ]
        return listed + unlisted

    def entry(self, entry_id: str) -> dict | None:
        """The listed project ``entry_id`` (as ``entries`` gives it), or None."""
        return next((e for e in self.entries() if e["id"] == entry_id), None)

    def listed_at(self, folder: str | Path) -> tuple[str, str] | None:
        """The id and label of the listed project that lives in ``folder``, its own or its work
        root (a Godot game's ``smidja/``); None when none does."""
        return next(
            (
                (e["id"], e["label"])
                for e in self.entries()
                if sources.same_path(e["path"], folder)
                or sources.same_path(projects.work_root(e), folder)
            ),
            None,
        )

    def known(self) -> list[KnownFolder]:
        """The folders the request's game reads (``current``): its own, then each footage folder (see ``sources``),
        or for a request that names no game every game's. Each as ``{id, label, path, frames, output_root}``, and
        ``game`` naming the game's folder; the catalog, frame sets and disk read sets from them."""
        with self._lock:
            games = [
                {
                    "id": e["id"],
                    "label": e["label"],
                    # Where its sets, catalog and state are: a Godot game's smidja/.
                    "path": str(projects.work_root(e)),
                    "frames": e.get("frames"),
                    "output_root": e.get("output_root"),
                }
                for e in self.entries()
            ]
            listed = {Path(p["path"]).resolve() for p in games}
            for id, studio in self._open.items():
                if Path(studio.folder).resolve() not in listed:
                    folder = str(studio.folder)
                    frames = str(studio.frames) if studio.frames else None
                    games.append(
                        {
                            "id": id,
                            "label": Path(folder).name or folder,
                            "path": folder,
                            "frames": frames,
                            "output_root": str(studio.output_root),
                        }
                    )
            active = self.current()
            if active is not None:
                games = [
                    g for g in games if Path(g["path"]).resolve() == Path(active.folder).resolve()
                ][:1]
            found: list[KnownFolder] = []
            for game in games:
                found.append(
                    {
                        "id": game["id"],
                        "label": game["label"],
                        "path": game["path"],
                        "frames": game["frames"],
                        "output_root": game["output_root"],
                        "game": game["path"],
                    }
                )
                for source in sources.load(game["path"]):
                    found.append(
                        {
                            "id": f"{game['id']}:{source['id']}",
                            "label": source["label"],
                            "path": source["path"],
                            "frames": source["path"],
                            "output_root": source["output_root"],
                            "game": game["path"],
                        }
                    )
            return found

    def add(
        self,
        folder: Path,
        *,
        label: str | None = None,
        output_root: Path | None = None,
    ) -> dict:
        if not folder.is_dir():
            raise Invalid("project.no_folder", "no such directory: {path}", path=folder)
        # A Godot project's smidja/ chosen by hand is its project, as the game is listed.
        folder = godot_project.project_of(folder.resolve())
        with self._lock:
            entries = projects.load(self.projects_path)
            resolved = str(folder.resolve())
            self._refuse_moving(folders=[folder])
            for existing in entries:
                # Reopening a folder reuses its tab instead of piling up copies.
                if str(Path(existing["path"]).resolve()) == resolved:
                    return existing
            entry = projects.make_entry(folder, label=label, output_root=output_root)
            entries.append(entry)
            projects.save(entries, self.projects_path)
            self._forget_closed(resolved)
            return entry

    # How long a game's name may be: it is a tab's label.
    LABEL_MAX = 80

    def rename(self, entry_id: str, label: str) -> dict:
        """Give a listed game another name: the one on its tab and in every list. Its folder,
        and everything in it, stays as it is. The answer is the entry."""
        cleaned = " ".join(str(label).split())
        if not cleaned or len(cleaned) > self.LABEL_MAX:
            raise Invalid(
                "project.bad_label", "a game's name is 1-{max} characters", max=self.LABEL_MAX
            )
        with self._lock:
            entries = projects.load(self.projects_path)
            entry = next((e for e in entries if e["id"] == entry_id), None)
            if entry is None:
                raise Missing("project.missing", "no project {id}", id=entry_id)
            entry["label"] = cleaned
            projects.save(entries, self.projects_path)
        return next(e for e in self.entries() if e["id"] == entry_id)

    def closed(self) -> list[dict]:
        """Projects closed from their tab, newest first: ``{label, path, output_root, closed}``."""
        return [e for e in self._closed_file.read() if isinstance(e, dict) and e.get("path")]

    def _forget_closed(self, resolved: str) -> None:
        closed = self.closed()
        kept = [e for e in closed if str(Path(e["path"]).resolve()) != resolved]
        if len(kept) != len(closed):
            self._closed_file.write(kept)

    def _refuse_moving(self, ids: Iterable[str] = (), folders: Iterable[Path] = ()) -> None:
        """Refuse a game being moved, by its id or by a folder it moves from or to. Asked with the
        lock held."""
        held = [folder for moving in self._moving.values() for folder in moving]
        if any(i in self._moving for i in ids) or any(
            sources.same_path(folder, one) for folder in folders for one in held
        ):
            raise Conflict("project.moving", "the game is being moved; try again once that is done")

    def _take_out(self, entry_id: str) -> Studio | None:
        """The studio of ``entry_id``, open no more. Two ids can share one studio (the same
        folder listed twice); it is closed unless the other still needs it."""
        studio = self._open.pop(entry_id, None)
        if studio is not None and not any(s is studio for s in self._open.values()):
            studio.close()
        return studio

    def _let_files_go(self, work: Path) -> None:
        """Let go of the catalog of the game whose work root is ``work``, open with or without a
        studio: Windows neither moves nor deletes a folder that holds an open file. Left alone
        while a studio is open there. Never with the lock held: it waits for a write under way."""
        with self._lock:
            if any(sources.same_path(s.folder, work) for s in self._open.values()):
                return
        catalog_database.release(state_dir(work) / catalog_database.FILENAME)

    def remove(self, entry_id: str) -> None:
        with self._lock:
            self._refuse_moving([entry_id])
            studio = self._open.get(entry_id)
            # A render or refine loop still running would go on writing into the
            # folder after the project left the list, and a project added back would
            # get a second studio writing beside it.
            reason = studio.busy() if studio is not None else None
            if reason:
                raise Busy(f"{reason}; wait for it or stop it before removing the project")
            listed = projects.load(self.projects_path)
            gone = next((e for e in listed if e["id"] == entry_id), None)
            projects.save([e for e in listed if e["id"] != entry_id], self.projects_path)
            if gone is not None:
                self._remember_closed(gone)
            closed = self._take_out(entry_id)
        if gone is not None:
            self._let_files_go(projects.work_root(gone))
        elif closed is not None:  # one opened from the command line, never listed
            self._let_files_go(closed.folder)

    def close(self, entry_id: str) -> str | None:
        """Let the listed game ``entry_id`` go (its last window closed): its studio lets go of its
        files, and it stays listed. A game with something running stays open until it ends:
        that is answered, in a few words; None when it went, or was not open."""
        with self._lock:
            studio = self._open.get(entry_id)
            listed = any(e["id"] == entry_id for e in projects.load(self.projects_path))
            if studio is None and not listed:
                raise Missing("project.missing", "no project {id}", id=entry_id)
            if studio is None:
                return None
            running = studio.busy()
            if running:
                return running
            self._take_out(entry_id)
        self._let_files_go(studio.folder)
        return None

    def forget(self, entry_ids: list[str]) -> None:
        """Take projects off the list for good (they became footage of a game): not offered
        among the closed ones, and their studios let go."""
        with self._lock:
            self._refuse_moving(entry_ids)
            listed = projects.load(self.projects_path)
            projects.save([e for e in listed if e["id"] not in entry_ids], self.projects_path)
            for entry_id in entry_ids:
                self._take_out(entry_id)
        for entry in listed:
            if entry["id"] in entry_ids:
                self._let_files_go(projects.work_root(entry))

    def relocate(
        self,
        entry_id: str,
        fields: Mapping[str, object],
        move: Callable[[], AbstractContextManager[None]],
    ) -> dict[str, object]:
        """Move a listed game's files and point its entry elsewhere (``fields`` replace its own),
        its studio closed first so nothing writes meanwhile: refused (``Busy``) while a render or
        a job runs in it. ``move()`` does the moving as it is entered, and undoes it when it is
        left by an error: the entry is written inside it, so a list that cannot be written leaves
        the game where it was. The other games are served meanwhile; this one is refused
        (``project.moving``). It is opened again by the page; the answer is the entry."""
        with self._lock:
            self._refuse_moving([entry_id])
            studio = self._open.get(entry_id)
            reason = studio.busy() if studio is not None else None
            if reason:
                raise Busy(f"{reason}; wait for it or stop it before moving the game")
            entry = self._listed(projects.load(self.projects_path), entry_id)
            work = projects.work_root(entry)
            to = [Path(str(fields[k])) for k in ("path", "work_root") if fields.get(k)]
            self._moving[entry_id] = [work, *to]
        try:
            with self._lock:
                self._take_out(entry_id)
            self._let_files_go(work)
            with move(), self._lock:
                entries = projects.load(self.projects_path)  # another game may have changed it
                self._listed(entries, entry_id).update(fields)
                projects.save(entries, self.projects_path)
        finally:
            with self._lock:
                del self._moving[entry_id]
        return next(e for e in self.entries() if e["id"] == entry_id)

    @staticmethod
    def _listed(entries: list[dict[str, object]], entry_id: str) -> dict[str, object]:
        """The entry ``entry_id`` of the list ``entries``; ``project.missing`` when it has none."""
        entry = next((e for e in entries if e["id"] == entry_id), None)
        if entry is None:
            raise Missing("project.missing", "no project {id}", id=entry_id)
        return entry

    def _remember_closed(self, entry: dict) -> None:
        resolved = str(Path(entry["path"]).resolve())
        rest = [e for e in self.closed() if str(Path(e["path"]).resolve()) != resolved]
        record = {
            "label": entry.get("label") or Path(entry["path"]).name or entry["path"],
            "path": entry["path"],
            "output_root": entry.get("output_root"),
            "closed": clock.now(),
        }
        self._closed_file.write([record, *rest][: self.CLOSED_KEPT])

    def close_all(self) -> None:
        """The server is stopping: every open project lets go of its files."""
        with self._lock:
            for studio in self._open.values():
                studio.close()

    def when_opened(self, listener) -> None:
        """Call ``listener(studio)`` each time a project is opened."""
        self._on_open.append(listener)

    def open(self, entry_id: str) -> Studio:
        """Open the entry, building its studio the first time; no other game is moved."""
        studio = self._open_entry(entry_id)
        for listener in self._on_open:
            listener(studio)
        return studio

    def _open_entry(self, entry_id: str) -> Studio:
        with self._lock:
            entries = projects.load(self.projects_path)
            entry = next((e for e in entries if e["id"] == entry_id), None)
            if entry is None:
                raise Missing("project.missing", "no project {id}", id=entry_id)
            if entry_id not in self._open:
                self._refuse_moving([entry_id], [projects.work_root(entry)])
                # A moved or deleted folder would be made again, empty, by the first write.
                if not Path(entry["path"]).is_dir():
                    raise Gone(
                        "project.folder_gone", "the folder is gone: {path}", path=entry["path"]
                    )
                # One studio per folder: a second would have its own render lock and
                # index, and the two would overwrite each other's images.json.
                folder = projects.work_root(entry).resolve()
                twin = next(
                    (s for s in self._open.values() if Path(s.folder).resolve() == folder), None
                )
                if twin is None:
                    twin = self._studio_of(entry)
                    # The rows its renders are given at hold name the game as the list does.
                    label = str(entry.get("label") or folder.name)
                    twin.generate.label_of = lambda: label
                self._open[entry_id] = twin
            projects.touch(entry)
            projects.save(entries, self.projects_path)
            return self._open[entry_id]

    @staticmethod
    def _studio_of(entry: Mapping[str, object]) -> Studio:
        """The studio of a listed game: on its work root, which a Godot game's .gdignore marks
        for Godot to skip (ADR 0006)."""
        output = cast("str | None", entry.get("output_root"))
        frames = cast("str | None", entry.get("frames"))
        folder = Path(str(entry["path"]))
        if not projects.is_godot(entry):
            return Studio(folder, output, frames)
        work = projects.work_root(entry)
        godot_project.prepare(work)
        return Studio(work, output, frames, game_folder=folder)

    def name_of(self, studio: Studio) -> str:
        """``studio``'s game as the games list names it, else the folder it was opened on: never
        the work folder's name, ``smidja`` for every Godot game."""
        _, name = self.identity_of(
            studio.folder, studio.game_folder.name or str(studio.game_folder)
        )
        return name

    def project_identity(self, folder_name: str) -> tuple[str | None, str]:
        """The request's game's id/label (``current_id``), or a fallback for an unlisted folder."""
        current = self.current_id()
        matched = next(
            (e for e in projects.load(self.projects_path) if e["id"] == current),
            None,
        )
        if matched is None:
            return None, folder_name
        return matched["id"], matched["label"]
