"""Where each stage reads and writes: the chain, held in one place.

A set's frames have versions (``versions.py``): its own folder first, then every pick and
edit save; going back switches the current to an older one. Pick, pack, animate and compose read the current version; edit reads
the version it works on (``edit_base``) with its kept hand work, and its save is the next
version. Outputs land under one root with the names the command line chain uses:
``<root>/versions/<name>/``, ``<root>/cutouts/<name>/`` (edit's output and its kept work),
``<root>/sheets/<sheet>.png`` and ``<root>/anims/<sheet>.<animation>.<suffix>``.

Animations are made on the saved sheet: the animate stage is the sheet's frames and the named
animations its atlas carries, and there is none until a sheet is saved. A sheet is named
(``sheet``); a set's own sheet has the set's name. Compose is made on it too: its base is one
of those animations, played from the current frames (where the anchors are).
"""

from __future__ import annotations

import hashlib
import shutil
import threading
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from PIL import Image

from animation_builder.sheet import is_sheet
from frame_picker.images import find_images

from . import anchors as anchor_marks
from . import work as kept_work
from .animate import SUFFIX, SheetStage
from .edit import EditStage
from .outputs import images_in
from .pack import PackStage, packed_from
from .pick import PickStage
from .versions import Folded, Holds, MadeCurrent, Replaced, Version, Versions, VersionSpace, space

Progress = Callable[[int, int], None]


def _legacy_cutouts_current(
    folder: Path, picked: Path, cutouts: Path, recursive: bool, sort: str
) -> bool:
    """Whether a set from before versions had cutouts saved from the frames edit read then
    (its picks once there were any, else its frames)."""
    edit = picked if images_in(picked) else folder
    stand = kept_work.cutouts_of(cutouts, find_images(edit, recursive=recursive, sort=sort))
    return stand == "current"


def _no_holds() -> Holds:
    """Nothing holds a version besides the set itself: a workbench with no host."""
    return {}


def versions_of(
    folder: str | Path, output_root: str | Path, *, recursive: bool = False, sort: str = "natural"
) -> Versions:
    """The versions of the set ``folder``, a set from before versions read into them first."""
    folder, output_root = Path(folder), Path(output_root)
    versions = Versions(folder, output_root)
    if not versions.exists():
        picked = output_root / "picked" / versions.name
        cutouts = output_root / "cutouts" / versions.name
        if images_in(picked) or images_in(cutouts):
            current = _legacy_cutouts_current(folder, picked, cutouts, recursive, sort)
            versions.adopt(picked, cutouts, current)
    return versions


def current_frames(folder: str | Path, output_root: str | Path) -> Path:
    """Where the current version of the set ``folder`` is: what pack, compose and a layer read."""
    return versions_of(folder, output_root).current_folder()


def shown_frames(folder: str | Path, output_root: str | Path) -> Path:
    """``current_frames`` for a host that only looks (an export's plan, a thumbnail): where they
    are, writing nothing. A set from before versions is not read into them, so its frames are
    where reading it in would copy them from: its cutouts while they are of what edit read then,
    else its picks, else its own."""
    folder, output_root = Path(folder), Path(output_root)
    versions = Versions(folder, output_root)
    if versions.exists():
        return versions.current_folder()
    picked = output_root / "picked" / versions.name
    cutouts = output_root / "cutouts" / versions.name
    if images_in(cutouts) and _legacy_cutouts_current(folder, picked, cutouts, False, "natural"):
        return cutouts
    return picked if images_in(picked) else folder


def _revision(folder: Path, paths: Iterable[Path]) -> str:
    """A stamp of a stage's input files and their manifest: names, sizes, times.

    A save writes over the same folder, so the path alone cannot tell a page
    that the frames under it changed; this can, and a page keys what it holds
    and the images it asks for on it. The manifest is in it because picks are
    copied with their source's times: the same names and sizes again would
    otherwise stamp the same.
    """
    digest = hashlib.sha1()
    # Versions may hold the very same files (going back hard-linked them before 2026-11-22): the
    # folder tells them apart.
    digest.update(str(folder).encode())
    for path in [*paths, folder / "manifest.json"]:
        try:
            stat = path.stat()
        except OSError:
            continue
        digest.update(f"{path.name}|{stat.st_size}|{stat.st_mtime_ns}\n".encode())
    return digest.hexdigest()[:12]


