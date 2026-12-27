"""What of a workflow can be set, as fields a form can draw.

:func:`param_fields` is the short list everybody wants: the sampler's knobs and the negative
prompt. :func:`other_params` is everything else that holds a value, whatever the node: first
what the workflow's author put forward (a subgraph's inputs, a titled primitive), under the name
they gave it, then the rest node by node. What a render sets itself (the prompt, the lyrics, the
seed, the size, the pictures) is in neither.

Nothing here knows a model. What a field may be set to is read from ComfyUI's node info
(``object_info``) when it is handed in; without it a field's kind is told by its saved value.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Literal, TypedDict

from .graph import is_link
from .shared import SEED_WIDGETS, At, Groups, shared_inputs, shared_label
from .workflow import NodeMap, find_source_images, knob_nodes

Kind = Literal["int", "float", "bool", "string", "enum", "text"]
Choice = str | int | float | bool

# How ComfyUI's object_info spells an input's type, mapped to a field kind.
_KIND_BY_TYPE: dict[object, Kind] = {
    "INT": "int",
    "FLOAT": "float",
    "BOOLEAN": "bool",
    "STRING": "string",
}


class Field(TypedDict):
    """One value to set: its node and input, how it is drawn, and what the workflow saved."""

    node: str
    widget: str
    label: str
    kind: Kind
    options: list[Choice] | None
    value: object


class Target(TypedDict):
    node: str
    widget: str


class Param(Field):
    """A :class:`Field` of the long list.

    ``group`` is ``author`` for one the workflow's author put forward, else ``node``; ``title``
    names its node. ``also`` are the other inputs it is written into when it is set.
    """

    group: Literal["author", "node"]
    title: str
    min: float | None
    max: float | None
    step: float | None
    advanced: bool
    hint: str | None
    also: list[Target]


def param_fields(graph: dict, node_map: NodeMap, object_info: dict | None = None) -> list[Field]:
    """The overridable fields of a workflow: the sampler's knobs and the negative.

    Each field is ``{node, widget, label, kind, options, value}``, where ``kind``
    is one of int/float/bool/string/enum/text and ``options`` lists an enum's
    choices (from ComfyUI's ``object_info`` when it was passed, else ``None`` and
    the field is free text). Only literal inputs are offered -- a wired input has
    no value to set -- and the seed widget is left out, since the batch's seed
    strategy already drives it. The negative prompt comes last, as free text.
    """
    fields: list[Field] = []
    for node_id in knob_nodes(graph, node_map):
        node = graph.get(node_id, {})
        inputs = node.get("inputs", {})
        spec = _input_spec(object_info, node.get("class_type"))
        # object_info's order reads best (steps, cfg, sampler_name, ...); fall back to
        # the graph's own order when there is no spec.
        for name in list(spec) or list(inputs):
            if name not in inputs or name in SEED_WIDGETS or is_link(inputs[name]):
                continue
            fields.append(_field(node_id, name, inputs[name], spec.get(name)))

    if node_map.negative is not None:
        inputs = graph.get(node_map.negative, {}).get("inputs", {})
        text = inputs.get(node_map.negative_widget)
        if isinstance(text, str):
            fields.append(
                {
                    "node": node_map.negative,
                    "widget": node_map.negative_widget,
                    "label": "negative",
                    "kind": "text",
                    "options": None,
                    "value": text,
                }
            )
    return fields


def other_params(graph: dict, node_map: NodeMap, object_info: dict | None = None) -> list[Param]:
    """Every other value the graph holds, what its author put forward first.

    A value that stands in several inputs is one entry, the others under ``also``: setting it
    through ``overrides`` sets them all.
    """
    groups = shared_inputs(graph, node_map)
    taken = _set_elsewhere(graph, node_map, groups)
    author: list[tuple[int, Param]] = []
    rest: list[Param] = []
    for at in _literals(graph):
        if at in taken or _brings_inputs(graph, at, object_info):
            continue
        places = groups.get(at, (at,))
        taken.update(places)
        said = shared_label(graph, *at)
        param = _param(graph, at, places, object_info, said)
        if said is not None:
            author.append((int(said.get("order", 0)), param))
        else:
            rest.append(param)
    return [param for _, param in sorted(author, key=lambda one: one[0])] + rest


def text_inputs(graph: dict, object_info: dict | None = None) -> list[Param]:
    """Every input of the graph that holds words, for choosing where a prompt or lyrics go.

    One whose choices ComfyUI lists is not words. Without ``object_info`` the names of models and
    files are told by their looks, so a choice may slip through.
    """
    found = []
    for at in _literals(graph):
        if _brings_inputs(graph, at, object_info):
            continue
        param = _param(graph, at, (at,), object_info, shared_label(graph, *at))
        if param["kind"] not in ("string", "text") or param["widget"] in _CHOICE_WIDGETS:
            continue
        if not _FILE_NAME.search(str(param["value"])):
            found.append(param)
    return found


# Choices every sampler has, and what a file is called: neither is words to a model.
_CHOICE_WIDGETS = frozenset({"sampler_name", "scheduler", "filename_prefix", "format", "device"})
_FILE_NAME = re.compile(
    r"^\S+\.(safetensors|gguf|sft|pt|pth|ckpt|bin|png|jpe?g|webp|wav|mp3|flac|mp4)$"
)


def _set_elsewhere(graph: dict, node_map: NodeMap, groups: Groups) -> set[At]:
    """What a render sets itself, or :func:`param_fields` offers, with all that shares it."""
    own: list[At] = [
        (node_map.positive, node_map.positive_widget),
        (node_map.seed_node, node_map.seed_widget),
        *((field["node"], field["widget"]) for field in param_fields(graph, node_map)),
        *((source["node"], source["widget"]) for source in find_source_images(graph)),
    ]
    if node_map.lyrics_widget is not None:
        own.append((node_map.lyrics_at, node_map.lyrics_widget))
    if node_map.latent is not None:
        own += [(node_map.latent, "width"), (node_map.latent, "height")]
    return {place for at in own for place in groups.get(at, (at,))}


def _literals(graph: dict) -> Iterator[At]:
    for node_id, node in graph.items():
        inputs = node.get("inputs", {})
        for name, value in inputs.items():
            if not isinstance(value, (str, int, float, bool)):
                continue
            # A choice that brings inputs of its own ("format" with "format.quality"): another
            # choice needs others, which the graph does not hold, so it is not one to change.
            if any(other.startswith(f"{name}.") for other in inputs):
                continue
            yield node_id, name


def _brings_inputs(graph: dict, at: At, object_info: dict | None) -> bool:
    """Whether an input is a choice whose options may bring inputs of their own, also when the one
    saved brought none (``_literals`` tells the others): another option would come without them."""
    node_id, widget = at
    node = graph[node_id]
    spec = _spec_of(_input_spec(object_info, node.get("class_type")), widget, node["inputs"])
    return isinstance(spec, (list, tuple)) and bool(spec) and spec[0] == "COMFY_DYNAMICCOMBO_V3"


def _param(
    graph: dict,
    at: At,
    places: tuple[At, ...],
    object_info: dict | None,
    said: dict | None,
) -> Param:
    node_id, widget = at
    node = graph[node_id]
    spec = _spec_of(_input_spec(object_info, node.get("class_type")), widget, node["inputs"])
    config = _config(spec)
    field = _field(node_id, widget, node["inputs"][widget], spec)
    if said is not None:
        field["label"] = str(said.get("label") or widget)
    meta = node.get("_meta")
    title = meta.get("title") if isinstance(meta, dict) else None
    hint = config.get("tooltip")
    return {
        **field,
        "group": "author" if said is not None else "node",
        "title": str(title or node.get("class_type", node_id)),
        "min": _number(config.get("min")),
        "max": _number(config.get("max")),
        "step": _number(config.get("step")),
        "advanced": config.get("advanced") is True,
        "hint": hint if isinstance(hint, str) and hint else None,
        "also": [{"node": n, "widget": w} for n, w in places if (n, w) != at],
    }


def _field(node_id: str, name: str, value: object, spec: object) -> Field:
    """One input as a field, typed from its object_info ``[type, config]`` entry when given.

    A choice is spelled two ways: the list as the type (``[["a", "b"], {}]``) and the newer
    ``["COMBO", {"options": [...]}]``. Without a spec the kind is read off the value.
    """
    options = _options(spec)
    if options is not None:
        kind: Kind = "enum"
    else:
        declared = spec[0] if isinstance(spec, (list, tuple)) and spec else None
        by_type = _KIND_BY_TYPE.get(declared) if isinstance(declared, str) else None
        kind = by_type or _scalar_kind(value)
        if kind == "string" and _config(spec).get("multiline") is True:
            kind = "text"
    return {
        "node": node_id,
        "widget": name,
        "label": name,
        "kind": kind,
        "options": options,
        "value": value,
    }


def _options(spec: object) -> list[Choice] | None:
    if not isinstance(spec, (list, tuple)) or not spec:
        return None
    if isinstance(spec[0], (list, tuple)):
        return list(spec[0])
    listed = _config(spec).get("options") if spec[0] == "COMBO" else None
    return list(listed) if isinstance(listed, list) else None


def _config(spec: object) -> dict:
    """The second half of an object_info entry: its range, its hint and so on."""
    if isinstance(spec, (list, tuple)) and len(spec) > 1 and isinstance(spec[1], dict):
        return spec[1]
    return {}


def _number(value: object) -> float | None:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _scalar_kind(value: object) -> Kind:
    """The field kind for a literal whose type object_info did not pin down."""
    # bool first: in Python bool is an int, and a checkbox is not a number field.
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    return "string"


def _input_spec(object_info: dict | None, class_type: object) -> dict:
    """The merged required+optional input map for a node class; empty when it is not known."""
    if not object_info or class_type not in object_info:
        return {}
    return _merged(object_info[class_type].get("input", {}))


def _merged(inputs: dict) -> dict:
    return {**inputs.get("required", {}), **inputs.get("optional", {})}


def _spec_of(spec: dict, name: str, inputs: dict) -> object:
    """An input's entry; for one a choice brought (``format.quality``), from that choice's own."""
    if name in spec or "." not in name:
        return spec.get(name)
    parent, _, own = name.partition(".")
    for option in _config(spec.get(parent)).get("options", []):
        if isinstance(option, dict) and option.get("key") == inputs.get(parent):
            return _spec_of(_merged(option.get("inputs", {})), own, inputs)
    return None
