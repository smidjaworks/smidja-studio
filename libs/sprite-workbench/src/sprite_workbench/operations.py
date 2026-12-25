"""What can be done to a set as a whole, one record per operation.

An operation takes the edit stage's frames with the page's hand work and gives back new
frames (and what it did), writing nothing; a host makes a new set of them. Each one says
how it is asked for (the knobs it takes), how a set made by it is named and described, and
how the set it was made from is named in the lineage. ``EditStage.composed_set`` and the
host's derive find operations here instead of knowing them, so a new one is a function and
a ``register`` call.

    frame scope   the operation lands on frames one by one (``indices``, every one when None)
    set scope     the whole set at once (a resize, a normalise, a crop: which may name its frames)

An operation that moves the frames' pixels (a crop, a warp) answers the set's anchors moved with them
in its info's ``anchors`` (``anchors_of``), so the version made carries them. One that changes which frames
there are (a sequence) answers their names (``names_of``) and which frame each was (``order_of``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from PIL import Image

from . import colours, crop, place, redraw, sequence, strays, warp
from .refusals import Invalid

if TYPE_CHECKING:  # the stage imports this module
    from .edit import EditStage

Run = Callable[
    ["EditStage", dict | None, dict, list[int] | None], tuple[list[Image.Image], dict | None]
]


@dataclass(frozen=True)
class Operation:
    """One operation: ``run(stage, frames, knobs, indices)`` gives the frames and the info."""

    name: str
    scope: str  # "frame" or "set"
    run: Run
    # How the set a host makes is named after its source (``<source>-<suffix>``) and described.
    suffix: Callable[[dict, dict | None], str]
    detail: Callable[[dict, dict | None], dict]
    # The source as the new set's lineage names it: "<role> <source>".
    role: str
    # What it says when asked without knobs.
    needs: str
    # The field of the host's derive body its knobs arrive in.
    field: str
    # Whether the host's answer carries the info under the operation's own name.
    answers_info: bool = False
    # What a version made by it says it was made by, before its detail ("background removed").
    done: str = ""


REGISTRY: dict[str, Operation] = {}


def register(operation: Operation) -> Operation:
    if operation.scope not in ("frame", "set"):
        raise ValueError(f"{operation.name}: scope must be frame or set")
    REGISTRY[operation.name] = operation
    return operation


def get(name: str) -> Operation:
    """The operation called ``name``, or a ValueError naming every one there is."""
    try:
        return REGISTRY[name]
    except KeyError:
        raise Invalid(
            "edit.op_unknown", "op must be one of {allowed}", allowed=", ".join(REGISTRY)
        ) from None


def run(
    stage: EditStage,
    name: str,
    frames: dict | None,
    knobs: dict | None,
    indices: list[int] | None = None,
) -> tuple[list[Image.Image], dict | None]:
    """Operation ``name`` on the stage's frames with the hand work; writes nothing."""
    operation = get(name)
    if knobs is None:
        raise Invalid("edit.op_needs", operation.needs)
    return operation.run(stage, frames, knobs, indices)


def anchors_of(info: Mapping[str, object] | None) -> dict[str, object] | None:
    """The set's anchors as an operation that moved the frames' pixels answered them (a crop's
    info), for the version made of those frames; None when it says none."""
    anchors = (info or {}).get("anchors")
    return cast("dict[str, object]", anchors) if isinstance(anchors, dict) else None


def names_of(info: Mapping[str, object] | None) -> list[str] | None:
    """What the frames are called in the version made, from an operation that changes which there
    are (a sequence); None when they keep the names they had."""
    names = (info or {}).get("names")
    return cast("list[str]", names) if isinstance(names, list) else None


def order_of(info: Mapping[str, object] | None, count: int) -> list[int]:
    """Which of edit's ``count`` frames each frame made was, from 0: every one in turn, but for
    an operation that says another ``order`` (a sequence)."""
    order = (info or {}).get("order")
    return cast("list[int]", order) if isinstance(order, list) else list(range(count))


def made_line(made: Mapping[str, object]) -> str:
    """What an edit save that laid operation ``made["op"]`` (with ``made["knobs"]``) on its frames
    says as the version's line: "background removed · smooth". Only a frame operation names its
    detail, which a set operation works out from what it did. ``edit.op_unknown`` for another op."""
    operation = get(str(made.get("op") or ""))
    knobs = made.get("knobs")
    if operation.scope != "frame" or not isinstance(knobs, dict):
        return operation.done
    return " · ".join(
        [operation.done, *(str(value) for value in operation.detail(knobs, None).values())]
    )