def _edit_line(summary: Mapping[str, object]) -> str:
    """What an edit save did, from its summary, as its version's line."""
    edited = summary.get("edited") or 0
    if summary.get("resize"):
        return "resized"
    if summary.get("keyed") and not edited:
        return "cut out"
    if edited:
        return f"edited {edited} frame" + ("" if edited == 1 else "s")
    return "saved from edit"


class StaleStage(Exception):
    """A page asked for something on frames that are no longer the ones it opened with."""


class NoSheet(ValueError):
    """Animate was asked for something before the set had a saved sheet."""


class Workbench:
    """One frame set, its versions, and the stages they flow through.

    ``sheet`` names the sheet this workbench packs and animates (the set's own name by default):
    a set can be on several sheets, each with a workbench of its own.
    """

    def __init__(
        self,
        folder: str | Path,
        *,
        output_root: str | Path = "out",
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
        on_progress: Progress | None = None,
        sheet: str | None = None,
    ) -> None:
        self.folder = Path(folder)
        self.recursive = recursive
        self.sort = sort
        self.force = force
        self.output_root = Path(output_root)
        self._on_progress = on_progress
        self.name = self.folder.resolve().name
        self.sheet_name = sheet or self.name
        self.versions = versions_of(self.folder, self.output_root, recursive=recursive, sort=sort)
        # What else holds which version (a sheet packed from it, a link naming it): the host's to
        # say, so forgetting refuses those too. Nothing, on its own.
        self.version_holds: Callable[[], Holds] = _no_holds
        self._pick: PickStage | None = None
        self._aim(edit=True)
        # Pick measures every frame of the current version when it is made: made now, so the
        # first look at a set is the one wait (on_progress hears it), not the pick page's.
        _ = self.pick
        self._animate: SheetStage | None = None
        self._sheet_lock = threading.Lock()
        # Held while picks are written and made a version: the pick scratch is one per set.
        self.picking = threading.Lock()
        self.note_saved_sheet()

    def _aim(self, *, edit: bool) -> None:
        """Aim the stages at the versions as they are now: pick and pack at the current one,
        and edit (when ``edit``) at the one it works on. The sheet stays what it is until it is
        packed again."""
        current = self.versions.current_folder()
        # Pick measures every frame when it is made: made when first asked for, per version.
        held = self._pick
        if held is not None and held.folder != self.pick_folder():
            self._pick = None
        if edit:
            self.edit = EditStage(
                self.versions.edit_folder(),
                output=self.cutouts_folder(),
                recursive=self.recursive,
                sort=self.sort,
                force=self.force,
                first=self.versions.folder_of(1),
            )
        self.pack = PackStage(
            current,
            recursive=self.recursive,
            sort=self.sort,
            force=self.force,
            pictures=self.output_root / "pack" / f"{self.sheet_name}-pictures",
            name=self.name,
        )

    @property
    def pick(self) -> PickStage:
        """The pick stage on what it chooses from (its save is the next version)."""
        source = self.pick_folder()
        held = self._pick
        if held is None or held.folder != source:
            held = PickStage(
                source,
                output=self.versions.pick_scratch(),
                recursive=self.recursive,
                sort=self.sort,
                force=True,
                on_progress=self._on_progress,
            )
            self._pick = held
        return held

    def use_sheet(self, sheet: str | None) -> None:
        """Pack and animate the sheet named ``sheet`` (the set's own name when None): the set
        opened from another sheet it is on, or a new sheet started from it."""
        name = sheet or self.name
        if name == self.sheet_name:
            return
        self.sheet_name = name
        self._aim(edit=False)
        self.note_saved_sheet()

    def cutouts_folder(self) -> Path:
        """Edit's output and its kept hand work."""
        return self.output_root / "cutouts" / self.name

    def current_folder(self) -> Path:
        return self.versions.current_folder()

    def pick_folder(self) -> Path:
        """What pick chooses from: the frames the current pick was made from, when it is one."""
        return self.versions.folder_of(self.versions.pick_source())

    # ---- versions ------------------------------------------------------------------

    def note_saved_picks(self, picked: int | None = None) -> Version:
        """The pick save as the next version; every stage reads it (edit starts on it)."""
        count = picked if picked is not None else len(images_in(self.versions.pick_scratch()))
        whole = len(images_in(self.pick_folder()))
        what = f"picked {count} of {whole}" if whole and whole != count else f"picked {count}"
        version = self.versions.picked(what=what)
        self._aim(edit=True)
        return version

    def note_saved_edit(
        self,
        summary: Mapping[str, object] | None = None,
        *,
        what: str | None = None,
        mark: str | None = None,
    ) -> Version:
        """Edit's cutouts as the next version; pick, pack and animate read it. ``what`` is what
        made it when the save names that (``operations.made_line``, with its ``mark``); else the
        summary says."""
        version = self.versions.edited(
            self.cutouts_folder(), what=what or _edit_line(summary or {}), mark=mark
        )
        self._aim(edit=False)
        return version

    @contextmanager
    def _scratch(self) -> Iterator[Path]:
        """The folder a version's frames are written in first, gone after whatever happens (it is
        moved into the versions when one is made of it)."""
        scratch = self.versions.derive_scratch()
        try:
            yield scratch
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def note_derived(
        self,
        images: Iterable[tuple[str, Image.Image]],
        *,
        what: str,
        mark: str,
        anchors: Mapping[str, object] | None = None,
    ) -> Version:
        """Frames an operation made of edit's (``operations.run``: a background removed, a
        resize, a normalise, a crop, the hand work baked in) as the next version, each under the
        name of the frame it was made from, as a PNG. Every stage reads it; edit works on it.
        ``anchors`` are the set's marks moved with the frames (a crop's), written beside them."""
        with self._scratch() as scratch:
            for name, image in images:
                image.save(scratch / Path(name).with_suffix(".png").name)
            if anchors is not None:
                anchor_marks.write(scratch, dict(anchors))
            version = self.versions.derived(scratch, what=what, mark=mark)
        self._aim(edit=True)
        return version

    def note_removed(
        self, frames: Iterable[Path], marks: dict[str, object], *, what: str, detail: str | None
    ) -> Version:
        """Edit's frames but the ones taken out (``frames``, the ones kept, copied as they are,
        with the anchors ``marks`` beside them) as the next version, edit working on it with its
        hand work (``Versions.removed``)."""
        with self._scratch() as scratch:
            for path in frames:
                shutil.copy2(path, scratch / path.name)
            anchor_marks.write(scratch, marks)
            version = self.versions.removed(scratch, what=what, detail=detail)
        self._aim(edit=True)
        return version

    def note_folded(self, other: Versions, *, what: str, mark: str) -> Folded:
        """Every version of another set copied in after this one's, its current the newest: a set
        once made from this one folded back into it (``Versions.folded``). Every stage reads it."""
        folded = self.versions.folded(other, what=what, mark=mark)
        self._aim(edit=True)
        return folded

    def make_current(self, n: int) -> MadeCurrent:
        """``Versions.make_current`` on this set (a switch, no version made), the stages aimed
        at it after: edit at what it works on then."""
        answer = self.versions.make_current(n)
        self._aim(edit=True)
        return answer

    def forget_version(self, n: int) -> None:
        self.forget_versions([n])

    def forget_versions(self, numbers: Iterable[int]) -> None:
        """These versions and their frames gone, all or none: not one the set keeps, nor one the
        host says holds it (``version_holds``; ``Versions.forget_all``)."""
        self.versions.forget_all(list(numbers), self.version_holds())

    def replace_version(self, previous: int, made: Version) -> Replaced:
        """A save asked to replace: ``previous`` (the current before it made ``made``) forgotten,
        unless the set keeps it or the host says something holds it (``Versions.replace``)."""
        return self.versions.replace(previous, made.n, self.version_holds())

    def version_space(self) -> VersionSpace:
        """What each version takes on disk and why it stays, when it does (``versions.space``)."""
        held = space(self.output_root, self.name, self.version_holds())
        return held or {"versions": [], "removable": 0}

    def note_saved_sheet(self) -> None:
        """Re-read the saved sheet the animate stage plays, or have none."""
        sheet = self.sheet_output()
        with self._sheet_lock:
            self._animate = SheetStage(sheet, force=self.force) if is_sheet(sheet) else None

    @property
    def animate(self) -> SheetStage | None:
        """The animate stage on the sheet as it is on disk now, or None without one.

        Its frames are cut out of the sheet's picture once; a picture written since (packed again
        here or by anything else, or a sheet of another name after picks or cutouts re-aimed
        the chain) is cut again, so the animations never play the frames of a sheet that is gone.
        """
        sheet = self.sheet_output()
        held = self._animate
        if held is None and not is_sheet(sheet):
            return None
        if held is not None and held.sheet == sheet and held.is_current():
            return held
        self.note_saved_sheet()
        return self._animate

    def sheet_stage(self) -> SheetStage:
        """The animate stage, or refuse: animations are made on a saved sheet."""
        if self.animate is None:
            raise NoSheet(f"{self.name} has no saved sheet yet; pack it first")
        return self.animate

    def sheet_output(self) -> Path:
        return self.output_root / "sheets" / f"{self.sheet_name}.png"

    def anim_output(self, fmt: str, name: str) -> Path:
        """Where a preview file of the sheet's animation ``name`` goes."""
        return self.output_root / "anims" / f"{self.sheet_output().stem}.{name}{SUFFIX[fmt]}"

    def stage_revision(self, stage: str) -> str:
        """The stamp of the frames ``stage`` reads now (see ``_revision``)."""
        if stage == "pick":
            # What pick chooses from (the current pick's base), not the pick itself.
            source = self.pick_folder()
            return _revision(source, find_images(source, recursive=self.recursive, sort=self.sort))
        if stage == "animate":
            # The sheet's picture, not its atlas: storing an animation writes the atlas, and
            # the page that stored it must not be made again for that.
            sheet = self.sheet_output()
            return _revision(sheet.parent, [sheet]) if self.animate is not None else "none"
        if stage == "compose":
            stage = "pack"
        held = {"edit": self.edit, "pack": self.pack}[stage]
        return _revision(held.folder, held.paths)

    def sheet_behind(self) -> bool:
        """Whether the saved sheet is of other frames than the current version's: packed from
        another version of the set (its atlas says which folder), or from frames written since.
        The animations play the sheet as saved, and the sheet step's preview already shows the
        new frames."""
        try:
            saved = self.sheet_output().stat().st_mtime_ns
        except OSError:
            return False
        folder = self.pack.folder
        packed = packed_from(self.sheet_output())
        own = packed is not None and (
            packed == self.folder.resolve() or packed.parent == self.versions.root.resolve()
        )
        # Another folder (picks or cutouts from before versions) says nothing: the times do.
        if own and packed != folder.resolve():
            return True
        for path in [folder, *self.pack.paths, folder / "manifest.json"]:
            try:
                if path.stat().st_mtime_ns > saved:
                    return True
            except OSError:
                continue
        return False

    def require_revision(self, stage: str, revision: str | None) -> None:
        """Refuse a write made on other frames than the page's: it was opened on a set or a
        pick that has since changed (another tab, a new save upstream), and what it sends
        is addressed to frames by position. A page that names no revision is not checked."""
        if revision is not None and revision != self.stage_revision(stage):
            raise StaleStage(
                f"the frames {stage} reads have changed since this page opened "
                "(another tab, or a new version saved); reload the page"
            )

    def require_sheet(self, sheet: str | None) -> None:
        """Refuse a sheet saved from a page that shows another one: two sheets of one set read
        the same frames, so the revision cannot tell them apart. None is not checked."""
        if sheet is not None and sheet != self.sheet_name:
            raise StaleStage(
                f"the sheet {self.sheet_name} is open now, not {sheet}; reload the page"
            )

    def state(self) -> dict:
        """The whole workbench as the page sees it."""
        return {
            "input": str(self.folder),
            "output_root": str(self.output_root),
            "sheet": self.sheet_name,
            "versions": self.versions.as_dict(),
            "stages": {
                "pick": {
                    "input": str(self.pick_folder()),
                    "output": str(self.versions.pick_scratch()),
                    "count": len(images_in(self.pick_folder())),
                    "version": self.versions.pick_source(),
                    "revision": self.stage_revision("pick"),
                },
                "edit": {
                    "input": str(self.edit.folder),
                    "output": str(self.edit.output),
                    "count": self.edit.count,
                    "version": self.versions.edit_base,
                    "revision": self.stage_revision("edit"),
                },
                "pack": {
                    "input": str(self.pack.folder),
                    "output": str(self.sheet_output()),
                    "count": self.pack.count,
                    "version": self.versions.current,
                    "revision": self.stage_revision("pack"),
                },
                "animate": {
                    "input": str(self.animate.sheet) if self.animate else None,
                    "sheet": str(self.animate.sheet) if self.animate else None,
                    "count": self.animate.count if self.animate else 0,
                    "animations": self.animate.animations if self.animate else [],
                    "revision": self.stage_revision("animate"),
                },
                # Compose rides one of the sheet's animations, over the frames pack reads;
                # its layers come from the host.
                "compose": {
                    "input": str(self.pack.folder),
                    "count": self.pack.count,
                    "revision": self.stage_revision("compose"),
                },
            },
        }
