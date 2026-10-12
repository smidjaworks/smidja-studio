"""Whether the frames of a set show the same character: the odd ones out, and why.

Each frame has been described by the vision model (the describe pipeline, one
``{label, text}`` list per frame); the writer's model reads the descriptions side by side
and names the frames that do not look like the rest. Pose and expression are allowed to
change -- that is what an animation's frames do -- so only what makes the character who
it is counts: face, hair, outfit, accessories, palette, proportions and style.

Pure, like the refine step: a completer in, a dict out, checked with a fake completer. A
reply that is not the JSON asked for is refused rather than guessed at, since an odd frame
named wrongly would be unpicked for nothing.
"""

from __future__ import annotations

from .refine_service import MAX_LINES, MAX_LINE_TEXT, _object

MIN_FRAMES = 3
MAX_FRAMES = 32
MAX_REASON = 300

SYSTEM = (
    "You check that the frames of a sprite animation show the same character. You are given "
    "a vision model's description of each frame. Poses, expressions and small movements are "
    "expected to change between frames; what must not change is who the character is: face, "
    "hair, outfit, accessories, colour palette, proportions and drawing style.\n"
    "Name the frames that do not look like the same character as most of the others, and say "
    "in a few words what is different about each. A frame that differs only in pose or "
    "expression is not odd. If they all agree, name none.\n"
    "Answer with one JSON object and nothing else: "
    '{"odd": [{"frame": <the frame number>, "reason": "<what differs, in a few words>"}], '
    '"agree": "<what the other frames agree on, in a few words>"}'
)


def build_messages(frames: list[list[dict]]) -> list[dict[str, str]]:
    blocks = []
    for at, items in enumerate(frames, start=1):
        lines = "\n".join(f"{i['label']}: {i['text']}" for i in items) or "(nothing)"
        blocks.append(f"frame {at}:\n{lines}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n\n".join(blocks)}]


def compare(completer, frames: list[list[dict]]) -> dict:
    """``{odd: [{frame, reason}], agree}``, with ``frame`` counted from 0 in ``frames``' order.

    A frame named twice is kept once, and one the model made up (out of range) is dropped.
    """
    if not isinstance(frames, list) or not MIN_FRAMES <= len(frames) <= MAX_FRAMES:
        raise ValueError(f"check between {MIN_FRAMES} and {MAX_FRAMES} frames at a time")
    for items in frames:
        if not isinstance(items, list) or len(items) > MAX_LINES:
            raise ValueError(f"each frame's description must be a list of at most {MAX_LINES} lines")
        for line in items:
            if not (isinstance(line, dict) and isinstance(line.get("label"), str) and isinstance(line.get("text"), str)):
                raise ValueError("every line of a description needs a label and a text")
            if len(line["text"]) > MAX_LINE_TEXT:
                raise ValueError("a line of a description is too long")
    if not any(frames):
        raise ValueError("the frames were described with nothing to compare; describe them again")

    reply = completer.complete(build_messages(frames))
    loaded = _object(reply)
    if not loaded or not isinstance(loaded.get("odd"), list):
        raise ValueError("the writer's model did not answer in the requested format; try again")
    odd: list[dict] = []
    for entry in loaded["odd"]:
        if not isinstance(entry, dict):
            continue
        number = entry.get("frame")
        if isinstance(number, str) and number.strip().isdigit():
            number = int(number.strip())
        if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= len(frames):
            continue
        if any(o["frame"] == number - 1 for o in odd):
            continue
        reason = " ".join(str(entry.get("reason") or "").split())[:MAX_REASON]
        odd.append({"frame": number - 1, "reason": reason})
    # Most of the frames must be the "rest" the odd ones are measured against.
    if len(odd) * 2 > len(frames):
        raise ValueError("the model found most frames odd, so there is no common look to compare with; "
                         "check fewer, more alike frames")
    agree = " ".join(str(loaded.get("agree") or "").split())[:MAX_REASON]
    return {"odd": sorted(odd, key=lambda o: o["frame"]), "agree": agree}
