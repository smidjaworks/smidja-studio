"""Clip prompts written from the picture a clip starts from.

A picture-to-video pipeline renders a clip whose first frame is a picture already made,
so the clip's prompt has to describe that picture, or the model is told one thing and shown
another. The picture's own prompt is the best account of it there is; the writer is asked
to keep everything it says and add what moves, the camera and the sound, in MiniMax H3's
structured form (prompt-forge's ``h3`` contract). One picture, one call, one prompt.

Pure, like ``refine_service``: a completer in, a dict out, checked with a fake completer.
"""

from __future__ import annotations

from prompt_forge import parse_variations, system_prompt
from sprite_workbench.web.errors import Invalid

MAX_STILL = 4000
MAX_NOTE = 2000
MAX_RULES = 2000


def build_messages(*, still_prompt: str, note: str = "", rules: str = "") -> list[dict[str, str]]:
    lines = [
        "This clip is image-to-video: its first frame is a finished still picture, made from "
        "the image prompt below. Write the prompt for the clip that starts from that picture.",
        "Keep the subject, outfit, palette, art style and framing the image prompt describes, "
        "word for word where you can; the clip must open on exactly that picture. Add what moves, "
        "how the camera moves and what is heard.",
        "",
        "Image prompt of the still:",
        "",
        still_prompt.strip(),
    ]
    if note.strip():
        lines += [
            "",
            "What should happen in the clip (from the user; it wins over your own ideas):",
            "",
            note.strip(),
        ]
    if rules.strip():
        lines += [
            "",
            "Rules from the user. Follow them; if a rule excludes something, leave it out "
            'entirely rather than writing it as a negation (not "no wings").',
            "",
            rules.strip(),
        ]
    lines += ["", "Produce exactly 1 variation prompt."]
    return [
        {"role": "system", "content": system_prompt("h3", count=1)},
        {"role": "user", "content": "\n".join(lines)},
    ]


def write_motion(completer, *, still_prompt: str, note: str = "", rules: str = "") -> dict:
    """``{label, prompt}``: the clip prompt for a picture made from ``still_prompt``."""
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
    reply = completer.complete(build_messages(still_prompt=still_prompt, note=note, rules=rules))
    try:
        written = parse_variations(reply, expected=1)
    except ValueError:
        raise Invalid(
            "motion.no_answer", "the writer's model answered with no prompt; try again"
        ) from None
    first = written[0]
    return {"label": first.label, "prompt": first.prompt.strip()}
