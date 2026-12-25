"""Read a ComfyUI API-format workflow and work out where to inject a prompt.

A workflow exported with "Save (API Format)" is a flat map of node id to
``{"class_type", "inputs"}``, where an input is either a literal or a link
``[source_node_id, output_index]``. The auto-mapper finds the sampler, the
*positive* text encoder (by tracing the sampler's ``positive`` wire, not by
matching strings), the seed widget, and the latent-size node, so a prompt, a seed,
and a size can be patched into an otherwise untouched graph.

A custom sampler (``SamplerCustomAdvanced``) has no ``positive`` input: its prompt
comes through a guider (``BasicGuider.conditioning``, ``CFGGuider.positive``), and
the node that makes the conditioning may hold the prompt as ``prompt`` rather than
``text`` (MiniMax H3's ``MiniMaxH3ImageToVideo``). Its seed comes from a noise node,
whose seed may itself be wired from a seed node.

A music model's encoder takes two texts: MiniMax Music 3's ``MiniMaxMusic3TextEncode``
holds the prompt as ``caption`` and the words to sing as ``lyrics``. The second one is
the ``lyrics`` role, set when a prompt comes with lyrics.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TypeGuard

SAMPLER_CLASSES = frozenset(
    {"KSampler", "KSamplerAdvanced", "SamplerCustom", "SamplerCustomAdvanced"}
)
SAVE_CLASSES = frozenset({"SaveImage", "SaveImageWebsocket", "PreviewImage"})
# A latent that comes out of one of these is img2img: there is no size to set.
IMG2IMG_MARKERS = frozenset({"VAEEncode", "VAEEncodeForInpaint", "VAEEncodeTiled"})

_MAX_DEPTH = 8


@dataclass(frozen=True)
class NodeMap:
    """Which nodes hold the prompt, the seed, and the size in a workflow."""

    sampler: str
    positive: str
    negative: str | None
    seed_node: str
    seed_widget: str
    latent: str | None
    # The widget on ``positive`` that holds the prompt: ``text`` on a text encoder,
    # ``prompt`` on a node that encodes its own (MiniMax H3's image-to-video node).
    positive_widget: str = "text"
    # The widget on ``positive`` that holds the words to sing, when its node takes them.
    lyrics_widget: str | None = None
    # The widget on ``negative`` that holds its prompt, as ``positive_widget`` is: ``prompt``
    # on Qwen-Image's edit encoders.
    negative_widget: str = "text"

    def as_dict(self) -> dict:
        return {
            "sampler": self.sampler,
            "positive": self.positive,
            "positive_widget": self.positive_widget,
            "lyrics_widget": self.lyrics_widget,
            "negative": self.negative,
            "negative_widget": self.negative_widget,
            "seed_node": self.seed_node,
            "seed_widget": self.seed_widget,
            "latent": self.latent,
        }


# The seed widget is set from the batch's seed strategy, not offered as a plain
# override; everything else literal on the sampler node is fair game.
_SEED_WIDGETS = frozenset({"seed", "noise_seed"})
# How ComfyUI's object_info spells an input's type, mapped to a field kind.
_KIND_BY_TYPE = {"INT": "int", "FLOAT": "float", "BOOLEAN": "bool", "STRING": "string"}


def load_workflow(path: str | Path) -> dict:
    """Load and lightly validate an API-format workflow graph."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    # A UI-format export nests the graph under "nodes" as a list; the API format
    # is a flat object of id -> node. Guide the user to the right export.
    if not isinstance(data, dict) or "nodes" in data:
        raise ValueError(
            "this is not an API-format workflow; in ComfyUI use "
            "Save (API Format), not the plain Save"
        )
    for node in data.values():
        if not isinstance(node, dict) or "class_type" not in node:
            raise ValueError("workflow is not a map of nodes with a class_type each")
    return data


def _is_link(value: object) -> TypeGuard[list | tuple]:
    return (
        isinstance(value, (list, tuple))
        and len(value) == 2
        and isinstance(value[0], (str, int))
        and isinstance(value[1], int)
    )


def _consumers(graph: dict) -> dict[str, list[str]]:
    """For each node, the nodes that read one of its outputs."""
    consumers: dict[str, list[str]] = {}
    for node_id, node in graph.items():
        for value in node.get("inputs", {}).values():
            if _is_link(value):
                consumers.setdefault(str(value[0]), []).append(node_id)
    return consumers


