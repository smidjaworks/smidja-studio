"""Read a model's reply back into variations.

Local OpenAI-compatible backends vary in how well they honour "return JSON", so
the parser tries the structured form first and falls back to the label-and-fenced
-block shape the prompt skills emit. Either way the caller gets the same list of
:class:`Variation`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

# A fenced block, optionally preceded by a one-line label. The label is whatever
# sits on the line above the fence that is not itself a fence.
_FENCE = re.compile(r"```[^\n]*\n(?P<body>.*?)```", re.DOTALL)


@dataclass(frozen=True)
class Variation:
    """One finished variation prompt, with its label and the axes it used."""

    index: int
    label: str
    prompt: str
    axes: tuple[str, ...] = field(default=())


def parse_variations(text: str, *, expected: int | None = None) -> list[Variation]:
    """Parse a model reply into variations, JSON first, fenced blocks second.

    ``expected`` is advisory: it is not enforced here so a short or long reply is
    still returned rather than discarded, and the caller decides whether to warn.
    """
    text = text.strip()
    if not text:
        raise ValueError("the model returned an empty reply")

    variations = _from_json(text) or _from_blocks(text)
    if not variations:
        raise ValueError("could not find any variation prompts in the model reply")
    return variations


def _from_json(text: str) -> list[Variation] | None:
    """Pull variations out of a JSON object or array, or None if it isn't JSON."""
    payload = _first_json_value(text)
    if payload is None:
        return None

    if isinstance(payload, dict):
        items = payload.get("variations") or payload.get("prompts")
    elif isinstance(payload, list):
        items = payload
    else:
        return None
    if not isinstance(items, list):
        return None

    variations: list[Variation] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            return None
        prompt = (item.get("prompt") or item.get("text") or "").strip()
        if not prompt:
            continue
        label = (item.get("label") or item.get("name") or f"Variation {index + 1}").strip()
        axes = item.get("axes") or []
        if isinstance(axes, str):
            axes = [axes]
        variations.append(
            Variation(
                index=index,
                label=label,
                prompt=prompt,
                axes=tuple(str(a).strip() for a in axes if str(a).strip()),
            )
        )
    return variations or None


def _first_json_value(text: str):
    """The first top-level JSON object or array in ``text``, or None.

    Local models like to wrap JSON in prose or a ```json fence, so we scan for the
    first ``{`` or ``[`` and match to its balanced close rather than trusting the
    whole string to parse.
    """
    # Match whichever bracket opens first, so a bare array isn't mistaken for its
    # first object (nor an object for a stray bracket inside a string).
    candidates = [(text.find(o), o, c) for o, c in (("{", "}"), ("[", "]"))]
    for start, opener, closer in sorted(c for c in candidates if c[0] != -1):
        depth = 0
        in_string = False
        escape = False
        for pos in range(start, len(text)):
            char = text[pos]
            if in_string:
                if escape:
                    escape = False
                elif char == "\\":
                    escape = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == opener:
                depth += 1
            elif char == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start : pos + 1])
                    except ValueError:
                        break
    return None


def _from_blocks(text: str) -> list[Variation]:
    """Parse the label-then-fenced-block shape the prompt skills emit."""
    variations: list[Variation] = []
    for index, match in enumerate(_FENCE.finditer(text)):
        prompt = match.group("body").strip()
        if not prompt:
            continue
        label = _label_above(text, match.start()) or f"Variation {index + 1}"
        variations.append(Variation(index=index, label=label, prompt=prompt))
    return variations


def _label_above(text: str, fence_start: int) -> str:
    """The nearest non-empty, non-fence line before a fence — its label."""
    for line in reversed(text[:fence_start].splitlines()):
        stripped = line.strip()
        if stripped and not stripped.startswith("```"):
            return stripped
    return ""
