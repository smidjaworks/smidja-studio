"""The improving step of the refine loop: given what a prompt rendered as and what the
user wants, ask the writer's model for a prompt that closes the gap.

The loop itself (render, describe) runs from the page through the routes that already
exist; this is the one new server step. It is pure -- a completer in, a dict out -- so it
is checked with a fake completer. A model that ignores the JSON format still gets a
usable result: its whole reply becomes the proposal, flagged with a note, never guessed at.
"""

from __future__ import annotations

import json
import re

from sprite_workbench.web.errors import Invalid

MAX_TARGET = 2000
MAX_PROMPT = 4000
# What the page can send as "what was seen", the lines to keep and the rules; each becomes
# part of one completion, so each is bounded the way the other services bound theirs.
MAX_SEEN = 16  # renders described
MAX_LINES = 40  # lines per render
MAX_LINE_TEXT = 2000
MAX_KEEP = 20
MAX_KEEP_TEXT = 500
MAX_RULES = 2000

SYSTEM = (
    "You improve prompts for an image generator. You are given the prompt that was used, "
    "what a vision model saw in the images it produced, and what the user actually wants. "
    "Compare them line by line, then rewrite the prompt so the next render is closer to what "
    "the user wants.\n"
    "Rules:\n"
    "- Change only what differs. Keep everything that already matches, and keep every line "
    "listed under KEEP exactly as it is.\n"
    "- Keep the prompt's length and style; do not add commentary, quotes or labels to it.\n"
    "- Respect the RULES the user gave, if any.\n"
    "- If nothing differs, return the prompt unchanged.\n"
    "Answer with one JSON object and nothing else: "
    '{"prompt": "<the new prompt>", "reason": "<one sentence: what differed and what you changed>", '
    '"lines": [{"label": "<a label from what was seen>", "verdict": "matches" or "differs"}]}'
)

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _same(a: str, b: str) -> bool:
    return " ".join(a.lower().split()) == " ".join(b.lower().split())


def _object(text: str) -> dict | None:
    """The JSON object in a reply, if there is one, allowing a code fence or a lead-in."""
    text = _FENCE.sub("", text.strip())
    for candidate in (text, text[text.find("{") : text.rfind("}") + 1] if "{" in text else ""):
        if not candidate:
            continue
        try:
            loaded = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(loaded, dict):
            return loaded
    return None


def _check_lines(lines, name: str) -> None:
    """Each of ``lines`` is a ``{label, text}`` of sensible size, else a ValueError naming ``name``."""
    if not isinstance(lines, list) or len(lines) > MAX_LINES:
        raise Invalid(
            "refine.lines_too_many",
            "{field} must be a list of at most {max} lines",
            field=name,
            max=MAX_LINES,
        )
    for line in lines:
        if not (
            isinstance(line, dict)
            and isinstance(line.get("label"), str)
            and isinstance(line.get("text"), str)
        ):
            raise Invalid(
                "refine.line_malformed",
                "every line of {field} needs a label and a text",
                field=name,
            )
        if len(line["label"]) > 60 or len(line["text"]) > MAX_LINE_TEXT:
            raise Invalid("refine.line_too_long", "a line of {field} is too long", field=name)


def _seen_block(seen: list[list[dict]]) -> str:
    blocks = []
    for at, items in enumerate(seen, start=1):
        lines = "\n".join(f"{i['label']}: {i['text']}" for i in items) or "(nothing)"
        blocks.append(f"image {at}:\n{lines}")
    return "\n\n".join(blocks)


def build_messages(
    *,
    target: str,
    prompt: str,
    seen: list[list[dict]],
    keep: list[str],
    rules: str = "",
    reference: list[dict] | None = None,
) -> list[dict[str, str]]:
    parts = [f"WANTED:\n{target.strip()}"]
    if reference:
        parts.append(
            "WANTED, as a picture the user chose, described by the vision model:\n"
            + "\n".join(f"{i['label']}: {i['text']}" for i in reference)
        )
    parts.append(f"PROMPT USED:\n{prompt.strip()}")
    parts.append(f"WHAT THE VISION MODEL SAW IN THE RENDERS:\n{_seen_block(seen)}")
    if keep:
        parts.append("KEEP (already right, do not change):\n" + "\n".join(f"- {k}" for k in keep))
    if rules.strip():
        parts.append(f"RULES (apply to every prompt):\n{rules.strip()}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n\n".join(parts)}]


def improve(
    completer,
    *,
    target: str,
    prompt: str,
    seen: list[list[dict]],
    keep: list[str] | None = None,
    rules: str = "",
    reference: list[dict] | None = None,
) -> dict:
    """``{prompt, reason, lines, unchanged, note}``: the proposed prompt and why.

    ``seen`` is one list of ``{label, text}`` per render. ``lines`` carries a
    ``matches``/``differs`` verdict per label so the page can show where the gap is.
    """
    if not target.strip() and not reference:
        raise Invalid("refine.no_target", "say what you want, or choose a picture to match")
    if len(target) > MAX_TARGET:
        raise Invalid(
            "refine.target_too_long", "the target is longer than {max} characters", max=MAX_TARGET
        )
    if not prompt.strip():
        raise Invalid("refine.no_prompt", "there is no prompt to improve")
    if len(prompt) > MAX_PROMPT:
        raise Invalid(
            "prompt.too_long", "the prompt is longer than {max} characters", max=MAX_PROMPT
        )
    if not isinstance(seen, list) or len(seen) > MAX_SEEN:
        raise Invalid(
            "refine.seen_too_many",
            "seen must be a list of at most {max} described renders",
            max=MAX_SEEN,
        )
    for group in seen:
        _check_lines(group, "seen")
    if not any(seen):
        raise Invalid(
            "refine.nothing_described",
            "the renders were described with nothing to compare; describe them again",
        )
    if reference is not None:
        _check_lines(reference, "reference")
    if len(keep or []) > MAX_KEEP or any(len(k) > MAX_KEEP_TEXT for k in keep or []):
        raise Invalid(
            "refine.keep_too_long",
            "keep takes at most {max} lines of {max_text} characters",
            max=MAX_KEEP,
            max_text=MAX_KEEP_TEXT,
        )
    if len(rules) > MAX_RULES:
        raise Invalid(
            "prompt.rules_too_long", "the rules are longer than {max} characters", max=MAX_RULES
        )

    reply = completer.complete(
        build_messages(
            target=target,
            prompt=prompt,
            seen=seen,
            keep=keep or [],
            rules=rules,
            reference=reference,
        )
    )
    loaded = _object(reply)
    note = ""
    if loaded and isinstance(loaded.get("prompt"), str) and loaded["prompt"].strip():
        proposed = " ".join(loaded["prompt"].split())
        reason = str(loaded.get("reason") or "").strip()
        lines = [
            {
                "label": str(x["label"]),
                "verdict": "differs" if x.get("verdict") == "differs" else "matches",
            }
            for x in loaded.get("lines") or []
            if isinstance(x, dict) and x.get("label")
        ]
    else:
        # Say so rather than pretend the format was followed; the page shows the note.
        proposed = " ".join(reply.split())
        reason, lines = "", []
        note = "the model did not answer in the requested format, so its whole reply is shown as the proposal"
        if not proposed:
            raise Invalid(
                "writer.empty_answer", "the writer's model answered with nothing; try again"
            )
    return {
        "prompt": proposed,
        "reason": reason,
        "lines": lines,
        "unchanged": _same(proposed, prompt),
        "note": note,
    }