def _reaches_save(graph: dict, consumers: dict[str, list[str]], start: str) -> bool:
    """Does this node's output flow into a SaveImage/PreviewImage?"""
    seen: set[str] = set()
    stack = [start]
    while stack:
        node_id = stack.pop()
        if node_id in seen:
            continue
        seen.add(node_id)
        if graph.get(node_id, {}).get("class_type") in SAVE_CLASSES:
            return True
        stack.extend(consumers.get(node_id, ()))
    return False


def _id_key(node_id: str):
    # Numeric ids sort numerically, so node "2" comes before "10".
    return (0, int(node_id)) if str(node_id).isdigit() else (1, str(node_id))


# The widgets a node holds its prompt in, in the order they are looked for.
PROMPT_WIDGETS = ("text", "prompt", "caption")
# The widgets a node holds a song's words in.
LYRICS_WIDGETS = ("lyrics",)


def _prompt_widget(node: dict) -> str | None:
    inputs = node.get("inputs", {})
    return next((w for w in PROMPT_WIDGETS if isinstance(inputs.get(w), str)), None)


def _lyrics_widget(node: dict) -> str | None:
    inputs = node.get("inputs", {})
    return next((w for w in LYRICS_WIDGETS if isinstance(inputs.get(w), str)), None)


def _trace_prompt(graph: dict, link, depth: int = 0) -> tuple[str, str] | None:
    """Follow a conditioning link back to the node that owns the prompt, and its widget."""
    if not _is_link(link) or depth > _MAX_DEPTH:
        return None
    node_id = str(link[0])
    node = graph.get(node_id)
    if node is None:
        return None
    widget = _prompt_widget(node)
    if widget:
        return node_id, widget
    for value in node.get("inputs", {}).values():
        if _is_link(value):
            found = _trace_prompt(graph, value, depth + 1)
            if found:
                return found
    return None


def _conditioning(graph: dict, inputs: dict, which: str):
    """The sampler's ``positive`` or ``negative`` wire; for a custom sampler, the guider's."""
    if which in inputs:
        return inputs[which]
    guider = inputs.get("guider")
    if not _is_link(guider):
        return None
    guider_inputs = graph.get(str(guider[0]), {}).get("inputs", {})
    if which in guider_inputs:  # CFGGuider and DualCFGGuider name both
        return guider_inputs[which]
    # BasicGuider has one conditioning and no negative.
    return guider_inputs.get("conditioning") if which == "positive" else None


def _resolve_seed(graph: dict, sampler_id: str, inputs: dict) -> tuple[str, str]:
    """The node and widget name that carry the seed for this sampler."""
    for key in ("seed", "noise_seed"):
        if key in inputs:
            value = inputs[key]
            if _is_link(value):
                return _seed_on(graph, str(value[0]))
            return sampler_id, key
    # SamplerCustomAdvanced takes its seed from a separate noise node.
    noise = inputs.get("noise")
    if _is_link(noise):
        return _seed_on(graph, str(noise[0]))
    raise ValueError(
        f"could not find a seed input on sampler {sampler_id!r}; pass --node-map seed=<id>"
    )


def _seed_on(graph: dict, node_id: str, depth: int = 0) -> tuple[str, str]:
    inputs = graph.get(node_id, {}).get("inputs", {})
    for widget in ("noise_seed", "seed", "value"):
        if widget in inputs:
            # A seed wired from a seed node is set there: writing a number over the wire
            # would leave that node's own value doing nothing.
            if _is_link(inputs[widget]) and depth < _MAX_DEPTH:
                return _seed_on(graph, str(inputs[widget][0]), depth + 1)
            return node_id, widget
    return node_id, "seed"


def _trace_latent_size(graph: dict, link, depth: int = 0) -> str | None:
    """Follow the latent wire back to the node that sets width and height."""
    if not _is_link(link) or depth > _MAX_DEPTH:
        return None
    node_id = str(link[0])
    node = graph.get(node_id)
    if node is None:
        return None
    if node.get("class_type") in IMG2IMG_MARKERS:
        return None  # img2img: the size comes from the source image, not a widget
    inputs = node.get("inputs", {})
    if "width" in inputs and "height" in inputs:
        # A size wired from elsewhere (a resolution selector) is set there, not here.
        if _is_link(inputs["width"]) or _is_link(inputs["height"]):
            return None
        return node_id
    for name in ("latent", "samples", "latent_image"):
        if _is_link(inputs.get(name)):
            found = _trace_latent_size(graph, inputs[name], depth + 1)
            if found:
                return found
    return None


# An input a node grows one slot at a time (ComfyUI's autogrow): ``<group>.<name><N>``, as
# ``images.image_1`` on Qwen-Image's edit encoder or ``images.image0`` on BatchImagesNode.
_AUTOGROW = re.compile(r"^(?P<group>.+\.[A-Za-z]+?)(?P<sep>_?)(?P<n>\d+)$")


