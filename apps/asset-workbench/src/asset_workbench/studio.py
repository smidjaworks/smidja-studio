"""One project and the stages it flows through.

A project is a workspace folder (its *work root*: for a game in a Godot project, the project's
``smidja/``, see ADR 0006 and ``godot_project.py``; below, ``<folder>`` is that root). Its private state, the saved prompts included, is under
``<folder>/.asset-workbench/``, renders land under ``<folder>/renders/``, and the kept images are copied out to
the library. The build half lives in the same folder: frame sets under
``<folder>/frames/`` and what sprite-workbench's stages write under the
project's output root. Building a Studio is cheap -- it only reads a
saved batch if one is already there -- so a folder is opened on demand and
kept alive for the session; the build stages are made the first time a frame
set is opened, because measuring a set's frames is not.
"""

from __future__ import annotations

import shutil
import threading
import weakref
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, cast

from sprite_workbench import operations
from sprite_workbench import redraw as redraw_frames
from sprite_workbench.chain import versions_of
from sprite_workbench.outputs import images_in
from sprite_workbench.versions import Kept, Versions
from sprite_workbench.versions import stored as stored_versions
from sprite_workbench.web.errors import Conflict, Exists, Invalid, Missing
from workbench_events import Built, Removed
from workbench_fs import same_name

from . import frameset, godot_project, lineage, sources
from .board import Boards
from .catalog.repository.framesets import MadeSet, SetRow
from .events import EventLog
from .features.make.generate_stage import GenerateStage
from .features.make.prompts_stage import PromptsStage
from .features.make.render_queue import RenderQueue
from .features.make.tabs import GenerateTabs
from .features.refine.refine_runner import RefineLoops
from .jobs.lines import Lines
from .preferences import Preferences
from .projectdir import DIRNAME, project_file
from .recipes.recipes import Recipes
from .recipes.runs import RecipeLine
from .services import picture_file, set_admin, set_anchors, sheets
from .services.references import ref_id, store_reference
from .services.version_holds import holds as held_versions
from .set_rows import FoldOffer, SetRows, fold_offer
from .stored_paths import to_stored

if TYPE_CHECKING:
    from sprite_workbench import Workbench

# Where a derive's frames go: the set's next version, or a new set made from it (A1).
INTO = ("version", "set")
# What is a different thing, always a new set: a recolour is a variation.
NEW_SET_OPS = frozenset({"recolour"})


class Stopped(Exception):
    """The person asked a running import to stop; nothing was added."""


def _span(start: float | None, end: float | None) -> str | None:
    """The part of a clip a set was decoded from, as the history says it ("0.5–2 s")."""
    if start is None and end is None:
        return None
    return f"{start or 0:g}–{end:g} s" if end is not None else f"from {start:g} s"


def _decode_video(
    path: str,
    scratch: Path,
    start: float | None,
    end: float | None,
    max_frames: int | None,
    on_progress: Callable[[int], None] | None,
    should_stop: Callable[[], bool] | None,
) -> None:
    """Decode the video at ``path`` into ``scratch``; ``Stopped`` once ``should_stop()`` is true,
    ``frameset.video_unreadable`` when the decoder cannot read it."""
    # Imported here: the decoder is a heavy import a make-only session never needs.
    from sprite_workbench import extract_frames

    def heard(_decoded: int, kept: int) -> None:
        if should_stop is not None and should_stop():
            raise Stopped()
        if on_progress is not None:
            on_progress(kept)

    try:
        extract_frames(
            path,
            str(scratch),
            force=True,
            start=start,
            end=end,
            max_frames=max_frames,
            on_progress=heard,
        )
    except ValueError:
        # The decoder reports any failure, ours included, as a ValueError.
        if should_stop is not None and should_stop():
            raise Stopped() from None
        raise Invalid(
            "frameset.video_unreadable", "{path} could not be decoded", path=path
        ) from None


def project_sets(folder: str | Path, frames: str | Path | None = None) -> list[frameset.ListedSet]:
    """A project's frame sets, without opening it: the ones built here, and the folder of
    frames it was opened on (``frames``) when that is a set of its own. The catalog lists
    every project's sets this way, since it is shared by all of them."""
    built = frameset.list_sets(Path(folder))
    external = Path(frames) if frames else None
    if (
        external is not None
        and external.is_dir()
        and external.name not in {s["name"] for s in built}
    ):
        built.append(
            {
                "name": external.name,
                "path": str(external),
                "count": frameset.picture_count(external),
                "created": None,
                "updated": None,
                "from": None,
                "external": True,
            }
        )
    return built


