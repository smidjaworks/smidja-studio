"""Where each stage reads and writes: the chain, held in one place.

The pick stage reads the folder the workbench was opened on. The edit
stage reads whatever the pick stage has written -- a folder left by an
earlier session counts, and so does a save from the page, which re-aims the
rest of the chain on the spot. The pack and animate stages read the edit
stage's cutouts while those were saved from the frames edit reads now; cutouts
of other frames (picks saved again since) are behind, and pack reads what edit
reads until they are cut out again. ``stage_inputs`` is the one place that is
decided, from what is on disk, so a workbench built anew reads what the live
one did. Outputs land under one root with the same names the command
line chain uses: ``<root>/picked/<name>/``, ``<root>/cutouts/<name>/``,
``<root>/sheets/<name>.png`` and ``<root>/anims/<name>.<animation>.<suffix>``.

Animations are made on the saved sheet: the animate stage is the sheet's
frames and the named animations its atlas carries, and there is none until a
sheet is saved. Compose is made on it too: its base is one of those
animations, played from the frames pack reads (where the anchors are).
"""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from animation_builder.sheet import is_sheet
from frame_picker.images import find_images

from . import work as kept_work
from .animate import SUFFIX, SheetStage
from .edit import EditStage
from .outputs import images_in
from .pack import PackStage
from .pick import PickStage

Progress = Callable[[int, int], None]
Cutouts = Literal["none", "current", "behind"]


@dataclass(frozen=True)
class StageInputs:
    """Where a set's later stages read, and how its cutouts stand to the frames edit reads."""

    edit: Path
    pack: Path
    cutouts: Cutouts


def stage_inputs(
    folder: str | Path,
    output_root: str | Path,
    *,
    recursive: bool = False,
    sort: str = "natural",
) -> StageInputs:
    """What edit and pack read for the frames in ``folder``, from what is on disk now.

    Edit reads the picks once there are any, else the folder. Pack reads the cutouts when
    they were saved from the frames edit reads (``work.cutouts_of``); with none, or with
    cutouts of other frames, it reads what edit reads. Asked when a workbench is built and
    after every pick or edit save, so both give the same answer.
    """
    folder = Path(folder)
    name = folder.resolve().name
    picked = Path(output_root) / "picked" / name
    cutouts = Path(output_root) / "cutouts" / name
    edit = picked if images_in(picked) else folder
    stand = kept_work.cutouts_of(cutouts, find_images(edit, recursive=recursive, sort=sort))
    return StageInputs(edit=edit, pack=cutouts if stand == "current" else edit, cutouts=stand)


def _revision(folder: Path, paths: Iterable[Path]) -> str:
    """A stamp of a stage's input files and their manifest: names, sizes, times.

    A save writes over the same folder, so the path alone cannot tell a page
    that the frames under it changed; this can, and a page keys what it holds
    and the images it asks for on it. The manifest is in it because picks are
    copied with their source's times: the same names and sizes again would
    otherwise stamp the same.
    """
    digest = hashlib.sha1()
    for path in [*paths, folder / "manifest.json"]:
        try:
            stat = path.stat()
        except OSError:
            continue
        digest.update(f"{path.name}|{stat.st_size}|{stat.st_mtime_ns}\n".encode())
    return digest.hexdigest()[:12]


class StaleStage(Exception):
    """A page asked for something on frames that are no longer the ones it opened with."""


class NoSheet(ValueError):
    """Animate was asked for something before the set had a saved sheet."""