def _source_role(graph: dict, node_id: str) -> tuple[str | None, int | None]:
    """What one ``LoadImage`` is to the nodes that read it: ``(role, position)``."""
    firsts = later = plain = 0
    position = None
    for node in graph.values():
        inputs = node.get("inputs", {})
        for name, value in inputs.items():
            if not _is_link(value) or str(value[0]) != node_id:
                continue
            grown = _AUTOGROW.match(name)
            if not grown:
                plain += 1
                continue
            if grown["sep"] and position is None:
                position = int(grown["n"])
            if int(grown["n"]) == _first_slot(inputs, grown["group"]):
                firsts += 1
            else:
                later += 1
    if firsts:
        return ("edit", position)
    if later and not plain:
        return ("reference", position)
    return (None, position)


def _first_slot(inputs: dict, group: str) -> int:
    """The lowest N among the linked slots of one autogrow input group."""
    return min(
        int(m["n"])
        for other, link in inputs.items()
        if _is_link(link) and (m := _AUTOGROW.match(other)) and m["group"] == group
    )


def _source_roles(graph: dict, nodes: list[str]) -> dict[str, tuple[str | None, int | None]]:
    """What each ``LoadImage`` in ``nodes`` is to the nodes that read it: ``(role, position)``.

    A picture that goes into the first slot of an autogrow image input (``images.image_1``) is
    the one the graph works on, ``"edit"``; one that goes only into later slots of such inputs
    is a ``"reference"`` beside it, which the graph can do without once that slot is taken out
    (:func:`drop_nodes`). ``position`` is its N in an ``image_N`` input. A picture read by no
    autogrow input is neither (``None``), as are all of them when none is the first slot.
    """
    found = {node_id: _source_role(graph, node_id) for node_id in nodes}
    if not any(role == "edit" for role, _ in found.values()):
        # No picture is the one worked on: none can be told from another.
        return {node_id: (None, position) for node_id, (_, position) in found.items()}
    return found


def find_source_images(graph: dict) -> list[dict]:
    """The ``LoadImage`` nodes of a workflow: where a source image goes in.

    Each is ``{node, widget, label, value, role, position}``; ``value`` is the file
    name saved in the workflow, which only renders if ComfyUI has that file in its
    input folder, so a caller that has an image of its own uploads it and overrides the
    widget. A node whose image is wired from elsewhere has nothing to set and is left
    out. ``role`` is ``"edit"`` for the picture an encoder with autogrow image inputs
    works on, ``"reference"`` for one that only goes into its later slots (and can be
    left out with :func:`drop_nodes`), ``None`` when the graph does not tell; ``position``
    is its N in the encoder's ``image_N`` input, or ``None``.
    """
    found = []
    for node_id in sorted(graph, key=_id_key):
        node = graph[node_id]
        value = node.get("inputs", {}).get("image")
        if node.get("class_type") != "LoadImage" or not isinstance(value, str):
            continue
        title = (node.get("_meta") or {}).get("title")
        found.append(
            {
                "node": node_id,
                "widget": "image",
                "label": title or f"source image {node_id}",
                "value": value,
            }
        )
    roles = _source_roles(graph, [f["node"] for f in found])
    for source in found:
        source["role"], source["position"] = roles[source["node"]]
    return found


def drop_nodes(graph: dict, nodes) -> dict:
    """A copy of ``graph`` without ``nodes`` and without every input wired from one of them.

    Meant for a picture slot the graph can do without (a ``"reference"`` of
    :func:`find_source_images`): an autogrow input simply has one slot fewer. Removing a
    node a required input reads leaves a graph ComfyUI refuses.
    """
    gone = {str(n) for n in nodes}
    kept = {}
    for node_id, node in graph.items():
        if node_id in gone:
            continue
        node = copy.deepcopy(node)
        inputs = node.get("inputs", {})
        for name in [k for k, v in inputs.items() if _is_link(v) and str(v[0]) in gone]:
            del inputs[name]
        kept[node_id] = node
    return kept


