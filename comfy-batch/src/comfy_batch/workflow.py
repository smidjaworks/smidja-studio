"""Read a ComfyUI API-format workflow and work out where to inject a prompt.

A workflow exported with "Save (API Format)" is a flat map of node id to
``{"class_type", "inputs"}``, where an input is either a literal or a link
``[source_node_id, output_index]``. The auto-mapper finds the sampler, the
*positive* text encoder (by tracing the sampler's ``positive`` wire, not by
matching strings), the seed widget, and the latent-size node, so a prompt, a seed,
and a size can be patched into an otherwise untouched graph.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path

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

    def as_dict(self) -> dict:
        return {
            "sampler": self.sampler,
            "positive": self.positive,
            "negative": self.negative,
            "seed_node": self.seed_node,
            "seed_widget": self.seed_widget,
            "latent": self.latent,
        }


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


def _is_link(value) -> bool:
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


def _trace_text(graph: dict, link, depth: int = 0) -> str | None:
    """Follow a conditioning link back to the node that owns the ``text`` widget."""
    if not _is_link(link) or depth > _MAX_DEPTH:
        return None
    node_id = str(link[0])
    node = graph.get(node_id)
    if node is None:
        return None
    inputs = node.get("inputs", {})
    if isinstance(inputs.get("text"), str):
        return node_id
    for value in inputs.values():
        if _is_link(value):
            found = _trace_text(graph, value, depth + 1)
            if found:
                return found
    return None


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
        f"could not find a seed input on sampler {sampler_id!r}; "
        "pass --node-map seed=<id>"
    )


def _seed_on(graph: dict, node_id: str) -> tuple[str, str]:
    inputs = graph.get(node_id, {}).get("inputs", {})
    for widget in ("noise_seed", "seed", "value"):
        if widget in inputs:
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
        return node_id
    for name in ("latent", "samples", "latent_image"):
        if _is_link(inputs.get(name)):
            found = _trace_latent_size(graph, inputs[name], depth + 1)
            if found:
                return found
    return None


def auto_map(graph: dict, overrides: dict[str, str] | None = None) -> NodeMap:
    """Detect the prompt/seed/size nodes, letting ``overrides`` pin any of them.

    ``overrides`` maps any of ``sampler``, ``positive``, ``negative``, ``seed``,
    ``latent`` to a node id, which wins over detection.
    """
    overrides = overrides or {}
    samplers = [
        nid for nid, node in graph.items() if node.get("class_type") in SAMPLER_CLASSES
    ]
    if not samplers:
        raise ValueError("no sampler node (KSampler and friends) found in the workflow")

    if "sampler" in overrides:
        sampler_id = overrides["sampler"]
    else:
        consumers = _consumers(graph)
        saving = [s for s in samplers if _reaches_save(graph, consumers, s)]
        sampler_id = sorted(saving or samplers, key=_id_key)[0]

    inputs = graph[sampler_id].get("inputs", {})

    positive = overrides.get("positive") or _trace_text(graph, inputs.get("positive"))
    if not positive:
        raise ValueError(
            "could not trace the positive prompt node from the sampler; "
            "pass --node-map positive=<id>"
        )
    negative = overrides.get("negative") or _trace_text(graph, inputs.get("negative"))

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
        negative=negative,
        seed_node=seed_node,
        seed_widget=seed_widget,
        latent=latent,
    )


def inject(
    graph: dict,
    node_map: NodeMap,
    *,
    prompt: str,
    seed: int,
    width: int | None = None,
    height: int | None = None,
) -> dict:
    """Return a copy of ``graph`` with the prompt, seed, and size patched in."""
    patched = copy.deepcopy(graph)
    patched[node_map.positive]["inputs"]["text"] = prompt
    patched[node_map.seed_node]["inputs"][node_map.seed_widget] = seed
    if node_map.latent and width and height:
        patched[node_map.latent]["inputs"]["width"] = width
        patched[node_map.latent]["inputs"]["height"] = height
    return patched