def made_mark(made: Mapping[str, object]) -> str | None:
    """The mark a version made by an edit save that laid operation ``made["op"]`` shows: a frame
    operation's suffix (``nobg``); None for a set operation, which says it from what it did."""
    operation = get(str(made.get("op") or ""))
    knobs = made.get("knobs")
    if operation.scope != "frame" or not isinstance(knobs, dict):
        return None
    return operation.suffix(knobs, None)


def version_words(
    name: str, knobs: dict[str, object], info: dict[str, object] | None
) -> tuple[str, str]:
    """What a version operation ``name`` made with ``knobs`` (``info``: what it did) says as its
    line and its mark: ``("resized · 64x48", "64x48")``, ``("background removed · pixel",
    "nobg")``, ``("normalised · 64 px", "h64")``."""
    operation = get(name)
    details = (str(value) for value in operation.detail(knobs, info).values())
    return " · ".join([operation.done, *details]), operation.suffix(knobs, info)


def _resize_suffix(knobs: dict, info: dict | None) -> str:
    width, height = info["to"]
    if info["size"] == "art":
        return "art"
    return str(width) if width == height else f"{width}x{height}"


def _normalised_height(knobs: dict, info: dict | None):
    return info["median"] if knobs.get("target") in (None, "", "median") else knobs["target"]


register(
    Operation(
        name="edit",
        scope="set",
        run=lambda stage, frames, knobs, indices: stage.composed_set(frames),
        suffix=lambda knobs, info: "edit",
        detail=lambda knobs, info: {"what": "by hand"},
        role="edited from",
        needs="an edit needs the frames' hand work",
        field="frames",
        done="edited",
    )
)

register(
    Operation(
        name="remove-background",
        scope="frame",
        run=lambda stage, frames, knobs, indices: stage.composed_set(
            frames, key=knobs, indices=indices
        ),
        suffix=lambda knobs, info: "nobg",
        detail=lambda knobs, info: {"method": knobs.get("method") or "smooth"},
        role="background removed from",
        needs="removing the background needs the key's knobs",
        field="key",
        done="background removed",
    )
)

register(
    Operation(
        name="resize",
        scope="set",
        run=lambda stage, frames, knobs, indices: stage.composed_set(frames, size=knobs),
        suffix=_resize_suffix,
        detail=lambda knobs, info: {"size": "{}x{}".format(*info["to"])},
        role="resized from",
        needs="a resize needs a size",
        field="size",
        answers_info=True,
        done="resized",
    )
)

register(
    Operation(
        name="normalise",
        scope="set",
        run=lambda stage, frames, knobs, indices: stage.composed_set(frames, normalise=knobs),
        suffix=lambda knobs, info: f"h{_normalised_height(knobs, info)}",
        detail=lambda knobs, info: {"height": f"{_normalised_height(knobs, info)} px"},
        role="normalised from",
        needs="normalising needs the character height to bring frames to",
        field="normalise",
        answers_info=True,
        done="normalised",
    )
)

register(
    Operation(
        name="recolour",
        scope="set",
        run=colours.run,
        suffix=colours.suffix,
        detail=colours.detail,
        role="recoloured from",
        needs="a recolour needs a look: its name and what happens to which colour group",
        field="recolour",
        done="recoloured",
    )
)

register(
    Operation(
        name="crop",
        scope="set",
        run=crop.run,
        suffix=crop.suffix,
        detail=crop.detail,
        role="cropped from",
        needs="a crop needs a box",
        field="crop",
        done="cropped",
    )
)

register(
    Operation(
        name="redraw",
        scope="set",
        run=redraw.run,
        suffix=redraw.suffix,
        detail=redraw.detail,
        role="redrawn from",
        needs="a redraw needs the redrawn frames",
        field="redraw",
        done="redrawn",
    )
)

register(
    Operation(
        name="clean",
        scope="set",
        run=strays.run,
        suffix=strays.suffix,
        detail=strays.detail,
        role="cleaned from",
        needs="a clean needs what to look for",
        field="clean",
        done="strays taken out",
    )
)

register(
    Operation(
        name="place",
        scope="set",
        run=place.run,
        suffix=place.suffix,
        detail=place.detail,
        role="placed from",
        needs="placing the frames needs the box's size and where it is in each frame",
        field="place",
        done="placed",
    )
)

register(
    Operation(
        name="warp",
        scope="set",
        run=warp.run,
        suffix=warp.suffix,
        detail=warp.detail,
        role="warped from",
        needs="warping the frames needs where they go: a floor, a wall or four corners",
        field="warp",
        done="warped",
    )
)

register(
    Operation(
        name="sequence",
        scope="set",
        run=sequence.run,
        suffix=sequence.suffix,
        detail=sequence.detail,
        role="sequenced from",
        needs="a sequence needs the frames in the order they play",
        field="sequence",
        done="sequenced",
    )
)
