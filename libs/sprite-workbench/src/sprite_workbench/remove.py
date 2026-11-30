"""Frames taken out of a set: its next version without them (``remove_frames``).

Edit's frames are what the set is in the editor, so a frame is taken out of those: the frames
kept are copied as they are into the next version (``Versions.removed``, ``by`` ``remove``), and
edit then works on it. What is kept per frame is kept by the frame's name, never its position,
so it carries over as it is and the frames after a removed one simply move up: the hand work
(``.edit/<stem>.json``) and the anchors (``anchors.json``, by stem). The removed frames' work and
anchors go with them. The page holds its own state by position (the checked frames, the one on
show), and is made again on the new version, reading these back by name.

When the current version is an edit save laid on edit's frames (the hand work baked in, what
pack reads), the frames without the removed ones are cut out again at once, so pack still reads
them with the hand work: that is a second version, an edit save on the first, and the current.
A ``replace`` forgets the version current before, unless something keeps it, as edit's saves do.

What counts the set's frames by position follows them, so nothing after a removed frame shifts
by one. Compose's layers made of the set's frames, in every compose document under the output
root, are written again here (``compose.frames_removed``): their window, ``start`` and ``pin``
follow the frames kept, a pin on a frame gone hides the layer there, and a window with no frame
left hides the layer; the set's own document loses the keys of the frames gone. The set's saved
sheet is not touched: it still holds the frames as packed, and its animations play them. Packed
again, the sheet carries each animation's frames by file name (``pack.carried_animations``): the
removed frames drop out of its frames, parts and flips, the knobs' runs, holds and repeats follow,
and an animation left with no frame goes, named in the save's ``animations_changed``.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import TYPE_CHECKING, TypedDict, cast

from . import anchors as anchor_marks
from . import compose as composing
from . import work as kept_work
from .outputs import images_in
from .refusals import Invalid
from .versions import Replaced, VersionRow

if TYPE_CHECKING:
    from .chain import Workbench

# An anchors document as ``anchors.json`` keeps it (sprite-packer's): ``points`` and ``frames`` by stem.
Marks = dict[str, object]


class FramesRemoved(TypedDict):
    """What a removal made: the version the set is on now, every version made for it (one, or
    the frames and their cutouts), how many frames went and how many are left, and what the
    ``replace`` came to (null when not asked)."""

    version: VersionRow
    made: list[VersionRow]
    removed: int
    count: int
    replaced: Replaced | None
    # The compose documents (by their base set) whose layers followed the frames.
    compose: list[str]


def chosen(indices: Collection[int], count: int) -> list[int]:
    """The frames to take out of ``count``, each once, in order. Refused for none, for a frame
    the set has not (``frameset.no_such_frame``, counted from 1 as the page shows it) and for
    every frame: a set keeps at least one (``frameset.last_frame``)."""
    wanted = sorted(set(indices))
    if not wanted:
        raise Invalid("frameset.nothing_to_remove", "name the frames to remove")
    for index in wanted:
        if not 0 <= index < count:
            raise Invalid("frameset.no_such_frame", "the set has no frame {frame}", frame=index + 1)
    if len(wanted) >= count:
        raise Invalid(
            "frameset.last_frame",
            "a set keeps at least one frame; this would remove all {count}",
            count=count,
        )
    return wanted


def what_of(wanted: list[int]) -> tuple[str, str | None]:
    """A removal in words, as its version says it: what, and which frames when more than one."""
    if len(wanted) == 1:
        return f"removed frame {wanted[0] + 1}", None
    return f"removed {len(wanted)} frames", "frames " + ", ".join(str(i + 1) for i in wanted)


def _without(document: Marks, stems: set[str]) -> Marks:
    """The anchors document without the marks of the frames ``stems``."""
    frames = cast("dict[str, object]", document.get("frames") or {})
    return {**document, "frames": {k: v for k, v in frames.items() if k not in stems}}


def _drop_kept(workbench: Workbench, stems: set[str], anchors: Marks, *, composed: bool) -> None:
    """The removed frames' hand work and cutouts gone from edit's output; the rest stays as it
    is, by name. Its anchors are written without theirs when it has some, or when it is cut out
    again at once (``composed``): else the new version's own say them."""
    output = workbench.edit.output
    work = kept_work.folder(output)
    for stem in stems:
        (work / f"{stem}.json").unlink(missing_ok=True)
    for cutout in images_in(output):
        if cutout.stem in stems:
            cutout.unlink()
    if composed or (output / anchor_marks.FILE).is_file():
        output.mkdir(parents=True, exist_ok=True)
        anchor_marks.write(output, anchors)


def _compose_followed(
    workbench: Workbench, wanted: list[int], count: int, gone: set[str]
) -> list[str]:
    """Every compose document's layers made of this set's frames moved with the frames kept
    (``compose.frames_removed``); the names of the documents written again."""
    left = [index for index in range(count) if index not in set(wanted)]
    place = {old: new for new, old in enumerate(left)}
    changed = []
    for path in composing.documents(workbench.output_root):
        document = composing.read(path)
        moved = composing.frames_removed(
            document, workbench.name, place, count, gone, own=path.stem == workbench.name
        )
        if moved is not None:
            composing.write(path, moved)
            changed.append(path.stem)
    return changed


def remove_frames(
    workbench: Workbench,
    indices: Collection[int],
    *,
    anchors: Mapping[str, object] | None = None,
    replace: bool = False,
) -> FramesRemoved:
    """Take the frames at ``indices`` (edit's, from 0) out of the set, as its next version.

    ``anchors`` are the page's (``frames`` by index, as edit's save takes them), none for what an
    earlier save left; checked before anything is written. With ``replace`` the version current
    before is forgotten after, unless something keeps it."""
    edit = workbench.edit
    wanted = chosen(indices, edit.count)
    marks = edit.marks_for(anchors)
    gone = {edit.paths[index].stem for index in wanted}
    kept = [path for index, path in enumerate(edit.paths) if index not in set(wanted)]
    previous = workbench.versions.current
    composed = previous != workbench.versions.edit_base
    marks = _without(marks, gone)
    _drop_kept(workbench, gone, marks, composed=composed)

    what, detail = what_of(wanted)
    made = [workbench.note_removed(kept, marks, what=what, detail=detail)]
    if composed:
        # Cut out again on the frames kept: the hand work laid on, as the current was.
        summary = workbench.edit.save(None, force=True)
        made.append(workbench.note_saved_edit(summary, what=what))
    followed = _compose_followed(workbench, wanted, edit.count, gone)
    replaced = workbench.replace_version(previous, made[-1]) if replace else None
    return {
        "version": workbench.versions.get(made[-1].n).as_dict(),
        "made": [workbench.versions.get(v.n).as_dict() for v in made],
        "removed": len(wanted),
        "count": len(kept),
        "replaced": replaced,
        "compose": followed,
    }
