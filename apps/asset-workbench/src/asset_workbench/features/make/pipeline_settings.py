"""A pipeline's settings by one name each, for whoever has no form to fill in: an agent.

A setting is one value of the workflow's graph (comfy-batch's ``param_fields`` and
``other_params``), named ``<node>.<input>``. :func:`listed` says them all, and :func:`overrides`
turns values asked by those names into a render's overrides, refusing a name that is not there and
a value it does not take, before a job is in line rather than when ComfyUI refuses it.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import NotRequired, TypedDict

from comfy_batch import other_params, param_fields
from comfy_batch.params import Field, Param
from sprite_workbench.web.errors import Invalid

from ...services.pipeline_takes import mapped

# A saved text longer than this is cut in the listing, which says so with its ``length``: it is
# there to be recognised.
_SAID = 200


class Setting(TypedDict):
    """One setting as list_pipelines says it; what is not known is left out."""

    setting: str
    label: str
    kind: str
    value: object
    length: NotRequired[int]
    node: NotRequired[str]
    options: NotRequired[list[str | int | float | bool]]
    min: NotRequired[float]
    max: NotRequired[float]
    hint: NotRequired[str]


Graph = dict[str, dict[str, object]]


def _fields(
    graph: Graph, object_info: dict[str, object] | None, pipeline: str
) -> list[Field | Param]:
    node_map = mapped(graph, pipeline)
    return [
        *param_fields(graph, node_map, object_info),
        *other_params(graph, node_map, object_info),
    ]


def _name(field: Field | Param) -> str:
    return f"{field['node']}.{field['widget']}"


def listed(graph: Graph, object_info: dict[str, object] | None, pipeline: str) -> list[Setting]:
    """Every setting, the sampler's first, then what the workflow's author put forward."""
    return [_setting(field) for field in _fields(graph, object_info, pipeline)]


def _setting(field: Field | Param) -> Setting:
    value = field["value"]
    said: Setting = {
        "setting": _name(field),
        "label": field["label"],
        "kind": field["kind"],
        "value": value[:_SAID] if isinstance(value, str) else value,
    }
    if isinstance(value, str) and len(value) > _SAID:
        said["length"] = len(value)
    if field["options"] is not None:
        said["options"] = field["options"]
    if (title := field.get("title")) is not None:
        said["node"] = str(title)
    if (least := _bound(field, "min")) is not None:
        said["min"] = least
    if (most := _bound(field, "max")) is not None:
        said["max"] = most
    if hint := field.get("hint"):
        said["hint"] = str(hint)
    return said


def _bound(field: Field | Param, end: str) -> float | None:
    value = field.get(end)
    return value if isinstance(value, (int, float)) else None


def overrides(
    graph: Graph,
    object_info: dict[str, object] | None,
    asked: Mapping[str, object],
    pipeline: str,
) -> dict[str, dict[str, object]]:
    """``asked`` as a render's overrides, ``{node: {input: value}}``."""
    fields = {_name(field): field for field in _fields(graph, object_info, pipeline)}
    patch: dict[str, dict[str, object]] = {}
    for name, value in asked.items():
        field = fields.get(name)
        if field is None:
            raise Invalid(
                "render.setting_unknown",
                "{pipeline} has no setting {setting}; list_pipelines lists a pipeline's settings",
                pipeline=pipeline,
                setting=name,
            )
        wants = _unfit(field, value)
        if wants is not None:
            raise Invalid(
                "render.setting_unfit",
                "the setting {setting} wants {wants}",
                setting=name,
                wants=wants,
            )
        patch.setdefault(field["node"], {})[field["widget"]] = value
    return patch


def _unfit(field: Field | Param, value: object) -> str | None:
    """What the setting takes, when ``value`` is not it; None when it fits."""
    kind, options = field["kind"], field["options"]
    if options is not None:
        fits = any(value == option and type(value) is type(option) for option in options)
        return None if fits else "one of " + ", ".join(map(str, options[:40]))
    if kind == "bool":
        return None if isinstance(value, bool) else "true or false"
    if kind in ("int", "float"):
        return _unfit_number(field, value)
    return None if isinstance(value, str) else "words"


def _unfit_number(field: Field | Param, value: object) -> str | None:
    least, most = _bound(field, "min"), _bound(field, "max")
    # Only ComfyUI tells a whole number from a fraction saved as one ("cfg": 1).
    whole = field["kind"] == "int" and most is not None
    wants = "a whole number" if whole else "a number"
    if least is not None and most is not None:
        wants += f" from {least:g} to {most:g}"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return wants
    if whole and not isinstance(value, int):
        return wants
    if (least is not None and value < least) or (most is not None and value > most):
        return wants
    return None
