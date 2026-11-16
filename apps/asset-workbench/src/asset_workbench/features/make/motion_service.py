"""Clip prompts written from the picture a clip starts from.

A picture-to-video pipeline renders a clip whose first frame is a picture already made,
so the clip's prompt has to describe that picture, or the model is told one thing and shown
another. The picture's own prompt is the best account of it there is; the writer is asked
to keep everything it says and add what moves, the camera and the sound, in MiniMax H3's
structured form (prompt-forge's ``h3`` contract). One picture, one call, one prompt. What the
clip must keep (make moves' ticks: a fixed camera, in place...) is said to the writer too, so H3's
own structure states it, rather than being tacked on after.

Pure, like ``refine_service``: a completer in, a dict out, checked with a fake completer. What
the writer is told is the ``motion.*`` model prompts (``model_prompts/motion/``), and prompt-forge's
system prompt with the ``forge.*`` ones as its parts.
"""

from __future__ import annotations

from collections.abc import Sequence

from prompt_forge import parse_variations, system_prompt
from sprite_workbench.web.errors import Invalid

from ...model_prompts import Render, forge_parts

MAX_STILL = 4000
MAX_NOTE = 2000
MAX_RULES = 2000
MAX_KEEPS = 8
MAX_KEEP = 300


def build_messages(
    *,
    still_prompt: str,
    note: str = "",
    rules: str = "",
    keeps: Sequence[str] = (),
    prompts: Render,
) -> list[dict[str, str]]:
    parts = [prompts("motion.still", still=still_prompt.strip())]
    if note.strip():
        parts.append(prompts("motion.note", note=note.strip()))
    kept = [keep.strip() for keep in keeps if keep.strip()]
    if kept:
        parts.append(prompts("motion.keeps", keeps="\n".join(f"- {keep}" for keep in kept)))
    if rules.strip():
        parts.append(prompts("motion.rules", rules=rules.strip()))
    parts.append(prompts("motion.count"))
    return [
        {"role": "system", "content": system_prompt("h3", count=1, parts=forge_parts(prompts))},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def write_motion(
    completer,
    *,
    still_prompt: str,
    note: str = "",
    rules: str = "",
    keeps: Sequence[str] = (),
    prompts: Render,
) -> dict:
    """``{label, prompt}``: the clip prompt for a picture made from ``still_prompt``.

    ``keeps`` are what the clip must keep (one phrase each), said inside the prompt it writes.
    ``prompts`` renders the model prompts (``motion.*``, and ``forge.*`` for the system prompt).
    """
    if not still_prompt.strip():
        raise Invalid("motion.no_prompt", "the picture has no prompt to start from")
    if len(still_prompt) > MAX_STILL:
        raise Invalid(
            "motion.prompt_too_long",
            "the picture's prompt is longer than {max} characters",
            max=MAX_STILL,
        )
    if len(note) > MAX_NOTE:
        raise Invalid(
            "motion.note_too_long", "what moves is longer than {max} characters", max=MAX_NOTE
        )
    if len(rules) > MAX_RULES:
        raise Invalid(
            "motion.rules_too_long", "the rules are longer than {max} characters", max=MAX_RULES
        )
    reply = completer.complete(
        build_messages(
            still_prompt=still_prompt, note=note, rules=rules, keeps=keeps, prompts=prompts
        )
    )
    try:
        written = parse_variations(reply, expected=1)
    except ValueError:
        raise Invalid(
            "motion.no_answer", "the writer's model answered with no prompt; try again"
        ) from None
    first = written[0]
    return {"label": first.label, "prompt": first.prompt.strip()}
