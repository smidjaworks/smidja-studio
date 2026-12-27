"""The prompt a pipeline's enhancer writes from a change, read before the render.

An edit's pipeline may have an LLM write the whole prompt from the words typed. Asked here, only
that part of it runs (comfy-batch's ``write_prompt``), on the pictures the edit would send, and the
answer comes back as words to read, to render exactly (``EditBody.written``) or to change first.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, cast

from comfy_batch import ComfyClient, enhancer_graph, write_prompt
from sprite_workbench.web.errors import Invalid

from ...jobs.comfy_turn import node_phase
from ...services.comfy_service import SEED_LIMIT
from ...services.pipeline_takes import load_pipeline
from .edit_slots import check_held, check_slots, slot_sources
from .generate_stage import without_unfilled_references

if TYPE_CHECKING:
    from ...services.comfy_service import StoppableClient
    from ...services.progress import Job
    from .generate_stage import GenerateStage


def writing(
    generate: GenerateStage,
    workflow_path: Path,
    name: str,
    *,
    image: str,
    instruction: str,
    slots: Mapping[str, str] | None,
    max_side: int | None,
) -> Callable[[StoppableClient, Job], dict[str, object]]:
    """The run, for its turn on the render line (``comfy_turn.in_turn``): ``{written}``. What it
    cannot do is refused now, before it is put in line."""
    graph = load_pipeline(workflow_path)
    if enhancer_graph(graph) is None:
        raise Invalid(
            "written.no_enhancer",
            "{name} has no prompt enhancer, so it writes no prompt: your words are sent as typed",
            name=name,
        )
    wanted = generate.sources(workflow_path)
    check_held(generate, image)
    check_slots(generate, slots, wanted)
    sources = slot_sources(slots, wanted, [image])

    def run(client: StoppableClient, job: Job) -> dict[str, object]:
        job.phase("uploading")
        # It answers all a client does, which its own class cannot say.
        comfy = cast("ComfyClient", cast("object", client))
        filled = generate.use_sources(comfy, workflow_path, sources, 1, max_side=max_side)
        asked = without_unfilled_references(graph, filled)
        pictures = {node: str(given["image"]) for node, given in (filled or [{}])[0].items()}
        written = write_prompt(
            comfy,
            asked,
            instruction,
            images=pictures,
            # Another seed each time, so *write it again* is not answered from ComfyUI's cache.
            seed=secrets.randbelow(SEED_LIMIT),
            on_node=node_phase(asked, job),
        )
        return {"written": written}

    return run