class Studio:
    """One workspace folder: prompts and generate, and its frame sets."""

    def __init__(
        self,
        folder: str | Path,
        output_root: str | Path | None = None,
        frames: str | Path | None = None,
        *,
        game_folder: str | Path | None = None,
    ) -> None:
        # The work root: where everything the workbench makes for this game goes. For a game in
        # a Godot project (``game_folder`` holding project.godot) it is the project's smidja/
        # (ADR 0006); for any other game, its folder.
        self.folder = Path(folder)
        # The folder the game was opened on: the Godot project, else the work root itself.
        self.game_folder = Path(game_folder) if game_folder else self.folder
        self.godot = game_folder is not None and godot_project.holds_project(self.game_folder)
        self.output_root = Path(output_root) if output_root else self.folder / "out"
        # A folder of frames that is a frame set in its own right, though it
        # was not built here: how a project that began as a plain folder of
        # frames (sprite-workbench's kind) opens straight into the build half.
        self.frames = Path(frames) if frames else None
        # The choices the page made in this project, read before the shared ones.
        self.preferences = Preferences(project_file(self.folder, "preferences"))
        # The generate place's tabs: each its own pipeline, prompts and recipe (tabs.py).
        # What reads "the" prompts or pipeline reads the current tab's.
        self.tabs = GenerateTabs(self.folder, self.preferences)
        # The game's ideas before anything is made, on one or more boards: pictures, notes, colours,
        # groups, relations.
        self.boards = Boards(self.folder)
        # Drawings by their content (vectors.py); the boards' drawings are the first to keep them.
        self.vectors = self.boards.vectors
        self.generate = GenerateStage(self.folder)
        self.generate.tab_of = self.tabs.current_id
        self.generate.recipe_of = lambda: self.tabs.current().recipe_file
        self.events = EventLog(self.folder)
        # The game's frame sets as rows of its catalog, with the ids everything links to (ADR 0007).
        self.set_rows = SetRows(self.folder)
        # The line of renders, run on the server one at a time; kept in render_queue.json. Its
        # worker starts when the app hands it what renders (see web/deps.get_studio). Each
        # render runs for the tab it was asked in.
        self.renders = RenderQueue(self.folder)
        # Every line of long jobs, by name (jobs/lines.py): the render line is ``comfy``.
        self.lines = Lines()
        self._add_line("comfy", self.renders)
        # Recipe runs, one at a time per game; their steps put work on the other lines.
        self.recipe_runs = RecipeLine(self.folder)
        self._add_line("recipes", self.recipe_runs)
        # The game's recipes: the built-in ones and those it saved (recipes.json).
        self.recipes = Recipes(self.folder)
        # The refine loops, run here rather than in the page so they outlive a reload and a
        # switch to another project; kept in refine.json. A loop belongs to a tab's prompt.
        self.refine = RefineLoops(self.folder, line=self.recipe_runs)
        self.refine.tab_of = self.tabs.current_id
        self.refine.scope = self.tabs.using
        self.active_set: str | None = None
        # The sheet the open set packs, when it is not its own (a sheet named apart).
        self.active_sheet: str | None = None
        # What the describe pipeline said about a held render, by (render id, pipeline ref):
        # the likeness checks describe each picture with a ComfyUI run, so a render checked
        # in the hand-off sheet and grouped in the gallery is described once. Kept in memory;
        # a render's file does not change under its id.
        self.descriptions: dict[tuple[str, str], list[dict]] = {}
        self._benches: dict[str, Workbench] = {}
        # Every set's stages this studio made, dropped from ``_benches`` or not: a save still
        # under way on one says which game it belongs to (``holds``).
        self._made: weakref.WeakSet[object] = weakref.WeakSet()
        self._bench_lock = threading.RLock()

    @classmethod
    def opened_on(cls, folder: Path) -> Studio:
        """A game opened straight on ``folder`` (the command line): in a Godot project its work
        is the project's smidja/, made with its .gdignore; any other folder is its own, and so
        is a project the workbench already worked in at its top (a game from before ADR 0006)."""
        game = godot_project.project_of(folder)
        work = godot_project.work_root(game)
        if work == game or (game / DIRNAME).is_dir():
            return cls(game)
        godot_project.prepare(work)
        return cls(work, game_folder=game)

    def _add_line(self, name: str, line) -> None:
        """A line of jobs, each run for the tab it was asked in."""
        line.tab_of = self.tabs.current_id
        line.scope = self.tabs.using
        self.lines.add(name, line)

    def close(self) -> None:
        """A refine loop still running is asked to stop, and the lines take nothing new."""
        self.refine.close()
        self.lines.close()

    def busy(self) -> str | None:
        """What is running in this project, in a few words, or None when nothing is."""
        if self.generate.running:
            return "a render is running"
        if self.renders.busy:
            return "renders are waiting their turn"
        if self.lines.busy():
            return "a job is running"
        if any(self.refine.busy(s["id"]) for s in list(self.refine.sessions)):
            return "a refine loop is running"
        return None

    # ---- the current tab's prompts and pipeline -----------------------------

    @property
    def prompts(self) -> PromptsStage:
        """The current generate tab's prompts."""
        return self.tabs.current().prompts

    @property
    def pipeline(self) -> str | None:
        """The preset ref the current tab renders with, or None when none was chosen."""
        return self.tabs.current().pipeline

    @pipeline.setter
    def pipeline(self, ref: str | None) -> None:
        self.tabs.current().pipeline = ref

    # ---- the build half ----------------------------------------------------

    def sources(self) -> list[dict]:
        """The footage this game reads besides its folder (see ``sources``): each a folder of
        frames opened as a set, with the output root its picks and cutouts go to. A project
        opened on a folder of frames (``frames``) has that folder as its first."""
        found = sources.load(self.folder)
        external = self._external()
        if external is not None and not any(sources.same_path(s["path"], external) for s in found):
            found.insert(
                0,
                {
                    "id": "",
                    "label": external.name,
                    "path": str(external),
                    "output_root": str(self.output_root),
                },
            )
        return found

    def sets(self) -> list[dict]:
        """The game's frame sets: those built here, then one per footage folder (``source``
        naming it) unless a set built here has its name. Each says whether it waits for a
        pick (``waits_for_pick``, see ``_waits_for_pick``), and what its row says (``with_rows``):
        its id, whose it is and what it was made from."""
        return self.with_rows(self._listed())

    def with_rows(self, listed: list[dict[str, object]]) -> list[dict[str, object]]:
        """Each set of ``listed`` with its row's id, character and what it was made from (a set
        on disk with no row is given one first). ``from`` names the set it was made from as it is
        called now. A set made the old way, which a take now makes a version of, carries the
        offer to fold it into the set it was made from (``fold``, ``set_rows.fold_offer``)."""
        self.set_rows.adopt(listed)
        rows = self.set_rows.by_name()
        every = self.set_rows.every() if rows else {}
        return [
            _with_row(held, rows.get(str(held["name"])), every, self.fold_offer) for held in listed
        ]

    def fold_offer(self, row: SetRow, every: Mapping[str, SetRow]) -> FoldOffer | None:
        """The offer to fold the set ``row`` into the set it was made from
        (``set_rows.fold_offer``); ``every`` is every row by id."""
        return fold_offer(row, every, self.next_version, self.version_count)

    def next_version(self, name: str) -> int:
        """The number the set ``name``'s next version takes, read as kept (a set with only its
        own frames: 2)."""
        held = stored_versions(self.output_root_of(name), name)
        return int(held.get("next") or 2) if held is not None else 2

    def version_count(self, name: str) -> int:
        """How many versions the set ``name`` has, read as kept (one with only its own frames)."""
        held = stored_versions(self.output_root_of(name), name)
        return len(held["versions"]) if held is not None else 1

    def _listed(self) -> list[dict[str, object]]:
        ids = {name: row["id"] for name, row in self.set_rows.by_name().items()}
        built: list[dict[str, object]] = [
            {**s, "waits_for_pick": self._waits_for_pick(s, ids.get(s["name"]))}
            for s in frameset.list_sets(self.folder)
        ]
        names = {str(s["name"]) for s in built}
        for source in self.sources():
            folder = Path(source["path"])
            if folder.name in names or not folder.is_dir():
                continue
            names.add(folder.name)
            built.append(
                {
                    "name": folder.name,
                    "path": str(folder),
                    "count": frameset.picture_count(folder),
                    "created": None,
                    "updated": None,
                    "from": None,
                    "kind": "footage",
                    # A footage folder is read as it is; its picks may be the command line's,
                    # kept where this game does not look.
                    "waits_for_pick": False,
                    "external": True,
                    "source": source["label"],
                    "source_id": source["id"],
                }
            )
        return built

    def _row_of(
        self,
        built: dict[str, object],
        character_id: str | None = None,
        version: int | None = None,
    ) -> str | None:
        """The row of the set ``built`` just wrote, made once (``built["id"]``): how it was made,
        from which set and ``version`` (its current when none is named), and whose it is
        (``character_id``, else its source's)."""
        if "id" not in built:
            source = _mapping(built.get("source"))
            render = source.get("render_id")
            how: MadeSet = {
                "made_how": str(source.get("kind") or "renders"),
                "source_render_id": render if isinstance(render, str) else None,
                "character_id": character_id,
            }
            made_from = source.get("set")
            if isinstance(made_from, str) and made_from != built["name"]:
                how["made_from_set"] = self.set_rows.id_of(made_from)
                how["made_from_version"] = version or self._current_version(made_from)
            built["id"] = self.set_rows.made(str(built["name"]), how)
        made = built["id"]
        return made if isinstance(made, str) else None

    def _current_version(self, name: str) -> int | None:
        """The number of the version a set is at; None when it cannot be read."""
        try:
            versions = self._versions_of(name)
            return versions.current if versions.exists() else 1
        except (Missing, OSError, ValueError):
            return None

    def _waits_for_pick(self, built: frameset.ListedSet, set_id: str | None = None) -> bool:
        """Whether a set built here still waits for its frames to be picked: one built from
        renders, a video or a folder with no picks saved and nothing cut out or packed from it
        either (work that went on without a pick does not wait for one). A set made from another
        (mirror, copy, resize, remove background, an edit) holds what its source's picks left,
        and never waits. Read from the output folders the build steps read, not from the
        activity log: a set with a version after its first was picked or edited."""
        if built.get("from"):
            return False
        name = built["name"]
        root = Path(self.output_root)
        # Read as kept, without reading a set from before versions in: its picks are one.
        held = stored_versions(root, name)
        picked = root / "picked" / name
        if (held is not None and len(held["versions"]) > 1) or images_in(picked):
            return False
        cutouts = root / "cutouts" / name
        cut = cutouts.is_dir() and any(p.suffix == ".png" for p in cutouts.iterdir())
        owned = sheets.of_set(root, name, set_id)
        packed = any((root / "sheets" / f"{s}.png").is_file() for s in owned)
        return not cut and not packed

    def _footage(self, name: str) -> dict | None:
        """The footage folder that is the set ``name``, unless a set built here has that name."""
        if (frameset.frames_root(self.folder) / name / frameset.MANIFEST).is_file():
            return None
        return next(
            (
                s
                for s in self.sources()
                if Path(s["path"]).name == name and Path(s["path"]).is_dir()
            ),
            None,
        )

    def output_root_of(self, name: str | None) -> Path:
        """Where the build half writes for the set ``name``: its footage folder's output root, else the game's."""
        footage = self._footage(name) if name else None
        return Path(footage["output_root"]) if footage else self.output_root

    def renders_not_in_set(self, kept: set[str]) -> list[str]:
        """Kept renders (``kept``: the render ids the library holds) the open frame set was not
        built from, oldest first.

        What "add to it" would bring in. Empty when no set is open, when the set
        is a folder of frames or a video (it has no renders to compare with), or
        when everything kept is already in it.
        """
        if self.active_set is None:
            return []
        try:
            frames = frameset.read_set(self.folder, self.active_set)["frames"]
        except (KeyError, ValueError, OSError):
            return []
        have = {f.get("render_id") for f in frames} - {None}
        if not have:
            return []
        return [
            i["id"] for i in self.generate.snapshot() if i["id"] in kept and i["id"] not in have
        ]

    def _external(self) -> Path | None:
        return self.frames if self.frames is not None and self.frames.is_dir() else None

    def _folder_of(self, name: str) -> Path:
        """Where a set's frames are. ``frameset.missing`` when there is no such set."""
        # A plain path, not set_path: a footage folder's name need not be a
        # name this app would let anyone give a set.
        footage = self._footage(name)
        if footage is not None:
            return Path(footage["path"])
        frameset.read_set(self.folder, name)
        return frameset.set_path(self.folder, name)

    def free_set_name(self, wanted: str) -> str:
        """``wanted``, numbered on until neither a set nor a sheet named apart has it."""
        return frameset.free_name(self.folder, wanted, sheets.owners(self.output_root))

    def _refuse_sheets_name(self, name: str) -> None:
        """Refuse a new set the name of a sheet named apart; a set there already keeps its name."""
        if not frameset.set_path(self.folder, name).exists():
            sheets.refuse_set_name(self.output_root, name)

    def build(
        self,
        render_ids: list[str],
        name: str,
        *,
        order: str = "given",
        mode: str = "new",
        from_set: str | None = None,
        opens: bool = True,
    ) -> dict:
        """Copy the chosen renders into a frame set and open it (unless ``opens`` is False: an
        agent's tool makes sets without changing the one the person has open).

        An unknown render id is a KeyError and nothing is written. The set
        becomes the active one, and any build stages held for an earlier set
        of that name are dropped, because their frames have changed. ``from_set``
        is the set the renders are edits of, which the new set then names as its
        source (the set bar's "↩ from").
        """
        renders = [
            self.generate.picture(
                render_id,
                "a frame set is made of pictures; choose a clip on its own "
                "with build sprites to extract its frames",
            )
            for render_id in render_ids
        ]
        source = {"kind": "edit", "set": from_set} if from_set else None
        self._refuse_sheets_name(name)
        built = frameset.build_set(
            self.folder, renders, name, order=order, mode=mode, source=source
        )
        self._row_of(built, _character_of(renders))
        counts: dict[str, int] = {}
        for render in renders:
            counts[render["id"]] = counts.get(render["id"], 0) + 1
        self._link_set(
            built,
            [
                {
                    **self.generate.history_node(render),
                    "role": "frames of",
                    "count": counts[render["id"]],
                }
                for render in {r["id"]: r for r in renders}.values()
            ],
            op="build",
        )
        return self._opened(built, mode, "renders", opens=opens)

    def _kept(self, path: str | Path) -> str:
        """Where a set's frames came from, as its manifest keeps it (``stored_paths``): from the
        game's folder when inside it, else absolute with forward slashes."""
        return to_stored(Path(path).resolve(), self.folder.resolve())

    def import_folder(
        self, path: str, name: str, *, mode: str = "new", opens: bool = True
    ) -> dict[str, object]:
        """Copy a folder's images into a frame set (natural order) and open it (unless
        ``opens`` is False)."""
        folder = Path(path)
        if not folder.is_dir():
            raise Invalid("frameset.no_folder", "no such folder: {path}", path=path)
        files = frameset.image_files(folder)
        if not files:
            raise Invalid("frameset.folder_empty", "{path} holds no images", path=path)
        self._refuse_sheets_name(name)
        built = frameset.import_set(
            self.folder,
            files,
            name,
            source={"kind": "folder", "path": self._kept(folder)},
            mode=mode,
        )
        return self._opened(built, mode, "folder", opens=opens)

    def import_picture(self, file: Path, name: str, library_id: str) -> dict:
        """One picture of the assets as a set of one frame, opened: the edit page of one
        picture works on it (``features/gallery/picture_edit.py``), and drops it when it is
        done. Made again over one of the same name."""
        source = {"kind": "picture", "library": library_id, "path": self._kept(file.parent)}
        built = frameset.import_set(self.folder, [file], name, source=source, mode="replace")
        return self._opened(built, "replace", "picture")

    def import_video(
        self,
        path: str,
        name: str,
        *,
        mode: str = "new",
        start: float | None = None,
        end: float | None = None,
        max_frames: int | None = None,
        on_progress=None,
        should_stop=None,
        render_id: str | None = None,
        opens: bool = True,
    ) -> dict:
        """Decode a video into a frame set and open it (unless ``opens`` is False: a recipe's
        step makes sets without changing the one the person has open).

        ``render_id`` names the rendered clip the video is, when it is one (see
        `import_render`); the set's source records it.

        `on_progress(kept)` hears the frames kept so far; once `should_stop()` is
        true the decode is abandoned and `Stopped` raised, leaving nothing behind.

        Decoded into a scratch folder beside the sets and copied in through the
        same path as every other set, so a refusal (a taken name) is raised
        before anything of the old set is touched, and the scratch is removed.
        """
        name = frameset.clean_name(name)
        if mode == "new" and frameset.set_path(self.folder, name).exists():
            raise Exists(
                "frameset.exists", "a set called {name} already exists in this project", name=name
            )
        frameset.refuse_case_twin(self.folder, name)
        self._refuse_sheets_name(name)
        scratch = frameset.frames_root(self.folder) / (name + ".extracting")
        shutil.rmtree(scratch, ignore_errors=True)
        try:
            _decode_video(path, scratch, start, end, max_frames, on_progress, should_stop)
            files = sorted(scratch.glob("frame_*.png"))
            source = {
                "kind": "video",
                "path": self._kept(path),
                "start": start,
                "end": end,
                "max_frames": max_frames,
            }
            if render_id is not None:
                source["render_id"] = render_id
            built = frameset.import_set(self.folder, files, name, source=source, mode=mode)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        if render_id is not None:
            self._link_clip(built, render_id, len(files), _span(start, end))
        return self._opened(built, mode, "video", opens=opens)

    def _link_clip(
        self, built: dict[str, object], render_id: str, count: int, span: str | None
    ) -> None:
        """Link the set ``built`` to the rendered clip it was decoded from, when it is known."""
        try:
            clip = self.generate.image(render_id)
        except KeyError:
            return
        self._link_set(
            built,
            [{**self.generate.history_node(clip), "role": "frames of", "count": count}],
            op="extract",
            detail=span,
        )

    def import_render(self, render_id: str, name: str, **decode) -> dict:
        """Decode a rendered clip into a frame set and open it: `import_video` on the
        render's own file. An unknown id is a KeyError; a picture or a track is refused."""
        clip = self.generate.clip(render_id, "build sprites copies pictures as they are")
        return self.import_video(clip["file"], name, render_id=render_id, **decode)

    def _versions_of(self, name: str) -> Versions:
        """A set's versions, read as kept. ``frameset.missing`` when there is no such set."""
        return Versions(self._folder_of(name), self.output_root_of(name))

    def _read_in(self, name: str) -> None:
        """A set from before versions read into them, as opening it does (``chain.versions_of``):
        a copy made of it then has its picks and cutouts, not the frames it first came with."""
        versions_of(self._folder_of(name), self.output_root_of(name))

    def frame_files(self, name: str, version: int | None = None) -> list[Path]:
        """The files of a set's frames, in order (a folder opened as a set too): its current
        version's, the frames every place shows, or those of the ``version`` named (1: the set's
        own). ``frameset.missing`` when there is no such set, ``versions.no_version`` when it has
        no such version."""
        versions = self._versions_of(name)
        number = versions.current if version is None else versions.known(version).n
        if number != 1:
            return images_in(versions.folder_of(number))
        folder = versions.folder
        try:
            frames = frameset.read_set(self.folder, name)["frames"]
        except Missing:
            frames = frameset.folder_frames(folder)
        return [folder / frame["file"] for frame in frames]

    def anchors_of(self, name: str, *, current: bool = True) -> set_anchors.Marks:
        """The pivots, boxes and points of a set's current version (its first with ``current``
        False), for a set made from it to carry (``set_anchors.carry``)."""
        return set_anchors.held(self._versions_of(name), current=current)

    def mirror(
        self,
        name: str,
        *,
        flip: str = "horizontal",
        mode: str = "new",
        source: str | None = None,
        opens: bool = True,
    ) -> dict:
        """A flipped copy of a set's current version (the open set by default), its anchors
        flipped with it, opened unless ``opens`` is False."""
        source = source or self.active_set
        if source is None:
            raise Conflict("frameset.none_open", "no frame set is open")
        self._refuse_sheets_name(name)
        self._read_in(source)
        files = self.frame_files(source)
        marks = set_anchors.flipped(self.anchors_of(source), files, flip)
        built = frameset.mirror_set(
            self.folder,
            source,
            name,
            flip=flip,
            mode=mode,
            folder=self._folder_of(source),
            files=files,
        )
        set_anchors.carry(marks, built, "mirrored_from")
        self._link_set(
            built, [{**self.set_node(source), "role": "mirrored from"}], op="mirror", detail=flip
        )
        return self._opened(built, mode, "mirror", opens=opens)

    def layered_set(self, name: str, files: list[Path], source: str) -> dict:
        """The layers place's frames, the base with its layers drawn on, as a new set made from
        ``source`` and opened (build places rethink canvas 2026-11-17: layering makes a set)."""
        if not files:
            raise Invalid("compose.base_empty", "the base set has no frames")
        self._refuse_sheets_name(name)
        built = frameset.import_set(
            self.folder, files, name, source={"kind": "layers", "set": source}, mode="new"
        )
        self._link_set(built, [{**self.set_node(source), "role": "layered from"}], op="layers")
        return self._opened(built, "new", "layers")

    def derive(
        self,
        op: str,
        *,
        frames: dict | None = None,
        key: dict | None = None,
        indices: list[int] | None = None,
        size: dict | None = None,
        normalise: dict | None = None,
        crop: dict[str, object] | None = None,
        clean: dict[str, object] | None = None,
        recolour: dict | None = None,
        redraw: Mapping[int, str] | None = None,
        place: dict[str, object] | None = None,
        warp: dict[str, object] | None = None,
        sequence: dict[str, object] | None = None,
        revision: str | None = None,
        source: str | None = None,
        opens: bool = True,
        into: str | None = None,
        name: str | None = None,
        replace: bool = False,
    ) -> dict:
        """The open set's frames (``source``'s when named), keyed, resized or normalised, as the
        set's next version, or (``into`` ``set``) as a new set made from it, opened (unless
        ``opens`` is False). With ``replace`` a version forgets the one current before it, unless
        something keeps it (``replaced`` in the answer: which, and why it stayed; null when not
        asked or for a new set).

        ``frames`` is the edit page's hand work, baked in (an ``edit`` lays on nothing else); ``key``
        with ``indices`` is "remove background" on those frames (every one when None), ``size`` is a resize of the whole
        set, ``normalise`` brings the character in every frame to one height (see
        ``sprite_workbench.size``), ``crop`` cuts the frames in ``indices`` to one box, the
        set's anchors moved with them (see ``sprite_workbench.crop``), ``clean``
        takes the strays out of the frames in ``indices`` (see ``sprite_workbench.strays``), ``recolour`` moves its colour groups by a look (see
        ``sprite_workbench.colours``), ``redraw`` puts held renders in the places of frames,
        by frame (see ``sprite_workbench.redraw``), ``place`` cuts every frame to a box of one size
        at its own place (see ``sprite_workbench.place``), ``warp`` lays every frame on a floor or a
        wall or pulls its corners (see ``sprite_workbench.warp``), ``sequence`` keeps the frames it names in
        the order it names them (see ``sprite_workbench.sequence``). A take of the same set is a version of it (sets and
        characters canvas 2026-11-22, A1): ``into`` is ``version`` unless said, except for a
        recolour, a variation, which is always a new set. A new set is called ``name``, else
        ``<source>-<suffix>`` (``-2`` on when taken), and the set it was made from stays as it
        was, the way back. The answer is the set (its ``version`` made, null for a new set), with
        the resize's or the normalise's info.
        """
        source = source or self.active_set
        if source is None:
            raise Conflict("frameset.none_open", "no frame set is open")
        into = into or "version"
        if into not in INTO:
            raise Invalid(
                "frameset.into_unknown", "into is one of {allowed}", allowed=", ".join(INTO)
            )
        bench = self.bench(source)
        bench.require_revision("edit", revision)
        stage = bench.edit
        if not stage.paths:
            raise Invalid(
                "frameset.source_empty", "{name} has no frames to make a set from", name=source
            )
        operation = operations.get(op)
        knobs = {
            "frames": frames or {},
            "key": key,
            "size": size,
            "normalise": normalise,
            "crop": crop,
            "clean": clean,
            "recolour": recolour,
            "redraw": self._redrawn(redraw),
            "place": place,
            "warp": warp,
            "sequence": sequence,
        }[operation.field]
        images, info = operations.run(stage, op, frames, knobs, indices)
        # Which of edit's frames each one was, and what it is called in the version made.
        was = [stage.paths[index].name for index in operations.order_of(info, len(stage.paths))]
        called = operations.names_of(info) or was
        answer: dict[str, object] = {
            other: None for other, each in operations.REGISTRY.items() if each.answers_info
        }
        if operation.answers_info:
            answer[op] = info
        if into == "version" and op not in NEW_SET_OPS:
            what, mark = operations.version_words(op, cast("dict[str, object]", knobs), info)
            held = cast("Workbench", bench)
            previous = held.versions.current
            version = held.note_derived(
                zip(called, images), what=what, mark=mark, anchors=operations.anchors_of(info)
            )
            # Replace: the version current before forgotten, unless something keeps it.
            replaced = held.replace_version(previous, version) if replace else None
            if replaced is not None and replaced["kept"] is None:
                version = held.versions.get(version.n)
            self.events.record(Built(set=source, count=version.count, mode="version", source=op))
            if opens and self.active_set != source:
                self.active_set = source
                self.active_sheet = None
            # Where the version's frames are, not the set's own folder (v1).
            built = frameset.as_built(self.folder, source, held.versions.folder_of(version.n))
            return {
                **built,
                "id": self.set_rows.id_of(source),
                "version": version.as_dict(),
                "replaced": replaced,
                **answer,
            }
        suffix, detail = operation.suffix(knobs, info), operation.detail(knobs, info)
        # The source's name made into a stem a set name may hold, with room left for the suffix.
        name = (
            frameset.clean_name(name)
            if name
            else self.free_set_name(f"{frameset.slug(source)}-{suffix}")
        )
        self._refuse_sheets_name(name)
        # A new set names its frames itself; each says which of the source's it was.
        named = list(zip(was, images))
        built = frameset.derive_set(self.folder, source, name, named, op=op, detail=detail)
        # Edit reads the picks once there are any, so the new set holds those, not the whole set.
        whole = (
            len(frameset.read_set(self.folder, source)["frames"])
            if self._has_manifest(source)
            else None
        )
        if whole is not None and len(stage.paths) < whole:
            built["notes"].append(
                f"made from the {len(stage.paths)} picked frames of {source}, not all {whole}"
            )
        self._link_set(
            built,
            [{**self.set_node(source), "role": operation.role}],
            op=op,
            detail=next(iter(detail.values())),
        )
        return {
            **self._opened(built, "new", op, opens=opens),
            "version": None,
            "replaced": None,
            **answer,
        }

    def _redrawn(self, chosen: Mapping[int, str] | None) -> dict[str, object] | None:
        """The redraw operation's knobs: each frame's chosen render as its file."""
        if chosen is None:
            return None
        why = "a frame is redrawn with a picture"
        return {
            "pictures": {
                index: str(self.generate.picture(render_id, why)["file"])
                for index, render_id in chosen.items()
            }
        }

    def shown_frames(self, indices: Sequence[int], revision: str | None) -> dict[str, object]:
        """The open set's frames as edit shows them, the kept hand work laid on, each kept in the
        project as a source picture: what a redraw sends, whatever the set becomes meanwhile."""
        if self.active_set is None:
            raise Conflict("frameset.none_open", "no frame set is open")
        bench = cast("Workbench", self.bench(self.active_set))
        bench.require_revision("edit", revision)
        pictures = []
        for image in redraw_frames.shown(bench.edit, indices):
            pictures.append(
                ref_id(store_reference(self.folder, picture_file.png_bytes(image), ".png"))
            )
        return {"set": self.active_set, "pictures": pictures}

    def duplicate(
        self,
        name: str,
        *,
        source: str | None = None,
        mode: str = "new",
        current: bool = True,
        opens: bool = True,
    ) -> dict[str, object]:
        """An unchanged copy of a set (the open one by default), its anchors with it, opened: the
        frames of its current version (its picks, its cutouts), or with ``current`` False those it
        was first made with; ``mode`` is building's, for a name already taken; ``opens`` False
        leaves the open set open."""
        source = source or self.active_set
        if source is None:
            raise Conflict("frameset.none_open", "no frame set is open")
        self._folder_of(source)  # frameset.missing for a set there is not
        if not self._has_manifest(source):
            raise Invalid(
                "frameset.folder_not_set",
                "{name} is a folder of frames opened as it is; import it to get a set to copy",
                name=source,
            )
        self._refuse_sheets_name(name)
        version = None if current else 1
        if current:
            self._read_in(source)
        files = self.frame_files(source, version)
        marks = self.anchors_of(source, current=current)
        built = frameset.duplicate_set(self.folder, source, name, mode=mode, files=files)
        set_anchors.carry(marks, built, "copied_from")
        parent = {**self.set_node(source), "role": "copied from"}
        self._link_set(built, [parent], op="copy", version=version)
        return self._opened(built, mode, "copy", opens=opens)

    def footprint(self, name: str) -> dict:
        """What removing a set would delete, for the page to say before it asks. ``frameset.missing`` if
        none."""
        return set_admin.footprint(self.folder, self.output_root_of(name), name)

    def remove_set(self, name: str) -> dict:
        """Delete a set and what the stages built from it; open the newest set left.

        ``frameset.missing`` when there is no such set (a folder of frames opened as it is has
        nothing to delete here). Sets made from it keep their frames. The answer is
        what was deleted and which set is open now, if any.
        """
        if not self._has_manifest(name):
            raise Missing("frameset.missing", "no frame set {name}", name=name)
        with self._bench_lock:
            self._benches.pop(name, None)
        gone = set_admin.remove(self.folder, self.output_root, name)
        if self.active_set == name:
            left = self.sets()
            self.active_set = left[0]["name"] if left else None
            self.active_sheet = None
        self.events.record(Removed(set=name, frames=gone["frames"]))
        return {**gone, "active": self.active_set}

    def fold_away(self, name: str, into: SetRow, moves: list[tuple[Path, Path]]) -> list[str]:
        """The set ``name`` is gone, folded into ``into``, its frames where ``moves`` say
        (``set_admin.hand_over_folded``): its stages are dropped and, when it was open, ``into``
        opens. Answers the sheets that are ``into``'s now."""
        with self._bench_lock:
            self._benches.pop(name, None)
        moved = set_admin.hand_over_folded(self.folder, self.output_root, name, into, moves)
        if self.active_set == name:
            self.active_set = into["name"]
            self.active_sheet = None
        return moved

    def rename_set(self, name: str, to: str) -> dict:
        """Give a set built here a new name, with what the stages built from it (see
        ``set_admin.rename``); the open set follows. A footage folder is the person's own and
        keeps its name. ``set_rename.rename_in`` refuses one its project lists; a folder added
        to the open game's sources is known only here, so it is refused here too. The answer is
        ``set_admin.rename``'s and which set is open now."""
        if self._footage(name) is not None:
            raise Invalid(
                "frameset.rename_footage",
                "{name} is a folder of yours, read as it is; it keeps its name",
                name=name,
            )
        if not self._has_manifest(name):
            raise Missing("frameset.missing", "no frame set {name}", name=name)
        with self._bench_lock:
            self._benches.pop(name, None)
            done = set_admin.rename(self.folder, self.output_root, name, to)
            self._benches.pop(done["name"], None)
        if self.active_set == name:
            self.active_set = done["name"]
        return {**done, "active": self.active_set}

    def _has_manifest(self, name: str) -> bool:
        try:
            frameset.read_set(self.folder, name)
        except Missing:
            return False
        return True

    def set_node(self, name: str) -> dict:
        """A frame set of this project as the history names and shows it: by its row's id (by its
        name while it has none), shown by its first frame."""
        try:
            frames = frameset.read_set(self.folder, name)["frames"]
        except (KeyError, ValueError, OSError):
            frames = []
        first = frameset.set_path(self.folder, name) / frames[0]["file"] if frames else None
        return lineage.node(
            lineage.ref("frameset", self.folder, self.set_rows.key(name)),
            file=first,
            label=name,
            prompt=frames[0].get("prompt") if frames else None,
        )

    def _link_set(
        self,
        built: dict[str, object],
        parents: list[dict[str, object]],
        *,
        op: str,
        detail: str | None = None,
        version: int | None = None,
    ) -> None:
        """Record what a set was made from, at ``version`` (its current when none is named). The
        set stands whether or not the home can be written."""
        self._row_of(built, version=version)
        lineage.link(self.folder, self.set_node(str(built["name"])), parents, op=op, detail=detail)

    def _reset_set(self, name: str, mode: str) -> None:
        """Drop the build stages held for a set that was just written, and, when it was
        replaced, the versions and cutouts of what it was: they address frames by position,
        and those are other frames now (edit and pack would read the old incarnation's)."""
        with self._bench_lock:
            self._benches.pop(name, None)
        if mode == "replace":
            # Added to, the versions stay: each is a snapshot of its own frames.
            Versions(frameset.set_path(self.folder, name), self.output_root).reset()
            for stage in ("picked", "cutouts"):
                shutil.rmtree(Path(self.output_root) / stage / name, ignore_errors=True)

    def _opened(self, built: dict, mode: str, source: str, *, opens: bool = True) -> dict:
        self._reset_set(built["name"], mode)
        self._row_of(built)
        if opens:
            self.active_set = built["name"]
            self.active_sheet = None
        self.events.record(
            Built(set=built["name"], count=len(built["frames"]), mode=mode, source=source)
        )
        return built

    def open_set(self, name: str) -> None:
        """Make an existing set the active one, on its own sheet. ``frameset.missing`` when there is
        none."""
        self._folder_of(name)
        self.active_set = name
        self.active_sheet = None

    def close_set(self) -> None:
        """Leave no set open: the frame places show what was open lately (their last tab closed)."""
        self.active_set = None
        self.active_sheet = None

    def sheets(self) -> list[sheets.SheetRow]:
        """The game's sheets by name, each with the set it is packed from."""
        listed = self.sets()
        ids = {s["id"]: s["name"] for s in listed if s.get("id")}
        return sheets.list_sheets(self.output_root, [s["name"] for s in listed], ids)

    def open_sheet(self, name: str) -> None:
        """Open the sheet ``name``: its set, packing under that name."""
        listed = self.sets()
        ids = {s["id"]: s["name"] for s in listed if s.get("id")}
        owner = sheets.owner_of(self.output_root, name, [s["name"] for s in listed], ids)
        if owner is None:
            raise Missing("sheet.no_such", "no sheet {name}", name=name)
        self.open_set(owner)
        self.active_sheet = name if name != owner else None

    def new_sheet(self, name: str, set_name: str) -> None:
        """Start a sheet called ``name`` packed from ``set_name``, and open it."""
        name = frameset.clean_name(name)
        self._folder_of(set_name)
        if not sheets.free(self.output_root, name):
            raise Exists("sheet.exists", "a sheet called {name} is there already", name=name)
        if name != set_name:
            twin = next((s["name"] for s in self.sets() if same_name(s["name"], name)), None)
            if twin is not None:
                raise Exists(
                    "sheet.set_exists",
                    "a set called {name} is there already, and its own sheet has that name",
                    name=twin,
                )
            sheets.record_owner(self.output_root, name, self.set_rows.id_of(set_name) or set_name)
        self.open_sheet(name)

    def unmeasured_frames(self, name: str | None = None) -> int | None:
        """How many frames the next `bench()` will measure, or None when the
        set is already measured (or none is open), so nothing is to be waited for."""
        name = name or self.active_set
        if name is None or name in self._benches:
            return None
        from frame_picker.images import find_images

        return len(find_images(self._folder_of(name)))

    def bench(self, name: str | None = None, on_progress=None):
        """The build stages for a set (the active one by default).

        Made on first use and kept, since sprite-workbench's `Workbench`
        measures every frame when it is built; `on_progress(scanned, runs)`
        hears that measuring and is never called for a set already held.
        ``frameset.missing`` when there is no such set, so a route can say 404.
        """
        name = name or self.active_set
        if name is None:
            raise Conflict("frameset.none_open", "no frame set is open")
        with self._bench_lock:
            if name not in self._benches:
                folder = self._folder_of(name)
                # Imported here: the build half is a heavy import that a
                # make-only session never needs.
                from sprite_workbench import Workbench

                made = Workbench(
                    folder, output_root=self.output_root_of(name), on_progress=on_progress
                )
                # What else holds its versions (a sheet, a link, the library), so forgetting one
                # refuses those too (services/version_holds.py).
                made.version_holds = lambda name=name: self.version_holds(name)
                self._benches[name] = made
                self._made.add(self._benches[name])
            bench = self._benches[name]
            # The open set packs the sheet opened with it; any other set its own.
            use_sheet = getattr(bench, "use_sheet", None)
            if callable(use_sheet):
                use_sheet(self.active_sheet if name == self.active_set else None)
            return bench

    def version_holds(self, name: str) -> dict[int, Kept]:
        """The versions of the set ``name`` that a sheet, a catalog link or the library names."""
        return held_versions(
            self.folder, self.output_root_of(name), name, self.set_rows.id_of(name)
        )

    def forget_bench(self, name: str) -> None:
        """Drop the stages held for the set ``name``, so the next page that reads it measures
        what is on disk now: its versions changed from outside them, or were pruned away."""
        with self._bench_lock:
            self._benches.pop(name, None)

    def holds(self, bench: object) -> bool:
        """Whether ``bench`` is the build stages of one of this studio's sets."""
        with self._bench_lock:
            return bench in self._made

    def state(self) -> dict:
        """The whole studio as the page sees it."""
        return {
            "folder": str(self.folder),
            # The folder the game was opened on, and whether it is a Godot project (its work,
            # ``folder``, then the project's smidja/).
            "game_folder": str(self.game_folder),
            "godot": self.godot,
            # Where sync and the exports write in the project: its art folder (godot_sync.py).
            "art_folder": str(self.game_folder / godot_project.art_of(self.folder))
            if self.godot
            else None,
            "renders_dir": str(self.generate.renders_dir),
            "output_root": str(self.output_root),
            "stages": {
                "prompts": {"count": self.prompts.count},
                "generate": {"count": self.generate.count, "failed": self.generate.failed_count},
            },
            "build": {"sets": self.sets(), "active": self.active_set, "sheet": self.active_sheet},
        }


