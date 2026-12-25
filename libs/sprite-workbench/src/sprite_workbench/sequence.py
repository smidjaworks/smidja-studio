"""Frames of the set by number, in the order they play: frame-sequencer's work
(``frame_sequencer``, ``sequence-frames``), a refused order an ``Invalid``.

Pick (``pick.py``) finds the frames worth keeping and holds them in the clip's order, each once.
Here the person knows them: exactly those, in the order written, a frame as often as it is named.
``run`` is the operation (``operations.py``). It is the one that changes how many frames there are:
its info's ``names`` are theirs in the version made (the place, then the frame's own name) and its
``order`` the frames they were (``operations.names_of``, ``order_of``). A frame's anchors come along
under each of its new names.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, cast

from PIL import Image

from frame_sequencer import SequenceError, check_sequence, names_of, parse_sequence

from .refusals import invalid_on

if TYPE_CHECKING:  # the stage imports the operations, which import this module
    from .edit import EditStage

# The longest order a version's line says whole.
SAID = 48


@invalid_on(SequenceError)
def order_asked(knobs: Mapping[str, object], count: int) -> list[int]:
    """``{"frames": "8,10,13,10"}`` as frames of a set of ``count``, from 0."""
    return check_sequence(parse_sequence(str(knobs.get("frames") or "")), count)


def _anchors(
    document: Mapping[str, object], paths: Sequence[Path], order: Sequence[int], names: list[str]
) -> dict[str, object]:
    """The set's anchors (keyed by stem) under the names its frames have now."""
    held = cast("Mapping[str, object]", document.get("frames") or {})
    frames = {
        Path(name).stem: held[paths[index].stem]
        for name, index in zip(names, order)
        if paths[index].stem in held
    }
    return {**document, "frames": frames}


def run(
    stage: EditStage,
    frames: dict[int | str, object] | None,
    knobs: dict[str, object],
    indices: list[int] | None,
) -> tuple[list[Image.Image], dict[str, object] | None]:
    """The sequence operation: the frames named, with their hand work, in the order named."""
    order = order_asked(knobs, len(stage.paths))
    shown = dict(stage.composed_some(frames, sorted(set(order))))
    names = names_of(stage.paths, order)
    info: dict[str, object] = {
        "order": order,
        "names": names,
        "anchors": _anchors(stage.anchors(), stage.paths, order, names),
    }
    return [shown[index] for index in order], info


def suffix(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> str:
    """How a sequenced set is named after its source, and the mark its version shows."""
    return "sequence"


def detail(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> dict[str, object]:
    """What the version's line says: how many frames, and the order as it was asked."""
    order = cast("Mapping[str, list[int]]", info)["order"]
    asked = str(knobs.get("frames") or "").strip()
    asked = asked if len(asked) <= SAID else asked[: SAID - 1].rstrip(" ,") + "…"
    count = f"{len(order)} frame{'' if len(order) == 1 else 's'}"
    return {"frames": count, "order": asked}
