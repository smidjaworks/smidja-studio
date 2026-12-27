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
the ``lyrics`` role, set when a prompt comes with lyrics. Either text may be wired in from a
node that only holds words (YuE2's), and is then set there.

A file from ComfyUI's plain *Save* is made into the same flat map first
(:mod:`comfy_batch.convert`).
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .convert import is_plain_save, to_api
from .graph import MAX_DEPTH, is_link, upstream
from .shared import At, Groups, shared_inputs

SAMPLER_CLASSES = frozenset(
    {"KSampler", "KSamplerAdvanced", "SamplerCustom", "SamplerCustomAdvanced"}
)
SAVE_CLASSES = frozenset({"SaveImage", "SaveImageWebsocket", "PreviewImage"})
# A latent that comes out of one of these is img2img: there is no size to set.
IMG2IMG_MARKERS = frozenset({"VAEEncode", "VAEEncodeForInpaint", "VAEEncodeTiled"})


class Unmapped(ValueError):
    """A graph :func:`auto_map` cannot map, and what of it was not found."""

    def __init__(self, what: Literal["sampler", "prompt", "seed"], said: str) -> None:
        self.what = what
        super().__init__(said)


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
    # The widget that holds the words to sing, when the workflow takes them, and its node when
    # that is not ``positive``.
    lyrics_widget: str | None = None
    lyrics_node: str | None = None
    # The widget on ``negative`` that holds its prompt, as ``positive_widget`` is: ``prompt``
    # on Qwen-Image's edit encoders.
    negative_widget: str = "text"

    @property
    def lyrics_at(self) -> str:
        """The node the lyrics are set on, when there is a ``lyrics_widget``."""
        return self.lyrics_node or self.positive

    def as_dict(self) -> dict:
        apart = {"lyrics_node": self.lyrics_node} if self.lyrics_node else {}
        return {
            "sampler": self.sampler,
            "positive": self.positive,
            "positive_widget": self.positive_widget,
            "lyrics_widget": self.lyrics_widget,
            **apart,
            "negative": self.negative,
            "negative_widget": self.negative_widget,
            "seed_node": self.seed_node,
            "seed_widget": self.seed_widget,
            "latent": self.latent,
        }


def load_workflow(path: str | Path, object_info: dict | None = None) -> dict:
    """Load and lightly validate a workflow, as its API-format graph.

    A plain *Save* is made into one; ``object_info``, ComfyUI's node info, is what an older
    save needs for that (:class:`~comfy_batch.convert.NeedsNodeInfo` without it).
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if is_plain_save(data):
        return to_api(data, object_info)
    if not isinstance(data, dict) or not data or "nodes" in data:
        raise ValueError(
            "this is not a ComfyUI workflow; in ComfyUI use Save, or Save (API Format)"
        )
    for node in data.values():
        if not isinstance(node, dict) or "class_type" not in node:
            raise ValueError("workflow is not a map of nodes with a class_type each")
    return data


def _consumers(graph: dict) -> dict[str, list[str]]:
    """For each node, the nodes that read one of its outputs."""
    consumers: dict[str, list[str]] = {}
    for node_id, node in graph.items():
        for value in node.get("inputs", {}).values():
            if is_link(value):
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
# What some models' own encoders call it (ACE-Step's tags, YuE2's style). The names are used for
# other things too, so they are only looked for when the ones above are nowhere on the wire.
_OTHER_PROMPT_WIDGETS = ("tags", "style", "description", "instruction")
# The widgets of a node that only holds words, for a text that is wired in.
_WORDS_WIDGETS = ("value", "text", "string", "prompt")
# The widgets a node holds a song's words in.
LYRICS_WIDGETS = ("lyrics",)


def _prompt_widget(node: dict) -> str | None:
    inputs = node.get("inputs", {})
    return next((w for w in PROMPT_WIDGETS if isinstance(inputs.get(w), str)), None)


def _trace_prompt(graph: dict, link, depth: int = 0) -> tuple[str, str] | None:
    """Follow a conditioning link back to the node that owns the prompt, and its widget."""
    if not is_link(link) or depth > MAX_DEPTH:
        return None
    node_id = str(link[0])
    node = graph.get(node_id)
    if node is None:
        return None
    widget = _prompt_widget(node)
    if widget:
        return node_id, widget
    for value in node.get("inputs", {}).values():
        if is_link(value):
            found = _trace_prompt(graph, value, depth + 1)
            if found:
                return found
    return None


def _trace_words(graph: dict, link: object, widgets: tuple[str, ...]) -> tuple[str, str] | None:
    """The nearest text on a wire under one of ``widgets``, followed to the node that holds the
    words when it is wired in."""
    for node_id in upstream(graph, link):
        inputs = graph[node_id].get("inputs", {})
        for widget in widgets:
            if isinstance(inputs.get(widget), str):
                return node_id, widget
            for source in upstream(graph, inputs.get(widget)):
                held = graph[source].get("inputs", {})
                words = next((w for w in _WORDS_WIDGETS if isinstance(held.get(w), str)), None)
                if words:
                    return source, words
    return None


def _find_positive(graph: dict, inputs: dict) -> tuple[str, str]:
    """The node and the widget that hold the prompt."""
    link = _conditioning(graph, inputs, "positive")
    found = _trace_prompt(graph, link) or _trace_words(
        graph, link, PROMPT_WIDGETS + _OTHER_PROMPT_WIDGETS
    )
    if not found:
        raise Unmapped(
            "prompt",
            "could not trace the positive prompt node from the sampler; "
            "pass --node-map positive=<id>.<input>",
        )
    return found


def _pinned(graph: dict, role: str, pin: str, widgets: tuple[str, ...]) -> tuple[str, str]:
    """The node and the widget a pin names: ``<id>.<input>``, or ``<id>`` alone when the node
    has one of ``widgets``. A pin that names nothing to set is refused."""
    node_id, _, widget = pin.partition(".")
    if node_id not in graph:
        raise ValueError(f"{role}={pin}: the workflow has no node {node_id}")
    inputs = graph[node_id].get("inputs", {})
    if widget:
        if widget in inputs:
            return node_id, widget
        raise ValueError(f"{role}={pin}: node {node_id} has no input {widget!r}")
    # A typed one before a wired one: a text over a wire replaces it.
    named = [w for w in widgets if isinstance(inputs.get(w), str)]
    named += [w for w in widgets if w in inputs]
    if not named:
        raise ValueError(
            f"{role}={pin}: node {node_id} has no text input by a known name; "
            f"say which, as {node_id}.<input>"
        )
    return node_id, named[0]


def _conditioning(graph: dict, inputs: dict, which: str):
    """The sampler's ``positive`` or ``negative`` wire; for a custom sampler, the guider's."""
    if which in inputs:
        return inputs[which]
    guider = inputs.get("guider")
    if not is_link(guider):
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
            if is_link(value):
                return _seed_on(graph, str(value[0]))
            return sampler_id, key
    # SamplerCustomAdvanced takes its seed from a separate noise node.
    noise = inputs.get("noise")
    if is_link(noise):
        return _seed_on(graph, str(noise[0]))
    raise Unmapped(
        "seed",
        f"could not find a seed input on sampler {sampler_id!r}; pass --node-map seed=<id>",
    )


def _seed_on(graph: dict, node_id: str, depth: int = 0) -> tuple[str, str]:
    inputs = graph.get(node_id, {}).get("inputs", {})
    for widget in ("noise_seed", "seed", "value"):
        if widget in inputs:
            # A seed wired from a seed node is set there: writing a number over the wire
            # would leave that node's own value doing nothing.
            if is_link(inputs[widget]) and depth < MAX_DEPTH:
                return _seed_on(graph, str(inputs[widget][0]), depth + 1)
            return node_id, widget
    return node_id, "seed"


def _trace_latent_size(graph: dict, link, depth: int = 0) -> str | None:
    """Follow the latent wire back to the node that sets width and height."""
    if not is_link(link) or depth > MAX_DEPTH:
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
        if is_link(inputs["width"]) or is_link(inputs["height"]):
            return None
        return node_id
    for name in ("latent", "samples", "latent_image"):
        if is_link(inputs.get(name)):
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
            if not is_link(value) or str(value[0]) != node_id:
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
        if is_link(link) and (m := _AUTOGROW.match(other)) and m["group"] == group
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
        for name in [k for k, v in inputs.items() if is_link(v) and str(v[0]) in gone]:
            del inputs[name]
        kept[node_id] = node
    return kept


def auto_map(graph: dict, overrides: dict[str, str] | None = None) -> NodeMap:
    """Detect the prompt/seed/size nodes, letting ``overrides`` pin any of them.

    ``overrides`` maps any of ``sampler``, ``positive``, ``negative``, ``seed``,
    ``latent``, ``lyrics`` to a node id, which wins over detection; a text may be pinned to one
    input of its node, as ``<id>.<input>``. What the graph says itself (:func:`with_takes`) wins
    over detection too, and ``overrides`` over that. :class:`Unmapped` says what was not found.
    """
    overrides = {**_said_takes(graph), **(overrides or {})}
    samplers = [nid for nid, node in graph.items() if node.get("class_type") in SAMPLER_CLASSES]
    if not samplers:
        raise Unmapped("sampler", "no sampler node (KSampler and friends) found in the workflow")

    if "sampler" in overrides:
        sampler_id = overrides["sampler"]
    else:
        consumers = _consumers(graph)
        saving = [s for s in samplers if _reaches_save(graph, consumers, s)]
        sampler_id = sorted(saving or samplers, key=_id_key)[0]

    inputs = graph[sampler_id].get("inputs", {})

    texts = PROMPT_WIDGETS + _OTHER_PROMPT_WIDGETS + _WORDS_WIDGETS
    if "positive" in overrides:
        positive, positive_widget = _pinned(graph, "positive", overrides["positive"], texts)
    else:
        positive, positive_widget = _find_positive(graph, inputs)
    if "lyrics" in overrides:
        lyrics = _pinned(graph, "lyrics", overrides["lyrics"], LYRICS_WIDGETS + texts)
    else:
        lyrics = _trace_words(graph, _conditioning(graph, inputs, "positive"), LYRICS_WIDGETS)
    lyrics_node, lyrics_widget = lyrics or (None, None)
    negative, negative_widget = _negative(graph, inputs, overrides.get("negative"))
    if negative == positive:
        # A negative made by zeroing the positive (ConditioningZeroOut) has no text of its own.
        negative = None

    if "seed" in overrides:
        seed_node, _, seed_widget = overrides["seed"].partition(".")
        if not seed_widget:
            seed_node, seed_widget = _seed_on(graph, seed_node)
    else:
        seed_node, seed_widget = _resolve_seed(graph, sampler_id, inputs)

    latent = overrides.get("latent")
    if latent is None:
        latent = _trace_latent_size(graph, inputs.get("latent_image"))

    return NodeMap(
        sampler=sampler_id,
        positive=positive,
        positive_widget=positive_widget,
        lyrics_widget=lyrics_widget,
        lyrics_node=lyrics_node if lyrics_node != positive else None,
        negative=negative,
        negative_widget=negative_widget,
        seed_node=seed_node,
        seed_widget=seed_widget,
        latent=latent,
    )


def _negative(graph: dict, inputs: dict, pinned: str | None) -> tuple[str | None, str]:
    """The node that holds the negative prompt (``pinned``, or traced) and its widget."""
    if pinned:
        return _pinned(graph, "negative", pinned, ("negative_prompt", *PROMPT_WIDGETS, "value"))
    found = _trace_prompt(graph, _conditioning(graph, inputs, "negative"))
    return found or (None, "text")


def knob_nodes(graph: dict, node_map: NodeMap) -> list[str]:
    """The nodes that hold the sampler's knobs: the sampler, and for a custom sampler the
    sampler and scheduler nodes wired into it (``KSamplerSelect``, ``BasicScheduler``)."""
    inputs = graph.get(node_map.sampler, {}).get("inputs", {})
    return [node_map.sampler] + [
        str(inputs[name][0]) for name in ("sampler", "sigmas") if is_link(inputs.get(name))
    ]


def knob_node(graph: dict, node_map: NodeMap, widget: str) -> str:
    """The node a knob (``steps``, ``cfg`` ...) is set on: the first that holds it, else the sampler."""
    for node_id in knob_nodes(graph, node_map):
        if widget in graph.get(node_id, {}).get("inputs", {}):
            return node_id
    return node_map.sampler


def _holds(graph: dict, link, target: str, depth: int = 0) -> bool:
    """Does ``target`` sit upstream of this link (or is it the node the link comes from)?"""
    if not is_link(link) or depth > MAX_DEPTH:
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


# What a node's ``_meta.takes`` may say one of its inputs is for, and the role it pins.
_TAKES = {"prompt": "positive", "lyrics": "lyrics"}


def with_takes(graph: dict, takes: dict[str, str]) -> dict:
    """A copy of ``graph`` that says itself where its ``prompt`` and its ``lyrics`` go
    (``{"prompt": "<id>.<input>"}``), for :func:`auto_map` to follow wherever it is read next.

    Kept as ``_meta.takes`` on the node, which ComfyUI ignores. An input the graph does not have,
    or that is wired, is left out: the file may have changed since it was said.
    """
    marked = copy.deepcopy(graph)
    for what, at in takes.items():
        node_id, _, widget = at.partition(".")
        node = marked.get(node_id, {})
        if what in _TAKES and isinstance(node.get("inputs", {}).get(widget), str):
            node.setdefault("_meta", {}).setdefault("takes", {})[widget] = what
    return marked


def _said_takes(graph: dict) -> dict[str, str]:
    """The pins a graph carries (:func:`with_takes`), as ``auto_map`` takes them."""
    pins: dict[str, str] = {}
    for node_id, node in graph.items():
        meta = node.get("_meta")
        takes = meta.get("takes") if isinstance(meta, dict) else None
        for widget, what in (takes if isinstance(takes, dict) else {}).items():
            if what in _TAKES and widget in node.get("inputs", {}):
                pins[_TAKES[what]] = f"{node_id}.{widget}"
    return pins


def _shared_in(graph: dict) -> Groups:
    try:
        node_map = auto_map(graph)
    except ValueError:  # no sampler to tell by: what the file says itself
        node_map = None
    return shared_inputs(graph, node_map)


def resolve_overrides(graph: dict, overrides: dict) -> tuple[dict, list[str]]:
    """Split requested overrides into a patch and the ones with nowhere to go.

    ``overrides`` maps a node id to ``{widget: value}``. Returns ``(patch,
    skipped)`` where ``patch`` is the same shape, carrying only the widgets that
    exist as literals on their node, and ``skipped`` names the rest as
    ``"<node>.<widget>"`` so the caller can report them rather than drop them.

    A value that stands in several inputs (:mod:`comfy_batch.shared`) is patched into each, but
    not over one that is asked for by itself.
    """
    groups = _shared_in(graph) if overrides else {}
    patch: dict[str, dict] = {}
    skipped: list[str] = []
    for node_id, widgets in overrides.items():
        inputs = graph.get(node_id, {}).get("inputs", {})
        for widget, value in widgets.items():
            if widget not in inputs or is_link(inputs[widget]):
                skipped.append(f"{node_id}.{widget}")
                continue
            patch.setdefault(node_id, {})[widget] = value
            for other, name in groups.get((node_id, widget), ()):
                if name not in overrides.get(other, {}):
                    patch.setdefault(other, {})[name] = value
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
    :func:`resolve_overrides`, applied last.
    """
    patched = copy.deepcopy(graph)
    groups = shared_inputs(graph, node_map)

    asked: dict[At, object] = {(node_map.positive, node_map.positive_widget): prompt}
    if lyrics is not None and node_map.lyrics_widget:
        asked[node_map.lyrics_at, node_map.lyrics_widget] = lyrics
    asked[node_map.seed_node, node_map.seed_widget] = seed
    if node_map.latent and width and height:
        asked[node_map.latent, "width"] = width
        asked[node_map.latent, "height"] = height
    # Two asked places may share one saved value (a square's side, in its width and its height),
    # so the nearest to what was asked is written last: another input, one called the same, itself.
    writes = [
        ((place == at, place[1] == at[1]), place, value)
        for at, value in asked.items()
        for place in groups.get(at, (at,))
    ]
    for _, (node_id, widget), value in sorted(writes, key=lambda write: write[0]):
        patched[node_id]["inputs"][widget] = value
    for node_id, widgets in (extra or {}).items():
        patched[node_id]["inputs"].update(widgets)
    return patched
