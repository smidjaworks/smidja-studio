"""Walking an API graph, ``{id: {"class_type", "inputs"}}``: what is a wire, what feeds what."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TypeGuard

MAX_DEPTH = 8


def is_link(value: object) -> TypeGuard[list | tuple]:
    return (
        isinstance(value, (list, tuple))
        and len(value) == 2
        and isinstance(value[0], (str, int))
        and isinstance(value[1], int)
    )


def upstream(graph: dict, link: object, depth: int = MAX_DEPTH) -> Iterator[str]:
    """The nodes a wire comes from, the nearest first, each once."""
    seen: set[str] = set()
    layer = [str(link[0])] if is_link(link) else []
    for _ in range(depth + 1):
        after: list[str] = []
        for node_id in layer:
            if node_id in seen or node_id not in graph:
                continue
            seen.add(node_id)
            yield node_id
            inputs = graph[node_id].get("inputs", {})
            after += [str(value[0]) for value in inputs.values() if is_link(value)]
        layer = after
