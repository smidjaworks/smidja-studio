"""Values that stand in several inputs of a graph and are one value to whoever set them.

A song's length sizes the audio and is told to the encoder; a seed goes to the sampler and to the
encoder that plans the song. On the canvas each is one primitive wired to both, and in an API
graph it is written into each, the wire gone. Setting one of them has to set them all.

A plain save says which belong together (``_meta.shared``, see :mod:`comfy_batch.convert`). An API
export does not, so there it is told only where it is all but certain: a seed, or a length in
seconds, with the same saved value on nodes that feed the same sampler.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from .graph import is_link, upstream

if TYPE_CHECKING:
    from .workflow import NodeMap

# One input of a graph: its node and its name.
At = tuple[str, str]
# Every input that shares its value with others, and all of those, itself among them.
Groups = dict[At, tuple[At, ...]]

SEED_WIDGETS = frozenset({"seed", "noise_seed"})
LENGTH_WIDGETS = frozenset({"seconds", "duration", "max_duration", "audio_length"})


def shared_label(graph: dict, node_id: str, widget: str) -> dict | None:
    """What a plain save said about this input: ``{"id", "label", "order"}``, or ``None``."""
    meta = graph.get(node_id, {}).get("_meta")
    shared = meta.get("shared") if isinstance(meta, dict) else None
    said = shared.get(widget) if isinstance(shared, dict) else None
    return said if isinstance(said, dict) and "id" in said else None


def shared_inputs(graph: dict, node_map: NodeMap | None = None) -> Groups:
    """The inputs that share a value. ``node_map`` finds the sampler for what no save tells."""
    told: dict[str, list[At]] = {}
    for node_id, node in graph.items():
        for widget, value in node.get("inputs", {}).items():
            said = None if is_link(value) else shared_label(graph, node_id, widget)
            if said is not None:
                told.setdefault(str(said["id"]), []).append((node_id, widget))
    groups: Groups = {}
    for places in told.values():
        _join(groups, places)
    if node_map is not None:
        for places in _alike(graph, node_map):
            _join(groups, places)
    return groups


def _join(groups: Groups, places: Iterable[At]) -> None:
    """Make one group of ``places`` and of every group one of them is in already."""
    together = dict.fromkeys(other for at in places for other in groups.get(at, (at,)))
    if len(together) > 1:
        whole = tuple(together)
        groups.update(dict.fromkeys(whole, whole))


def _alike(graph: dict, node_map: NodeMap) -> Iterable[list[At]]:
    inputs = graph.get(node_map.sampler, {}).get("inputs", {})
    feeding = list(
        dict.fromkeys(
            node_id
            for name in ("positive", "negative", "guider", "latent_image")
            for node_id in upstream(graph, inputs.get(name))
        )
    )
    seed_at = (node_map.seed_node, node_map.seed_widget)
    seed = graph.get(seed_at[0], {}).get("inputs", {}).get(seed_at[1])
    if _is_number(seed):
        yield [seed_at, *_holding(graph, feeding, SEED_WIDGETS, seed)]
    lengths = {
        value
        for node_id in feeding
        for widget, value in graph[node_id].get("inputs", {}).items()
        if widget in LENGTH_WIDGETS and _is_number(value)
    }
    for length in lengths:
        yield list(_holding(graph, feeding, LENGTH_WIDGETS, length))


def _holding(graph: dict, nodes: list[str], widgets: frozenset[str], value: object) -> list[At]:
    return [
        (node_id, widget)
        for node_id in nodes
        for widget, held in graph[node_id].get("inputs", {}).items()
        if widget in widgets and _is_number(held) and held == value
    ]


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)
