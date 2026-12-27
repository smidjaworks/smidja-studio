"""Which input of a pipeline takes the prompt, and which the lyrics, when a person says so.

comfy-batch finds both by tracing the graph. Where it finds the wrong one, or none, the right one
is said once for the pipeline and kept in ``<preset>.json.takes`` beside it, as a kind set by hand
is, so the graph's own file stays what ComfyUI exported. :func:`load_pipeline` reads a preset with
that said in its graph; whatever maps the graph after (a render, a sweep, an agent) follows it.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

from comfy_batch import auto_map, load_workflow, text_inputs, with_takes
from sprite_workbench.web.errors import Invalid
from workbench_core.jsonstore import read_json
from workbench_fs import write_atomic

ROLES = ("prompt", "lyrics")
_SUFFIX = ".takes"


class Take(TypedDict):
    """Where one of the two goes, and whether a person said so."""

    input: str
    by_hand: bool


class TextInput(TypedDict):
    input: str
    label: str
    node: str


class Takes(TypedDict):
    prompt: Take | None
    lyrics: Take | None
    # Every input that holds words, for choosing another.
    inputs: list[TextInput]


def takes_file(path: Path) -> Path:
    return path.with_name(path.name + _SUFFIX)


def said(path: Path) -> dict[str, str]:
    """What was said by hand for a preset, by role; empty when nothing was."""
    kept = read_json(takes_file(path))
    return {role: at for role in ROLES if isinstance(at := kept.get(role), str)}


def load_pipeline(path: Path) -> dict[str, dict[str, object]]:
    """A preset's graph, saying itself where its prompt and lyrics go when a person said so."""
    return with_takes(load_workflow(path), said(path))


def takes_of(path: Path, object_info: dict[str, object] | None) -> Takes:
    """Where a preset's prompt and lyrics go now, and every input they could go to."""
    graph = load_pipeline(path)
    by_hand = said(path)
    found: dict[str, str | None] = {"prompt": None, "lyrics": None}
    try:
        node_map = auto_map(graph)
    except ValueError:  # no prompt could be traced: that is what the choice is for
        pass
    else:
        found["prompt"] = f"{node_map.positive}.{node_map.positive_widget}"
        if node_map.lyrics_widget:
            found["lyrics"] = f"{node_map.lyrics_at}.{node_map.lyrics_widget}"
    inputs: list[TextInput] = [
        {
            "input": f"{field['node']}.{field['widget']}",
            "label": field["label"],
            "node": field["title"],
        }
        for field in text_inputs(graph, object_info)
    ]
    return {
        "prompt": _take(found["prompt"], by_hand.get("prompt")),
        "lyrics": _take(found["lyrics"], by_hand.get("lyrics")),
        "inputs": inputs,
    }


def _take(at: str | None, by_hand: str | None) -> Take | None:
    return None if at is None else {"input": at, "by_hand": at == by_hand}


def say(path: Path, asked: Mapping[str, str | None]) -> None:
    """Keep what a person says of a preset, by role; None finds that one by itself again."""
    graph = load_workflow(path)
    kept = {role: at for role in ROLES if (at := asked.get(role)) is not None}
    for at in kept.values():
        node_id, _, widget = at.partition(".")
        inputs = graph.get(node_id, {}).get("inputs", {})
        if not isinstance(inputs.get(widget), str):
            raise Invalid(
                "pipeline.input_unknown",
                "the workflow has no text input {input}",
                input=at,
            )
    if len(set(kept.values())) < len(kept):
        raise Invalid(
            "pipeline.input_twice", "the prompt and the lyrics cannot go to the same input"
        )
    if kept:
        write_atomic(takes_file(path), json.dumps(kept, indent=2) + "\n")
    else:
        takes_file(path).unlink(missing_ok=True)
