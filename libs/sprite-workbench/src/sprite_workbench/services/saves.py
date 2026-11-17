"""What every save does once its stage has written: re-aim, copy, record, report.

The stage's own `save` does the writing; this is everything after it, so a
save behaves the same however it is reached. For a sheet and an animation's
preview file that includes the library: when the host names a library folder,
the finished file and its manifest are copied into it, and `_record` is
handed the result for the host to keep however it keeps its library.

A composed animation goes the same way: its file, its manifest and its layers
file are copied into the library and recorded, so a scene can point at it.

An animation itself is not a file: it is stored in its sheet's atlas, so a
save rewrites the atlas (and copies the sheet over its library copy, when that
copy is this workbench's own), and `_record_animation` tells the host which
sheet and name.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import uuid
from collections.abc import Callable
from pathlib import Path

from sprite_packer import export_path, write_exports
from workbench_events import Animated, BuildEvent, Composed, Cutout, EventSink, Packed, Picked

from .. import atomic
from ..animate import SUFFIX, animation_args
from ..chain import Workbench
from ..compose import ComposeStage

# Nothing a label can contain that a filename cannot, cross-platform.
_UNSAFE_IN_NAMES = re.compile(r'[<>:"/\\|?*]')


class SaveFlow:
    """The steps after a stage's `save`, one method per stage.

    Every method takes `overwrite`, off by default: a host that has decided a
    save may replace earlier output says so for that one call. The rest is
    the host's to say, each part optional: `library_root` where finished
    sheets and animations are copied (None for nowhere), `label` the name a
    copy is filed under (the frame folder's by default), and `events` the log
    a workbench's saves are recorded in.
    """

    def __init__(
        self,
        *,
        library_root: Callable[[], Path | None] | None = None,
        label: Callable[[Workbench], str] | None = None,
        events: Callable[[Workbench], EventSink] | None = None,
    ) -> None:
        self._library_root = library_root or (lambda: None)
        self._label = label or (lambda workbench: workbench.name)
        self._events = events

    def pick(self, workbench: Workbench, indices: list[int], *, overwrite: bool = False) -> dict:
        manifest = workbench.pick.save(indices, force=True)
        # The picks are the set's next version: everything downstream reads them.
        version = workbench.note_saved_picks(manifest["frames_picked"])
        self._log(workbench, Picked(count=manifest["frames_picked"]))
        return {
            "written": manifest["frames_picked"],
            "output": str(workbench.current_folder()),
            "version": version.as_dict(),
        }

    def edit(
        self,
        workbench: Workbench,
        frames: dict | None,
        size: dict | None = None,
        anchors: dict | None = None,
        *,
        overwrite: bool = False,
    ) -> dict:
        summary = workbench.edit.save(
            frames, force=True if overwrite else None, size=size, anchors=anchors
        )
        # The cutouts are the set's next version: pack, animate and compose read it.
        version = workbench.note_saved_edit(summary)
        self._log(workbench, Cutout(count=summary["images"]))
        return {
            "output": str(workbench.edit.output),
            "written": summary["images"],
            "keyed": summary["keyed"],
            "edited": summary["edited"],
            "cleared": summary["cleared"],
            "resize": summary["resize"],
            "anchors": summary["anchors"],
            "version": version.as_dict(),
        }

    def pack(
        self, workbench: Workbench, knobs: dict, *, overwrite: bool = False, layers=None
    ) -> dict:
        """Save the sheet; ``layers`` finds the other frame sets that join it (``sets``)."""
        output = workbench.sheet_output()
        manifest = workbench.pack.save(
            knobs, output, force=True if overwrite else None, layers=layers
        )
        # The sheet is new, so its animations play new frames.
        workbench.note_saved_sheet()
        extra = self._copy_to_library(workbench, "pack", output, manifest)
        added = self._record(workbench, "pack", manifest, output, extra)
        self._log(workbench, Packed(name=output.name))
        return {
            **(added or {}),
            "output": str(output),
            "atlas": str(output.with_suffix(".json")),
            "sheet": manifest["sheet"],
            "occupancy": manifest["occupancy"],
            "exports": [
                {"engine": e["engine"], "file": str(output.with_name(e["file"]))}
                for e in manifest.get("exports", [])
            ],
            "animations": [a["name"] for a in manifest.get("animations") or []],
            "changed": manifest.get("animations_changed", []),
            "sets": [
                {k: s[k] for k in ("set", "animation", "first", "count", "own")}
                for s in manifest.get("sets") or []
            ],
            "library_copy": extra["library_copy"],
            "note": extra["note"],
        }

    def animate(
        self,
        workbench: Workbench,
        name: str,
        knobs: dict,
        *,
        previous: str | None = None,
        flip_of: str | None = None,
        flip: str = "h",
    ) -> dict:
        """Store one of the sheet's animations in its atlas (renaming ``previous``), or a flip of
        another one (``flip_of``)."""
        stage = workbench.sheet_stage()
        if flip_of:
            animations = stage.store_flip(name, flip_of, flip, previous=previous)
        else:
            animations = stage.store(name, knobs, previous=previous)
        # One kept in parts (a run until the game says) is named by the animation they are of.
        stored = next(
            (a for a in animations if name.strip() in (a["name"], a.get("part_of"))), None
        )
        stored_name = (stored.get("part_of") or stored["name"]) if stored else name.strip()
        self._refresh_library_sheet(workbench)
        self._record_animation(workbench, stored_name, previous)
        self._log(workbench, Animated(name=f"{stage.sheet.stem} › {stored_name}"))
        return {"sheet": str(stage.sheet), "name": stored_name, "animations": animations}

    def remove_animation(self, workbench: Workbench, name: str) -> dict:
        stage = workbench.sheet_stage()
        animations = stage.remove(name)
        self._refresh_library_sheet(workbench)
        return {"sheet": str(stage.sheet), "animations": animations}

    def order_animations(self, workbench: Workbench, names: list[str]) -> dict:
        """Keep the sheet's animations in the order ``names`` gives; the engine files follow."""
        stage = workbench.sheet_stage()
        animations = stage.order(names)
        self._refresh_library_sheet(workbench)
        return {"sheet": str(stage.sheet), "animations": animations}

    def export_animation(
        self, workbench: Workbench, name: str, knobs: dict, *, overwrite: bool = False
    ) -> dict:
        """Encode a preview file of one of the sheet's animations, and keep it in the library."""
        stage = workbench.sheet_stage()
        output = workbench.anim_output(stage.format_of(knobs), name)
        manifest = stage.save({**knobs, "name": name}, output, force=True if overwrite else None)
        extra = self._copy_to_library(workbench, "animate", output)
        self._record(workbench, "animate", manifest, output, extra)
        return {
            "output": str(output),
            "animation": manifest["animation"],
            "library_copy": extra["library_copy"],
            "note": extra["note"],
        }

    def compose(
        self, workbench: Workbench, stage: ComposeStage, knobs: dict, *, overwrite: bool = False
    ) -> dict:
        """Save the composed animation and its layers file, next to the plain animation. It is
        named after the sheet animation it is made on: ``anims/<set>.<animation>-compose.gif``."""
        on = stage.base_name() if stage.sheet is not None else None
        stem = f"{stage.name}.{on}" if on else stage.name
        output = (
            workbench.output_root
            / "anims"
            / f"{stem}-compose{SUFFIX[animation_args(knobs)['fmt']]}"
        )
        manifest = stage.save(knobs, output, force=True if overwrite else None)
        layers = Path(manifest["layers_file"])
        extra = self._copy_to_library(
            workbench,
            "compose",
            output,
            again_if=(lambda copy: _composed_here(layers, copy)) if overwrite else None,
        )
        if extra["library_copy"]:
            # The sockets go along, for an engine reading the copy as it would the project's file.
            try:
                _copy_file(layers, _layers_beside(Path(extra["library_copy"])))
            except OSError as exc:
                extra["note"] = f"could not copy the layers file into the library: {exc}"
        self._record(workbench, "compose", manifest, output, extra)
        self._log(workbench, Composed(name=output.name))
        return {
            "output": str(output),
            "layers_file": manifest["layers_file"],
            "animation": manifest["animation"],
            "set": workbench.name,
            "library_copy": extra["library_copy"],
            "note": extra["note"],
        }

    def _library_sheet(self, workbench: Workbench) -> Path | None:
        """Where the sheet's library copy is, when there is one."""
        root = self._library_root()
        if root is None:
            return None
        output = workbench.sheet_output()
        return (
            root / "sheets" / f"{_UNSAFE_IN_NAMES.sub('_', self._label(workbench))}-{output.name}"
        )

    def _refresh_library_sheet(self, workbench: Workbench) -> None:
        """Copy the sheet into its library copy again, picture and atlas whole (a flip adds
        frames to both), and that copy's exports; only when the copy is this workbench's own."""
        destination = self._library_sheet(workbench)
        if destination is None or not destination.is_file():
            return
        if not packed_here(workbench, destination):
            return  # another project's sheet of the same name: never written over
        output = workbench.sheet_output()
        try:
            atlas = json.loads(output.with_suffix(".json").read_text(encoding="utf-8"))
            _copy_whole(output, destination)
            self._export_copy(atlas, destination, replace=True)
        except (OSError, ValueError):
            pass  # the project's sheet holds the animations either way

    def _copy_to_library(
        self,
        workbench: Workbench,
        stage: str,
        output: Path,
        manifest: dict | None = None,
        *,
        again_if: Callable[[Path], bool] | None = None,
    ) -> dict:
        """Copy the finished file and its manifest into the library, if any.

        Returns what the caller should say about it: `library_copy` where
        the copy landed, or a `note` when it did not happen -- no library
        named, a file of that name already there, or the disk refusing. A
        sheet packed again replaces its own earlier copy (one packed from this
        workbench's frames), and so does any file ``again_if(copy)`` says is
        this save's own (a composed animation saved again with overwrite on);
        any other file of that name is left alone. A
        collision skips rather than refuses: the project's own output is
        already written, and undoing it now would leave a half-told story.
        """
        extra = {"library_copy": None, "note": None}
        root = self._library_root()
        if root is None:
            return extra

        subfolder = "sheets" if stage == "pack" else "anims"
        name = f"{_UNSAFE_IN_NAMES.sub('_', self._label(workbench))}-{output.name}"
        destination = root / subfolder / name
        again = destination.is_file() and (
            (stage == "pack" and packed_here(workbench, destination))
            or (again_if is not None and again_if(destination))
        )
        if destination.exists() and not again:
            extra["note"] = (
                f"{subfolder}/{name} is already in the library, "
                "so this save stayed in the project folder"
            )
            return extra
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            _copy_whole(output, destination)
            self._export_copy(manifest, destination, replace=again)
        except OSError as exc:
            extra["note"] = f"could not copy into the library: {exc}"
            return extra
        extra["library_copy"] = str(destination)
        return extra

    @staticmethod
    def _export_copy(manifest: dict | None, destination: Path, *, replace: bool = False) -> None:
        """Write a sheet's engine exports again beside its library copy.

        Copied as they are, they would name the project's sheet; the copy is
        renamed `<project>-<sheet>`, so each is written again for that name.
        A file already there is left, unless the copy is this workbench's own
        (``replace``).
        """
        if not manifest or not manifest.get("exports"):
            return
        engines = [e["engine"] for e in manifest["exports"]]
        if not replace and any(export_path(destination, e).exists() for e in engines):
            return
        renamed = {**manifest, "sheet": {**manifest["sheet"], "file": destination.name}}
        write_exports(renamed, destination, engines)

    def _record(
        self,
        workbench: Workbench,
        stage: str,
        manifest: dict,
        output: Path,
        extra: dict,
    ) -> dict | None:
        """Keep a finished pack or animate save in the host's library.

        Nothing here: a host with a library overrides this. `extra` says
        where the library copy landed (`library_copy`), or why there is none.
        What it answers, if anything, a sheet's save adds to its own answer.
        """

    def _record_animation(self, workbench: Workbench, name: str, previous: str | None) -> None:
        """An animation called ``name`` (once ``previous``) was stored on the workbench's sheet.

        Nothing here: a host that points at animations by name overrides this.
        """

    def _log(self, workbench: Workbench, event: BuildEvent) -> None:
        """Note the save in the activity log, when the host keeps one."""
        if self._events is not None:
            self._events(workbench).record(event)


def _copy_whole(output: Path, destination: Path) -> None:
    """Copy a finished file and its manifest beside it, each under another name first, so a
    library never holds half a sheet. The manifest names its source folder from where it was
    written; the copy names it in full, since it no longer sits there."""
    _copy_file(output, destination)
    manifest = output.with_suffix(".json")
    if manifest.is_file():
        atomic.write_bytes(
            destination.with_suffix(".json"), _source_named_in_full(manifest).encode("utf-8")
        )


def _source_named_in_full(manifest: Path) -> str:
    """The manifest's text with its ``source.dir`` made absolute; as it is when it has none."""
    text = manifest.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
        data["source"]["dir"] = str((manifest.parent / data["source"]["dir"]).resolve())
    except (ValueError, KeyError, TypeError):
        return text
    return json.dumps(data, indent=2)


def _copy_file(source: Path, target: Path) -> None:
    """Copy one file under another name first, so the target is never half written; the
    temporary copy goes when the copy fails (as ``atomic.write_bytes``'s does)."""
    partial = target.with_name(f"{target.name}.{uuid.uuid4().hex[:8]}.part")
    try:
        shutil.copy2(source, partial)
        os.replace(partial, target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def _layers_beside(animation: Path) -> Path:
    """The layers file a composed animation keeps beside it: ``<stem>.layers.json``."""
    return animation.with_name(animation.stem + ".layers.json")


def _composed_here(layers: Path, copy: Path) -> bool:
    """Whether the library's composed animation ``copy`` is an earlier save of the one whose
    layers file is ``layers``: its own layers file names the same set, sheet and animation."""
    try:
        mine = json.loads(layers.read_text(encoding="utf-8"))
        theirs = json.loads(_layers_beside(copy).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(mine, dict) or not isinstance(theirs, dict):
        return False
    return all(mine.get(key) == theirs.get(key) for key in ("base", "sheet", "animation"))


def packed_here(workbench: Workbench, copy: Path) -> bool:
    """Whether the library's sheet ``copy`` is this workbench's own earlier copy: its atlas says
    it was packed from a folder of this workbench's set (its frames, a version, its cutouts, or
    its picks from before versions, ``picked/<name>``). Another project's sheet of the same name
    was packed from that project's frames."""
    try:
        atlas = json.loads(copy.with_suffix(".json").read_text(encoding="utf-8"))
        packed_from = atlas["source"]["dir"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    if not isinstance(packed_from, str) or not packed_from:
        return False
    mine = (
        workbench.folder,
        workbench.cutouts_folder(),
        workbench.output_root / "picked" / workbench.name,
    )
    try:
        source = (copy.parent / packed_from).resolve()
        if source in {folder.resolve() for folder in mine}:
            return True
        return source.parent == workbench.versions.root.resolve()
    except OSError:
        return False
