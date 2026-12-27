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
from typing import Literal, TypedDict, cast

from comfy_batch import NodeMap, Unmapped, auto_map, load_workflow, text_inputs, with_takes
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
    # What the graph has none of that the app knows, so that it cannot render: a prompt can be
    # said by hand, a sampler (or its seed) cannot. None when it renders.
    why: Literal["prompt", "sampler"] | None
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
    return with_takes(_graph_of(path), said(path))


def _graph_of(path: Path) -> dict[str, dict[str, object]]:
    """A preset's graph as its file has it.

    An import keeps only what can be read; a file put in the folder by hand may be a save that
    cannot be read by itself, and is refused."""
    try:
        return load_workflow(path)
    except ValueError as exc:
        raise Invalid(
            "pipeline.unread",
            "{pipeline} cannot be read as it lies in its folder; import it on the page, in game › "
            "pipelines, or save it in ComfyUI with Save (API Format)",
            pipeline=path.name,
        ) from exc


def mapped(
    graph: dict[str, dict[str, object]], pipeline: str, pins: dict[str, str] | None = None
) -> NodeMap:
    """Where a render of ``graph`` puts what it sets (``auto_map``); refused, saying what a person
    can do about it, when that is not found. ``pipeline`` is its name."""
    try:
        return auto_map(graph, pins)
    except Unmapped as exc:
        if exc.what == "prompt":
            raise Invalid(
                "pipeline.prompt_unset",
                "no input for the prompt was found in {pipeline}; choose it on the page, in "
                "generate › pipeline: the prompt goes to",
                pipeline=pipeline,
            ) from exc
        raise Invalid(
            "pipeline.no_sampler",
            "{pipeline} has no sampler the app knows (KSampler, KSamplerAdvanced, SamplerCustom, "
            "SamplerCustomAdvanced) with a seed to set, so it cannot be rendered here",
            pipeline=pipeline,
        ) from exc


def takes_of(path: Path, object_info: dict[str, object] | None) -> Takes:
    """Where a preset's prompt and lyrics go now, and every input they could go to."""
    graph = load_pipeline(path)
    by_hand = said(path)
    found: dict[str, str | None] = {"prompt": None, "lyrics": None}
    why: Literal["prompt", "sampler"] | None = None
    try:
        node_map = auto_map(graph)
    except Unmapped as exc:  # no prompt could be traced: that is what the choice is for
        why = "prompt" if exc.what == "prompt" else "sampler"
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
        "why": why,
        "inputs": inputs,
    }


def _take(at: str | None, by_hand: str | None) -> Take | None:
    return None if at is None else {"input": at, "by_hand": at == by_hand}


def _is_one_input(graph: dict[str, dict[str, object]]) -> bool:
    """Whether the prompt and the lyrics land on one input, also when one of the two was found
    there by itself: the lyrics would be written over the prompt."""
    try:
        node_map = auto_map(graph)
    except Unmapped:
        return False
    prompt = (node_map.positive, node_map.positive_widget)
    return prompt == (node_map.lyrics_at, node_map.lyrics_widget)


def say(path: Path, asked: Mapping[str, str | None]) -> None:
    """Keep what a person says of a preset, by role; None finds that one by itself again."""
    graph = _graph_of(path)
    kept = {role: at for role in ROLES if (at := asked.get(role)) is not None}
    for at in kept.values():
        node_id, _, widget = at.partition(".")
        inputs = cast("dict[str, object]", graph.get(node_id, {}).get("inputs") or {})
        if not isinstance(inputs.get(widget), str):
            raise Invalid(
                "pipeline.input_unknown",
                "the workflow has no text input {input}",
                input=at,
            )
    if len(set(kept.values())) < len(kept) or _is_one_input(with_takes(graph, kept)):
        raise Invalid(
            "pipeline.input_twice", "the prompt and the lyrics cannot go to the same input"
        )
    if kept:
        write_atomic(takes_file(path), json.dumps(kept, indent=2) + "\n")
    else:
        takes_file(path).unlink(missing_ok=True)
