"""A sweep: one render run again for every combination of a few values, so the results can be laid
side by side. Each combination is an ordinary queue render (its own entry in the project's line, so
stop, pause, retry and resume work as they always do) whose overrides carry that combination's
values and whose images are tagged with the cell they belong to.

The seed is not an axis: every combination uses the same seeds (the batch's base seed, so one image
per prompt is the same picture drawn with different settings), and *images per prompt* gives the
other seeds. A random seed strategy is turned into ``increment`` so the cells stay comparable.
"""

from __future__ import annotations

import copy
import itertools
import uuid
from typing import TypedDict

from pydantic import BaseModel, Field

from sprite_workbench.web.errors import Invalid

MAX_CELLS = 48
MAX_AXES = 2


class SweepAxis(BaseModel):
    node: str
    widget: str
    label: str = Field("", max_length=40)
    values: list[float | int] = Field(min_length=2, max_length=8)


class SweptField(TypedDict):
    node: str
    widget: str
    label: str


class SweepCell(TypedDict):
    """Which combination of a sweep a render is: ``values`` are its axes', in their order."""

    id: str
    axes: list[SweptField]
    values: list[float | int]
    index: int
    of: int


def _show(value: float | int) -> str:
    return f"{value:g}"


def cells(body: dict, axes: list[SweepAxis]) -> list[tuple[dict, str]]:
    """The queue bodies of a sweep, each with its label: one per combination of the axes' values,
    the first axis varying slowest. ``body`` is a queue body (workflow, size, overrides, ...)."""
    if not 1 <= len(axes) <= MAX_AXES:
        raise Invalid("sweep.axes", "a sweep has one or two axes, not {count}", count=len(axes))
    if len({(a.node, a.widget) for a in axes}) != len(axes):
        raise Invalid("sweep.same_field", "a sweep cannot vary the same field twice")
    total = 1
    for axis in axes:
        total *= len(set(axis.values))
    if total > MAX_CELLS:
        raise Invalid(
            "sweep.too_big",
            "a sweep makes at most {max} renders, this one would make {count}",
            max=MAX_CELLS,
            count=total,
        )
    sweep_id = uuid.uuid4().hex[:8]
    meta = [{"node": a.node, "widget": a.widget, "label": a.label or a.widget} for a in axes]
    combos = list(itertools.product(*[list(dict.fromkeys(a.values)) for a in axes]))
    made = []
    for at, combo in enumerate(combos):
        one = copy.deepcopy(body)
        if one.get("seed_strategy") == "random":
            one["seed_strategy"] = "increment"
        overrides = one.get("overrides") or {}
        for axis, value in zip(axes, combo):
            overrides.setdefault(axis.node, {})[axis.widget] = value
        one["overrides"] = overrides
        one["sweep"] = {
            "id": sweep_id,
            "axes": meta,
            "values": list(combo),
            "index": at,
            "of": len(combos),
        }
        label = f"sweep {at + 1}/{len(combos)} · " + " · ".join(
            f"{m['label']} {_show(v)}" for m, v in zip(meta, combo)
        )
        made.append((one, label[:80]))
    return made
