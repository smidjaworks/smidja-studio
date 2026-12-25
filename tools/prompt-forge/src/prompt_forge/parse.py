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


# What a reasoning model thinks aloud before its reply. It can hold drafts and brackets of its
# own, so it is never read; one with no end yet is all there is so far.
_THOUGHTS = re.compile(r"\A\s*<think>.*?(?:</think>|\Z)", re.DOTALL)

# A model writes a raw newline inside a string now and then (a song's lyrics), which strict
# JSON refuses.
_DECODER = json.JSONDecoder(strict=False)


@dataclass(frozen=True)
class Variation:
    """One finished variation prompt, with its label and the axes it used."""

    index: int
    label: str
    prompt: str
    axes: tuple[str, ...] = field(default=())
    # The words to sing, for a song target (the prompt is then its caption).
    lyrics: str | None = None


def parse_variations(text: str) -> list[Variation]:
    """Parse a model reply into variations, JSON first, fenced blocks second.

    JSON that does not decode as a whole (a stray bracket before it, a trailing comma, a reply
    cut at the token limit) is read object by object, as :func:`parse_partial` does, so what a
    caller was shown while it arrived is what it is given at the end. How many were asked for is
    not asked here: a short or long reply is returned rather than discarded.
    """
    text = text.strip()
    if not text:
        raise ValueError("the model returned an empty reply")

    text = _THOUGHTS.sub("", text)
    variations = _from_json(text) or parse_partial(text)[0] or _from_blocks(text)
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
    variations, writing, _ = _walk(text)
    return variations, writing


def was_cut(text: str) -> bool:
    """Whether a JSON reply that is over ended before its list of variations did: a model that
    reached its token limit stops like that, with no error."""
    return not _walk(text)[2]


def _walk(text: str) -> tuple[list[Variation], dict | None, bool]:
    """The list read object by object: those finished, the one being written, and whether the
    list closed (a reply with no list has none to leave open)."""
    text = _THOUGHTS.sub("", text)
    match = _ITEMS_KEY.search(text)
    if match:
        pos = match.end()
    elif text.lstrip().startswith("["):
        pos = text.index("[") + 1
    else:
        return [], None, True

    variations: list[Variation] = []
    while pos < len(text):
        char = text[pos]
        if char == "]":
            return variations, None, True
        if char != "{":
            pos += 1
            continue
        end = _object_end(text, pos)
        if end is None:
            return variations, _partial_fields(text[pos:]), False
        try:
            item = _DECODER.decode(text[pos : end + 1])
        except ValueError:
            item = None
        if isinstance(item, dict):
            variation = _variation(len(variations), item)
            if variation is not None:
                variations.append(variation)
        pos = end + 1
    return variations, None, False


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
            # The decoder would reject the unterminated string, so close it first.
            found[key] = _DECODER.decode(f'"{value}"')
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
    """``item`` as a variation, or None when its prompt is missing or no string."""
    prompt = item.get("prompt") or item.get("text") or item.get("caption")
    if not isinstance(prompt, str) or not prompt.strip():
        return None
    label = str(item.get("label") or item.get("name") or f"Variation {index + 1}").strip()
    axes = item.get("axes") or []
    if not isinstance(axes, list):
        axes = [axes]
    lyrics = item.get("lyrics")
    return Variation(
        index=index,
        label=label,
        prompt=prompt.strip(),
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


def _first_json_value(text: str) -> object:
    """The first top-level JSON object or array in ``text``, or None.

    Local models like to wrap JSON in prose or a ```json fence, so we decode from
    the first ``{`` or ``[`` and ignore whatever follows rather than trusting the
    whole string to parse.
    """
    # Try whichever bracket opens first, so a bare array isn't mistaken for its
    # first object (nor an object for a stray bracket inside a string).
    for start in sorted(pos for pos in (text.find("{"), text.find("[")) if pos != -1):
        try:
            return _DECODER.raw_decode(text, start)[0]
        except ValueError:
            continue
    return None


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
