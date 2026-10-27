"""Whether pictures show the same character: the odd ones out (``compare``), or the
pictures sorted into groups that each show one character (``group_looks``).

Each picture is described by the vision model (the describe pipeline, one ``{label,
text}`` list per picture, see ``describe_each``); the writer's model reads the
descriptions side by side. Pose and expression are allowed to change -- that is what an
animation's frames do -- so only what makes the character who it is counts: face, hair,
outfit, accessories, palette, proportions and style. The pictures are a frame set's
frames (the pick page) or held renders (the build hand-off sheet, the gallery's looks).

``compare`` and ``group_looks`` are pure, like the refine step: a completer in, a dict
out, checked with a fake completer. A reply that is not the JSON asked for is refused
rather than guessed at, since a picture named wrongly would be unpicked for nothing.
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from .llm_reply import reply_object
from .refine_service import MAX_LINE_TEXT, MAX_LINES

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


# What each picture is asked: the lines a character is told apart by, one per line.
LIKENESS_QUESTION = (
    "Describe the character in this image so that someone could tell it apart from a similar one. "
    "Cover, as separate lines where they apply: face, hair, outfit, accessories, palette, proportions and style."
)

GROUPS_SYSTEM = (
    "You sort pictures of game characters into groups, each group showing one character. You are "
    "given a vision model's description of each picture. Poses, expressions and small movements do "
    "not make a different character; what does is face, hair, outfit, accessories, colour palette, "
    "proportions and drawing style.\n"
    "Every picture belongs to exactly one group; a picture unlike any other is a group of its own. "
    "Answer with one JSON object and nothing else: "
    '{"groups": [{"pictures": [<the picture numbers>], "summary": "<what the pictures in this group '
    'share, in a few words>"}]}'
)
UNPLACED = "not placed by the model"


def describe_each(
    describe,
    client,
    graph: dict,
    pictures: list,
    job,
    noun: str = "frame",
    cache: dict | None = None,
) -> list[list[dict]] | None:
    """Describe each picture with the describe pipeline, for ``compare`` or ``group_looks``.

    ``pictures`` is ``[(key, load)]``: ``load()`` gives ``(bytes, suffix)``, and a ``key``
    other than None is looked up in, and saved to, ``cache`` -- describing is a ComfyUI run
    per picture, so a render checked twice is described once. ``job`` is told the phase and
    the count, and asked between pictures whether to stop; a stop answers None.
    """
    described: list[list[dict]] = []
    total = len(pictures)
    for done, (key, load) in enumerate(pictures):
        if job.should_stop():
            return None
        job.counts(done, total)
        if cache is not None and key is not None and key in cache:
            described.append(cache[key])
            continue
        job.phase(f"describing {noun} {done + 1} of {total}")
        data, suffix = load()
        result = describe.describe(
            client,
            graph,
            data,
            f"asset-workbench-likeness{suffix or '.png'}",
            LIKENESS_QUESTION,
            shape="labelled",
            detail="normal",
            temperature=0.2,
        )
        items = [{"label": i["label"], "text": i["text"]} for i in result["items"]]
        if cache is not None and key is not None:
            cache[key] = items
        described.append(items)
    job.counts(total, total)
    return described


def _check_described(frames: list[list[dict]], minimum: int = MIN_FRAMES) -> None:
    if not isinstance(frames, list) or not minimum <= len(frames) <= MAX_FRAMES:
        raise Invalid(
            "likeness.count",
            "check between {low} and {high} pictures at a time",
            low=minimum,
            high=MAX_FRAMES,
        )
    for items in frames:
        if not isinstance(items, list) or len(items) > MAX_LINES:
            raise Invalid(
                "likeness.lines_too_many",
                "each picture's description must be a list of at most {max} lines",
                max=MAX_LINES,
            )
        for line in items:
            if not (
                isinstance(line, dict)
                and isinstance(line.get("label"), str)
                and isinstance(line.get("text"), str)
            ):
                raise Invalid(
                    "likeness.line_malformed",
                    "every line of a description needs a label and a text",
                )
            if len(line["text"]) > MAX_LINE_TEXT:
                raise Invalid("likeness.line_too_long", "a line of a description is too long")
    if not any(frames):
        raise Invalid(
            "likeness.nothing_described",
            "the pictures were described with nothing to compare; describe them again",
        )


def _number(value, count: int) -> int | None:
    """A picture number the model gave, counted from 0, or None when it is not one of them."""
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= count:
        return None
    return value - 1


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
    _check_described(frames)

    reply = completer.complete(build_messages(frames))
    loaded = reply_object(reply)
    if not loaded or not isinstance(loaded.get("odd"), list):
        raise Invalid(
            "writer.bad_format",
            "the writer's model did not answer in the requested format; try again",
        )
    odd: list[dict] = []
    for entry in loaded["odd"]:
        if not isinstance(entry, dict):
            continue
        at = _number(entry.get("frame"), len(frames))
        if at is None or any(o["frame"] == at for o in odd):
            continue
        reason = " ".join(str(entry.get("reason") or "").split())[:MAX_REASON]
        odd.append({"frame": at, "reason": reason})
    # Most of the frames must be the "rest" the odd ones are measured against.
    if len(odd) * 2 > len(frames):
        raise Invalid(
            "likeness.mostly_odd",
            "the model found most frames odd, so there is no common look to compare with; "
            "check fewer, more alike frames",
        )
    agree = " ".join(str(loaded.get("agree") or "").split())[:MAX_REASON]
    return {"odd": sorted(odd, key=lambda o: o["frame"]), "agree": agree}


def build_group_messages(pictures: list[list[dict]]) -> list[dict[str, str]]:
    blocks = []
    for at, items in enumerate(pictures, start=1):
        lines = "\n".join(f"{i['label']}: {i['text']}" for i in items) or "(nothing)"
        blocks.append(f"picture {at}:\n{lines}")
    return [
        {"role": "system", "content": GROUPS_SYSTEM},
        {"role": "user", "content": "\n\n".join(blocks)},
    ]


def group_looks(completer, pictures: list[list[dict]]) -> list[dict]:
    """``[{pictures: [i...], summary}]``, each a group showing one character, with ``i``
    counted from 0 in ``pictures``' order and the largest group first.

    A picture named in two groups stays in the first; a number the model made up is
    dropped; pictures it left out of every group are put together last, as "not placed by
    the model", so nothing silently disappears from the view.
    """
    _check_described(pictures)
    loaded = reply_object(completer.complete(build_group_messages(pictures)))
    if not loaded or not isinstance(loaded.get("groups"), list):
        raise Invalid(
            "writer.bad_format",
            "the writer's model did not answer in the requested format; try again",
        )
    placed: set[int] = set()
    groups: list[dict] = []
    for entry in loaded["groups"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("pictures"), list):
            continue
        members = []
        for value in entry["pictures"]:
            at = _number(value, len(pictures))
            if at is not None and at not in placed:
                placed.add(at)
                members.append(at)
        if members:
            summary = " ".join(str(entry.get("summary") or "").split())[:MAX_REASON]
            groups.append({"pictures": sorted(members), "summary": summary})
    if not groups:
        raise Invalid(
            "looks.writer_grouped_none", "the writer's model put no picture in any group; try again"
        )
    groups.sort(key=lambda g: (-len(g["pictures"]), g["pictures"][0]))
    left = [at for at in range(len(pictures)) if at not in placed]
    if left:
        groups.append({"pictures": left, "summary": UNPLACED})
    return groups


ADD_SYSTEM = (
    "You file new pictures of game characters under the looks already sorted. Each look is one "
    "character, given as a number, a short summary and, where there is one, the vision model's "
    "description of a picture already in it. You are then given a vision model's description of each "
    "new picture. Poses, expressions and small movements do not make a different character; what does "
    "is face, hair, outfit, accessories, colour palette, proportions and drawing style.\n"
    "Put each new picture under the look it shows. Pictures that show a character none of the looks "
    'show go together in a group with "look": null and a short summary of what they share. '
    "Answer with one JSON object and nothing else: "
    '{"groups": [{"look": <the look number, or null for a new character>, "pictures": [<the new picture '
    'numbers>], "summary": "<for a new character: what its pictures share, in a few words>"}]}'
)


def build_add_messages(known: list[dict], pictures: list[list[dict]]) -> list[dict[str, str]]:
    looks = []
    for at, look in enumerate(known, start=1):
        lines = "\n".join(f"{i['label']}: {i['text']}" for i in look.get("sample") or [])
        looks.append(
            f"look {at}: {look['summary'] or '(no summary)'}" + (f"\n{lines}" if lines else "")
        )
    blocks = []
    for at, items in enumerate(pictures, start=1):
        lines = "\n".join(f"{i['label']}: {i['text']}" for i in items) or "(nothing)"
        blocks.append(f"new picture {at}:\n{lines}")
    text = "The looks:\n\n" + "\n\n".join(looks) + "\n\nThe new pictures:\n\n" + "\n\n".join(blocks)
    return [{"role": "system", "content": ADD_SYSTEM}, {"role": "user", "content": text}]


def add_to_looks(completer, known: list[dict], pictures: list[list[dict]]) -> dict:
    """File new ``pictures`` under the ``known`` looks (``[{summary, sample}]``, ``sample`` being
    one picture's description lines or nothing), without regrouping the ones already filed.

    ``{into: {look: [i...]}, new: [{pictures: [i...], summary}], left: [i...]}``, the indices
    counted from 0 (looks in ``known``'s order, pictures in ``pictures``'). A picture named twice
    stays in the first place; a look or picture number the model made up is dropped; pictures it
    placed nowhere are ``left``, for the caller to keep in view.
    """
    _check_described(pictures, minimum=1)
    if not known:
        raise Invalid("looks.none_yet", "there are no looks to add to; group the renders first")
    loaded = reply_object(completer.complete(build_add_messages(known, pictures)))
    if not loaded or not isinstance(loaded.get("groups"), list):
        raise Invalid(
            "writer.bad_format",
            "the writer's model did not answer in the requested format; try again",
        )
    placed: set[int] = set()
    into: dict[int, list[int]] = {}
    new: list[dict] = []
    for entry in loaded["groups"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("pictures"), list):
            continue
        look = None
        if entry.get("look") is not None:
            look = _number(entry["look"], len(known))
            if look is None:
                continue  # a look that does not exist: its pictures are left, not guessed at
        members = []
        for value in entry["pictures"]:
            at = _number(value, len(pictures))
            if at is not None and at not in placed:
                placed.add(at)
                members.append(at)
        if not members:
            continue
        if look is not None:
            into.setdefault(look, []).extend(members)
        else:
            summary = " ".join(str(entry.get("summary") or "").split())[:MAX_REASON]
            new.append({"pictures": sorted(members), "summary": summary})
    if not placed:
        raise Invalid(
            "looks.writer_placed_none", "the writer's model put no picture in any look; try again"
        )
    new.sort(key=lambda g: (-len(g["pictures"]), g["pictures"][0]))
    return {
        "into": {look: sorted(members) for look, members in sorted(into.items())},
        "new": new,
        "left": [at for at in range(len(pictures)) if at not in placed],
    }
