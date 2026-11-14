"""What can be done to a set as a whole, one record per operation.

An operation takes the edit stage's frames with the page's hand work and gives back new
frames (and what it did), writing nothing; a host makes a new set of them. Each one says
how it is asked for (the knobs it takes), how a set made by it is named and described, and
how the set it was made from is named in the lineage. ``EditStage.composed_set`` and the
host's derive find operations here instead of knowing them, so a new one is a function and
a ``register`` call.

    frame scope   the operation lands on frames one by one (``indices``, every one when None)
    set scope     the whole set at once (a resize, a normalise)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PIL import Image

from . import colours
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


def _resize_suffix(knobs: dict, info: dict | None) -> str:
    width, height = info["to"]
    if info["size"] == "art":
        return "art"
    return str(width) if width == height else f"{width}x{height}"


def _normalised_height(knobs: dict, info: dict | None):
    return info["median"] if knobs.get("target") in (None, "", "median") else knobs["target"]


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
    )
)
