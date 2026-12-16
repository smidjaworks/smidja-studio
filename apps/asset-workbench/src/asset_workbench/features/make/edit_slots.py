"""What each Load Image node of an edit's pipeline gets (``EditBody.slots``), checked and resolved.

An edit and the prompt written for it before it renders (``written_prompt.py``) hand the pipeline
the same pictures, so both read the slots here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from sprite_workbench.web.errors import Invalid

if TYPE_CHECKING:
    from .generate_stage import GenerateStage

# What a node can get besides another picture: the picture being edited, or nothing (a reference
# taken out of the graph).
SLOT_PICTURE = "picture"
SLOT_NOTHING = "none"


def check_held(generate: GenerateStage, image_id: str) -> None:
    """Refused when ``image_id`` is no picture held in this project."""
    try:
        generate.source_file(image_id)
    except (KeyError, ValueError):
        raise Invalid(
            "render.not_held", "{id} is not a picture held in this project", id=image_id
        ) from None


def check_slots(
    generate: GenerateStage,
    slots: Mapping[str, str] | None,
    wanted: Sequence[Mapping[str, object]],
) -> None:
    """Every node ``slots`` names is a Load Image of the workflow (``wanted``), only a reference
    is left with nothing, and another picture is one held in this project."""
    if not slots:
        return
    nodes = {str(w["node"]): w for w in wanted}
    unknown = sorted(set(slots) - set(nodes))
    if unknown:
        raise Invalid(
            "generate.unknown_source_node",
            "the workflow has no source image node {nodes}",
            nodes=", ".join(unknown),
        )
    for node, pick in slots.items():
        if pick == SLOT_NOTHING and nodes[node].get("role") != "reference":
            raise Invalid(
                "render.slot_needed",
                "{label} is the picture the workflow works on; it cannot be left empty",
                label=nodes[node]["label"],
            )
        if pick not in (SLOT_PICTURE, SLOT_NOTHING):
            check_held(generate, pick)


def slot_sources(
    slots: Mapping[str, str] | None,
    wanted: Sequence[Mapping[str, object]],
    pictures: Sequence[str],
) -> dict[str, list[str]]:
    """What each Load Image node takes, one per picture edited (as ``use_sources`` reads it):
    the picture itself, another picture for every one, or nothing (the node is left out, and the
    render takes it out of the graph). Without ``slots`` every node takes the picture."""
    sources: dict[str, list[str]] = {}
    for source in wanted:
        node = str(source["node"])
        if slots is None:
            pick = SLOT_PICTURE
        else:
            unnamed = SLOT_NOTHING if source.get("role") == "reference" else SLOT_PICTURE
            pick = slots.get(node, unnamed)
        if pick == SLOT_PICTURE:
            sources[node] = list(pictures)
        elif pick != SLOT_NOTHING:
            sources[node] = [pick] * len(pictures)
    return sources