def auto_map(graph: dict, overrides: dict[str, str] | None = None) -> NodeMap:
    """Detect the prompt/seed/size nodes, letting ``overrides`` pin any of them.

    ``overrides`` maps any of ``sampler``, ``positive``, ``negative``, ``seed``,
    ``latent`` to a node id, which wins over detection.
    """
    overrides = overrides or {}
    samplers = [nid for nid, node in graph.items() if node.get("class_type") in SAMPLER_CLASSES]
    if not samplers:
        raise ValueError("no sampler node (KSampler and friends) found in the workflow")

    if "sampler" in overrides:
        sampler_id = overrides["sampler"]
    else:
        consumers = _consumers(graph)
        saving = [s for s in samplers if _reaches_save(graph, consumers, s)]
        sampler_id = sorted(saving or samplers, key=_id_key)[0]

    inputs = graph[sampler_id].get("inputs", {})

    if "positive" in overrides:
        positive = overrides["positive"]
        positive_widget = _prompt_widget(graph.get(positive, {})) or "text"
    else:
        found = _trace_prompt(graph, _conditioning(graph, inputs, "positive"))
        if not found:
            raise ValueError(
                "could not trace the positive prompt node from the sampler; "
                "pass --node-map positive=<id>"
            )
        positive, positive_widget = found
    negative, negative_widget = _negative(graph, inputs, overrides.get("negative"))
    if negative == positive:
        # A negative made by zeroing the positive (ConditioningZeroOut) has no text of its own.
        negative = None

    if "seed" in overrides:
        seed_node, seed_widget = _seed_on(graph, overrides["seed"])
    else:
        seed_node, seed_widget = _resolve_seed(graph, sampler_id, inputs)

    latent = overrides.get("latent")
    if latent is None:
        latent = _trace_latent_size(graph, inputs.get("latent_image"))

    return NodeMap(
        sampler=sampler_id,
        positive=positive,
        positive_widget=positive_widget,
        lyrics_widget=_lyrics_widget(graph.get(positive, {})),
        negative=negative,
        negative_widget=negative_widget,
        seed_node=seed_node,
        seed_widget=seed_widget,
        latent=latent,
    )


def _negative(graph: dict, inputs: dict, pinned: str | None) -> tuple[str | None, str]:
    """The node that holds the negative prompt (``pinned``, or traced) and its widget."""
    if pinned:
        return pinned, _prompt_widget(graph.get(pinned, {})) or "text"
    found = _trace_prompt(graph, _conditioning(graph, inputs, "negative"))
    return found or (None, "text")


def _scalar_kind(value) -> str:
    """The field kind for a literal whose type object_info did not pin down."""
    # bool first: in Python bool is an int, and a checkbox is not a number field.
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    return "string"


def _sampler_field(name: str, value, spec) -> dict:
    """Describe one sampler input, typed from its object_info spec when given.

    ``spec`` is object_info's ``[type, config]`` entry for this input, or ``None``
    when ComfyUI wasn't reachable. A list ``type`` is an enum (its options); a
    string names a scalar type. Without a spec the kind is read off the value.
    """
    options = None
    if isinstance(spec, (list, tuple)) and spec:
        type_decl = spec[0]
        if isinstance(type_decl, (list, tuple)):  # an enum: the options list
            kind, options = "enum", list(type_decl)
        else:
            kind = _KIND_BY_TYPE.get(type_decl, _scalar_kind(value))
    else:
        kind = _scalar_kind(value)
    return {
        "node": None,
        "widget": name,
        "label": name,
        "kind": kind,
        "options": options,
        "value": value,
    }


def knob_nodes(graph: dict, node_map: NodeMap) -> list[str]:
    """The nodes that hold the sampler's knobs: the sampler, and for a custom sampler the
    sampler and scheduler nodes wired into it (``KSamplerSelect``, ``BasicScheduler``)."""
    inputs = graph.get(node_map.sampler, {}).get("inputs", {})
    return [node_map.sampler] + [
        str(inputs[name][0]) for name in ("sampler", "sigmas") if _is_link(inputs.get(name))
    ]


def knob_node(graph: dict, node_map: NodeMap, widget: str) -> str:
    """The node a knob (``steps``, ``cfg`` ...) is set on: the first that holds it, else the sampler."""
    for node_id in knob_nodes(graph, node_map):
        if widget in graph.get(node_id, {}).get("inputs", {}):
            return node_id
    return node_map.sampler


