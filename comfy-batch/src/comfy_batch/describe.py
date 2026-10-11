"""Ask a vision-language model in ComfyUI what is in an image.

The graph this drives is ``LoadImage -> TextGenerate -> PreviewAny``: there is no
sampler and no image output, so none of the prompt/seed/size auto-mapping applies.
The answer comes back as text in the history entry rather than as a file, which is
why this lives apart from ``run_batch``.
"""

from __future__ import annotations

import copy

from .client import ComfyClient, ComfyError, collect_text
from .workflow import find_source_images

TEXT_CLASSES = frozenset({"TextGenerate"})


def find_text_node(graph: dict) -> str | None:
    """The id of the first ``TextGenerate`` node, or ``None`` if the graph has none."""
    for node_id in sorted(graph, key=lambda n: (0, int(n)) if str(n).isdigit() else (1, str(n))):
        if graph[node_id].get("class_type") in TEXT_CLASSES:
            return node_id
    return None


def describe_workflow_ok(graph: dict) -> str | None:
    """Why a graph cannot describe an image, or ``None`` when it can."""
    if find_text_node(graph) is None:
        return "the workflow has no Generate Text (TextGenerate) node"
    if not find_source_images(graph):
        return "the workflow has no Load Image node to put the picture in"
    return None


def patch_describe(
    graph: dict,
    *,
    image: str,
    instruction: str,
    seed: int | None = None,
    temperature: float | None = None,
    max_length: int | None = None,
) -> dict:
    """A copy of ``graph`` with the picture, the question and the sampling set.

    The sampling inputs are dotted literals (``sampling_mode.seed``) in the API
    format, so they are patched by name; one the node does not carry is left alone
    rather than invented, since an older node would reject it.
    """
    reason = describe_workflow_ok(graph)
    if reason:
        raise ValueError(reason)
    patched = copy.deepcopy(graph)
    source = find_source_images(patched)[0]
    patched[source["node"]]["inputs"][source["widget"]] = image
    inputs = patched[find_text_node(patched)]["inputs"]
    inputs["prompt"] = instruction
    for key, value in (
        ("sampling_mode.seed", seed),
        ("sampling_mode.temperature", temperature),
        ("max_length", max_length),
    ):
        if value is not None and key in inputs and not isinstance(inputs[key], list):
            inputs[key] = value
    return patched


def describe_image(
    client: ComfyClient,
    graph: dict,
    data: bytes,
    filename: str,
    instruction: str,
    *,
    seed: int | None = None,
    temperature: float | None = None,
    max_length: int | None = None,
    on_node=None,
) -> str:
    """Upload ``data``, run the graph with ``instruction``, return the model's text."""
    name = client.upload_image(data, filename)
    patched = patch_describe(
        graph, image=name, instruction=instruction, seed=seed,
        temperature=temperature, max_length=max_length,
    )
    prompt_id = client.queue(patched)
    entry = client.await_prompt(prompt_id, on_node=on_node)
    texts = collect_text(entry)
    if not texts:
        # Seen with Qwen3-VL on ComfyUI 0.38: with thinking off the node reports success and
        # an empty answer for many questions, so the likely cause is worth naming.
        raise ComfyError(
            "ComfyUI finished but the workflow produced no text; if the Generate Text node has "
            "a thinking option, turn it on (some vision models answer nothing without it)"
        )
    return "\n".join(texts).strip()
