"""A variant of a picture: the prompt that made it, and that prompt varied by the writer.

A variant renders from the picture with its own prompt as the words, changed where it should
differ (assets › a variant…). The picture's own prompt is its render's prompt; the result of an
edit with a pipeline holds only the instruction it was asked with, so its own prompt is the one
of the picture it was edited from (kept on the result as ``edit.prompt``, and walked back to
through ``edit.image`` for a result from before that was kept). A variant's prompt is its own, and
so is the one an edit's pipeline wrote from the change before it was sent (``made_with.written``).

Pure, like ``motion_service``: a completer in, a dict out. What the writer is told is the
``variant.original`` model prompt, under prompt-forge's system prompt for an image model.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal, TypedDict

from prompt_forge import parse_variations, system_prompt
from sprite_workbench.web.errors import Invalid, Missing

from ...model_prompts import Render, forge_parts
from ...services.references import is_ref
from .made_with import written_of

MAX_PROMPT = 4000


class OwnPrompt(TypedDict):
    """A picture's own prompt, and whose it is: its ``own``, the one of the picture it was
    edited from (``source``), or ``none`` when there is no prompt to find."""

    prompt: str
    origin: Literal["own", "source", "none"]


class Drafted(TypedDict):
    label: str
    prompt: str


def _found(text: str, origin: Literal["own", "source"]) -> OwnPrompt:
    return {"prompt": text, "origin": origin if text else "none"}


def own_prompt(image: dict[str, object], held: Callable[[str], dict[str, object]]) -> OwnPrompt:
    """The prompt that made the held render ``image``; ``held`` answers a render by its id and
    raises ``Missing`` for one no longer held."""
    at, seen = image, {str(image.get("id"))}
    while True:
        edit = at.get("edit")
        if not isinstance(edit, dict) or edit.get("variant"):
            return _found(str(at.get("prompt") or ""), "own" if at is image else "source")
        if written := written_of(at):  # its pipeline wrote a whole prompt from the change first
            return _found(written, "own" if at is image else "source")
        if "prompt" in edit:
            return _found(str(edit["prompt"] or ""), "source")
        source = edit.get("image")
        if not isinstance(source, str) or is_ref(source) or source in seen:
            return _found("", "source")
        seen.add(source)
        try:
            at = held(source)
        except Missing:
            return _found("", "source")


def build_messages(*, original: str, prompts: Render) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": system_prompt("qwen", count=1, parts=forge_parts(prompts))},
        {"role": "user", "content": prompts("variant.original", original=original.strip())},
    ]


def write_variant(completer, *, original: str, prompts: Render) -> Drafted:
    """``{label, prompt}``: a variant's prompt drafted from the ``original`` that made a picture."""
    if not original.strip():
        raise Invalid("variant.no_prompt", "there is no prompt to draft a variant from")
    reply = completer.complete(build_messages(original=original, prompts=prompts))
    try:
        written = parse_variations(reply, expected=1)
    except ValueError:
        raise Invalid(
            "variant.no_answer", "the writer's model answered with no prompt; try again"
        ) from None
    return {"label": written[0].label, "prompt": written[0].prompt.strip()}