class Workbench:
    """One folder of frames, and the stages it flows through."""

    def __init__(
        self,
        folder: str | Path,
        *,
        output_root: str | Path = "out",
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
        on_progress: Progress | None = None,
    ) -> None:
        self.folder = Path(folder)
        self.recursive = recursive
        self.sort = sort
        self.force = force
        self.output_root = Path(output_root)
        self._on_progress = on_progress

        name = self.folder.resolve().name
        self.pick = PickStage(
            self.folder,
            output=self.output_root / "picked" / name,
            recursive=recursive,
            sort=sort,
            force=force,
            on_progress=on_progress,
        )
        # A picked folder left by an earlier run counts, so the later stages open on it
        # rather than re-reading frames already thinned; cutouts made from it likewise.
        self._aim(edit=True)
        self._animate: SheetStage | None = None
        self._sheet_lock = threading.Lock()
        self.note_saved_sheet()

    def _aim(self, *, edit: bool) -> None:
        """Aim the stages after pick by what is on disk (``stage_inputs``): pack always, and
        the edit stage too when its frames may be others (``edit``). The sheet stays what it
        is until it is packed again."""
        inputs = stage_inputs(
            self.folder, self.output_root, recursive=self.recursive, sort=self.sort
        )
        if edit:
            self.edit = EditStage(
                inputs.edit,
                output=self.output_root / "cutouts" / self.folder.resolve().name,
                recursive=self.recursive,
                sort=self.sort,
                force=self.force,
            )
        # How the cutouts stand to the frames edit reads; pack reads them only when current.
        self.cutouts: Cutouts = inputs.cutouts
        self.pack = PackStage(
            inputs.pack,
            recursive=self.recursive,
            sort=self.sort,
            force=self.force,
            pictures=self._pictures(inputs.pack),
        )

    def _pictures(self, folder: Path) -> Path:
        """Where the single pictures put on ``folder``'s sheet are kept (beside compose's)."""
        return self.output_root / "pack" / f"{Path(folder).name}-pictures"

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
            raise NoSheet(f"{self.folder.name} has no saved sheet yet; pack it first")
        return self.animate

    def note_saved_picks(self) -> None:
        """Re-aim the edit, pack and animate stages at the new picks (``animate`` follows the
        sheet the re-aimed pack stage names). Cutouts of the picks before are behind now: pack
        reads the picks until they are cut out again, and the hand work stays where it is."""
        self._aim(edit=True)

    def note_saved_edit(self) -> None:
        """Re-aim the pack and animate stages at the new cutouts (``animate`` follows the sheet
        the re-aimed pack stage names)."""
        self._aim(edit=False)

    def sheet_output(self) -> Path:
        return self.output_root / "sheets" / f"{self.pack.folder.name}.png"

    def anim_output(self, fmt: str, name: str) -> Path:
        """Where a preview file of the sheet's animation ``name`` goes."""
        return self.output_root / "anims" / f"{self.sheet_output().stem}.{name}{SUFFIX[fmt]}"

    def stage_revision(self, stage: str) -> str:
        """The stamp of the frames ``stage`` reads now (see ``_revision``)."""
        if stage == "pick":
            return _revision(
                self.pick.folder,
                find_images(self.pick.folder, recursive=self.recursive, sort=self.sort),
            )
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
        """Whether the frames pack reads were written after the saved sheet: the animations play
        the sheet as saved, and the sheet step's preview already shows the new frames."""
        try:
            saved = self.sheet_output().stat().st_mtime_ns
        except OSError:
            return False
        for path in [*self.pack.paths, self.pack.folder / "manifest.json"]:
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
                "(another tab, or picks saved again); reload the page"
            )

    def state(self) -> dict:
        """The whole workbench as the page sees it."""
        return {
            "input": str(self.folder),
            "output_root": str(self.output_root),
            "stages": {
                "pick": {
                    "input": str(self.pick.folder),
                    "output": str(self.pick.output),
                    "count": self.pick.count,
                    "revision": self.stage_revision("pick"),
                },
                "edit": {
                    "input": str(self.edit.folder),
                    "output": str(self.edit.output),
                    "count": self.edit.count,
                    "revision": self.stage_revision("edit"),
                    "cutouts": self.cutouts,
                },
                "pack": {
                    "input": str(self.pack.folder),
                    "output": str(self.sheet_output()),
                    "count": self.pack.count,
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
