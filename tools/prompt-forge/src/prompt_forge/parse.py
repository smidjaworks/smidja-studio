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
    # The words to sing, for a song target (the prompt is then its caption).
    lyrics: str | None = None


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


_ITEMS_KEY = re.compile(r'"(?:variations|prompts)"\s*:\s*\[')
_PARTIAL_FIELD = re.compile(r'"(label|prompt|caption|lyrics)"\s*:\s*"((?:[^"\\]|\\.)*)')


def parse_partial(text: str) -> tuple[list[Variation], dict | None]:
    """The variations finished so far in a JSON reply that is still arriving.

    Returns the complete ones, plus ``{"label", "prompt"}`` for the one being
    written (whatever of each has arrived), or None between objects. A streamed
    reply is cut off mid-string, so :func:`parse_variations` can't read it; this
    walks the array and parses each object as soon as its brace closes. Replies
    that aren't JSON (the fenced-block fallback) yield nothing until the end.
    """
    match = _ITEMS_KEY.search(text)
    if match:
        pos = match.end()
    elif text.lstrip().startswith("["):
        pos = text.index("[") + 1
    else:
        return [], None

    variations: list[Variation] = []
    while pos < len(text):
        char = text[pos]
        if char == "]":
            break
        if char != "{":
            pos += 1
            continue
        end = _object_end(text, pos)
        if end is None:
            return variations, _partial_fields(text[pos:])
        try:
            item = json.loads(text[pos : end + 1])
        except ValueError:
            item = None
        if isinstance(item, dict):
            variation = _variation(len(variations), item)
            if variation is not None:
                variations.append(variation)
        pos = end + 1
    return variations, None


def _object_end(text: str, start: int) -> int | None:
    """Index of the ``}`` closing the object that opens at ``start``, if it has arrived."""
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
        elif char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return pos
    return None


def _partial_fields(fragment: str) -> dict:
    found = {}
    for key, value in _PARTIAL_FIELD.findall(fragment):
        try:
            # json.loads would reject the unterminated string, so close it first.
            found[key] = json.loads(f'"{value}"')
        except ValueError:
            found[key] = value  # cut inside an escape; show it raw until it completes
    partial = {
        "label": found.get("label", ""),
        "prompt": found.get("prompt") or found.get("caption", ""),
    }
    if "lyrics" in found:
        partial["lyrics"] = found["lyrics"]
    return partial


def _variation(index: int, item: dict) -> Variation | None:
    prompt = (item.get("prompt") or item.get("text") or item.get("caption") or "").strip()
    if not prompt:
        return None
    label = (item.get("label") or item.get("name") or f"Variation {index + 1}").strip()
    axes = item.get("axes") or []
    if isinstance(axes, str):
        axes = [axes]
    lyrics = item.get("lyrics")
    return Variation(
        index=index,
        label=label,
        prompt=prompt,
        axes=tuple(str(a).strip() for a in axes if str(a).strip()),
        lyrics=lyrics.strip() if isinstance(lyrics, str) else None,
    )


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
        variation = _variation(index, item)
        if variation is not None:
            variations.append(variation)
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
        end = _closing_index(text, start, opener, closer)
        if end is None:
            continue
        try:
            return json.loads(text[start : end + 1])
        except ValueError:
            continue
    return None


def _closing_index(text: str, start: int, opener: str, closer: str) -> int | None:
    """Where the bracket opened at ``start`` closes, skipping strings; None if it never does."""
    depth = 0
    pos = start
    while pos < len(text):
        char = text[pos]
        if char == '"':
            pos = _string_end(text, pos)
        elif char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return pos
        pos += 1
    return None


def _string_end(text: str, quote: int) -> int:
    """The position of the quote that closes the string opened at ``quote``."""
    pos = quote + 1
    while pos < len(text) and text[pos] != '"':
        pos += 2 if text[pos] == "\\" else 1
    return pos


def _from_blocks(text: str) -> list[Variation]:
    """Parse the label-then-fenced-block shape the prompt skills emit.

    The music skill writes a song as two blocks, ``Caption`` then ``Lyrics``: a block
    labelled ``Lyrics`` belongs to the song above it rather than being one of its own.
    """
    variations: list[Variation] = []
    for match in _FENCE.finditer(text):
        body = match.group("body").strip()
        if not body:
            continue
        label = _label_above(text, match.start())
        if label.lower() == "lyrics" and variations and variations[-1].lyrics is None:
            last = variations[-1]
            variations[-1] = Variation(last.index, last.label, last.prompt, last.axes, body)
            continue
        if label.lower() == "caption":
            # A pair's own label ("Variant A — acoustic take") is the line above "Caption".
            label = _line_above(text, text.rfind(label, 0, match.start()))
        index = len(variations)
        variations.append(
            Variation(index=index, label=label or f"Variation {index + 1}", prompt=body)
        )
    return variations


def _line_above(text: str, pos: int) -> str:
    """The nearest non-empty line before ``pos``, or "" when it closes a fence."""
    for line in reversed(text[:pos].splitlines()):
        if line.strip():
            return "" if line.strip().startswith("```") else line.strip()
    return ""


def _label_above(text: str, fence_start: int) -> str:
    """The nearest non-empty line before a fence — its label — or "" when that line
    closes the block before, whose body is no label."""
    return _line_above(text, fence_start)