def _mapping(value: object) -> Mapping[str, object]:
    """``value`` when it is a JSON object, else an empty one."""
    return cast("Mapping[str, object]", value) if isinstance(value, dict) else {}


def _character_of(renders: Sequence[Mapping[str, object]]) -> str | None:
    """The catalog character a set built from ``renders`` is of: the one the first render that
    names one was made for."""
    for render in renders:
        held = _mapping(render.get("character")).get("id")
        if held:
            return str(held)
    return None


def _with_row(
    listed: Mapping[str, object],
    row: SetRow | None,
    every: dict[str, SetRow],
    offer: Callable[[SetRow, Mapping[str, SetRow]], FoldOffer | None],
) -> dict[str, object]:
    """A listed set with what its row says; one with no row (no catalog yet) as it was.
    ``offer`` is the studio's ``fold_offer``."""
    if row is None:
        return {**listed, "id": None, "fold": None}
    source = every.get(row["made_from_set"] or "")
    return {
        **listed,
        "id": row["id"],
        "character_id": row["character_id"],
        "made_from_set": row["made_from_set"],
        "made_from_version": row["made_from_version"],
        "source_render_id": row["source_render_id"],
        "source_clip_id": row["source_clip_id"],
        "from": source["name"] if source is not None else listed.get("from"),
        "fold": None if listed.get("external") else offer(row, every),
    }