def param_fields(graph: dict, node_map: NodeMap, object_info: dict | None = None) -> list[dict]:
    """The overridable fields of a workflow: the sampler's knobs and the negative.

    Each field is ``{node, widget, label, kind, options, value}``, where ``kind``
    is one of int/float/bool/string/enum/text and ``options`` lists an enum's
    choices (from ComfyUI's ``object_info`` when it was passed, else ``None`` and
    the field is free text). Only literal inputs are offered -- a wired input has
    no value to set -- and the seed widget is left out, since the batch's seed
    strategy already drives it. The negative prompt comes last, as free text.
    """
    fields: list[dict] = []
    for node_id in knob_nodes(graph, node_map):
        node = graph.get(node_id, {})
        inputs = node.get("inputs", {})
        spec = _input_spec(object_info, node.get("class_type"))
        # object_info's order reads best (steps, cfg, sampler_name, ...); fall back to
        # the graph's own order when there is no spec.
        names = list(spec) if spec else list(inputs)
        for name in names:
            if name not in inputs or name in _SEED_WIDGETS or _is_link(inputs[name]):
                continue
            field = _sampler_field(name, inputs[name], spec.get(name) if spec else None)
            field["node"] = node_id
            fields.append(field)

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


def _input_spec(object_info: dict | None, class_type) -> dict | None:
    """The merged required+optional input map for a node class, or ``None``."""
    if not object_info or class_type not in object_info:
        return None
    info = object_info[class_type].get("input", {})
    return {**info.get("required", {}), **info.get("optional", {})}


def _holds(graph: dict, link, target: str, depth: int = 0) -> bool:
    """Does ``target`` sit upstream of this link (or is it the node the link comes from)?"""
    if not _is_link(link) or depth > _MAX_DEPTH:
        return False
    node_id = str(link[0])
    if node_id == target:
        return True
    inputs = graph.get(node_id, {}).get("inputs", {})
    return any(_holds(graph, value, target, depth + 1) for value in inputs.values())


def find_prompt_enhancer(graph: dict, node_map: NodeMap) -> dict | None:
    """The switch that sends the prompt through a prompt enhancer (an LLM that rewrites it).

    A workflow with one, like ComfyUI's Qwen-Image 2.1 edit template, has an if/else switch
    whose one branch is wired from the enhancer, which holds the prompt, and whose other branch
    is a literal text. Skipping the enhancer is then an ordinary override: the switch set to
    ``bypass`` and the prompt written into the ``text`` input. Answers ``{"node", "widget",
    "bypass", "text"}``, or ``None`` when the prompt does not go through such a switch.
    """
    for node_id in sorted(graph, key=_id_key):
        inputs = graph[node_id].get("inputs", {})
        if not isinstance(inputs.get("switch"), bool):
            continue
        for through, other, bypass in (
            ("on_true", "on_false", False),
            ("on_false", "on_true", True),
        ):
            if isinstance(inputs.get(other), str) and _holds(
                graph, inputs.get(through), node_map.positive
            ):
                return {"node": node_id, "widget": "switch", "bypass": bypass, "text": other}
    return None


def resolve_overrides(graph: dict, overrides: dict) -> tuple[dict, list[str]]:
    """Split requested overrides into a patch and the ones with nowhere to go.

    ``overrides`` maps a node id to ``{widget: value}``. Returns ``(patch,
    skipped)`` where ``patch`` is the same shape, carrying only the widgets that
    exist as literals on their node, and ``skipped`` names the rest as
    ``"<node>.<widget>"`` so the caller can report them rather than drop them.
    """
    patch: dict[str, dict] = {}
    skipped: list[str] = []
    for node_id, widgets in overrides.items():
        inputs = graph.get(node_id, {}).get("inputs", {})
        for widget, value in widgets.items():
            if widget not in inputs or _is_link(inputs[widget]):
                skipped.append(f"{node_id}.{widget}")
                continue
            patch.setdefault(node_id, {})[widget] = value
    return patch, skipped


def inject(
    graph: dict,
    node_map: NodeMap,
    *,
    prompt: str,
    seed: int,
    lyrics: str | None = None,
    width: int | None = None,
    height: int | None = None,
    extra: dict | None = None,
) -> dict:
    """Return a copy of ``graph`` with the prompt, seed, size, and ``extra`` in.

    ``lyrics`` goes in only when the prompt node takes them; ``None`` keeps the saved ones.
    ``extra`` is a ``{node_id: {widget: value}}`` patch from
    :func:`resolve_render_params`, applied last.
    """
    patched = copy.deepcopy(graph)
    patched[node_map.positive]["inputs"][node_map.positive_widget] = prompt
    if lyrics is not None and node_map.lyrics_widget:
        patched[node_map.positive]["inputs"][node_map.lyrics_widget] = lyrics
    patched[node_map.seed_node]["inputs"][node_map.seed_widget] = seed
    if node_map.latent and width and height:
        patched[node_map.latent]["inputs"]["width"] = width
        patched[node_map.latent]["inputs"]["height"] = height
    for node_id, widgets in (extra or {}).items():
        patched[node_id]["inputs"].update(widgets)
    return patched
