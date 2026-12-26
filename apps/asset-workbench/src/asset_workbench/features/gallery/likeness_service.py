"""Whether pictures show the same character: the odd ones out (``compare``), or the
pictures sorted into groups that each show one character (``group_looks``).

Each picture is described by the vision model (the describe pipeline, one ``{label,
text}`` list per picture, see ``describe_each``, ``BATCH`` at a time), each in its turn on the
render line (``describer``); the writer's model reads the
descriptions side by side. Pose and expression are allowed to change -- that is what an
animation's frames do -- so only what makes the character who it is counts: face, hair,
outfit, accessories, palette, proportions and style. The pictures are a frame set's
frames (the pick page) or held renders (the build hand-off sheet, the gallery's looks).

``compare`` and ``group_looks`` are pure, like the refine step: a completer in, a dict
out, checked with a fake completer. A reply that is not the JSON asked for is refused
rather than guessed at, since a picture named wrongly would be unpicked for nothing. What
the writer and the vision model are told is the ``likeness.*`` model prompts
(``model_prompts/likeness/``); each builder takes a ``Render``.
"""

from __future__ import annotations

from collections.abc import Callable

from sprite_workbench.web.errors import Invalid

from ...jobs.comfy_turn import DESCRIBE, in_turn
from ...marks import MAX_TAG_LENGTH
from ...model_prompts import Render, json_reply
from ...services import tag_service
from ...services.llm_reply import reply_object
from ...services.progress import Job
from ..make.refine_service import MAX_LINE_TEXT, MAX_LINES

MIN_FRAMES = 3
# Most pictures one ``compare`` reads: the odd ones out are measured against the rest in one
# message, so it is not split into batches (each batch would have a "rest" of its own).
MAX_FRAMES = 32
# Pictures are described this many at a time: the job says how many are described as it goes
# ("described 64 of 150 (batch 3 of 5)"), and a stop is heard between them.
BATCH = 32
# Most pictures one grouping (or one adding to the looks) reads. Describing has no such limit
# (each picture is a run of its own, read from disk in its turn), but the writer's model reads
# every description in one message: at some 600-1000 characters a description, 300 of them is
# some 60-75 thousand tokens, about what a local writer's context holds while it still answers
# with every picture placed.
MAX_GROUPED = 300
MAX_REASON = 300
# What the writer may say of a look: a short name, and the tags that make it that character.
MAX_LOOK_NAME = 40
MAX_WRITER_TAGS = 6


UNPLACED = "not placed by the model"

# How one picture is described in its turn: ``turn(run, name)`` runs ``run(client, job)`` on the
# render line and answers what it did, or None when it was taken off the line or stopped.
Turn = Callable[[Callable[[object, Job], dict], str], "dict | None"]


def describer(studio, comfy, board, watch: str | None, job: Job, *, pipeline: str) -> Turn:
    """Each picture described as a ``describe`` job of the render line under the caller's id
    ``watch`` (one after another, so the page follows one job), reporting on the caller's
    ``job``. ``pipeline`` is the describe pipeline's ref."""

    def turn(run: Callable[[object, Job], dict], name: str) -> dict | None:
        return in_turn(
            studio,
            comfy,
            board,
            run,
            kind=DESCRIBE,
            label=f"describe · {name}"[:80],
            body={"picture": name, "workflow": pipeline},
            entry_id=watch,
            job=job,
        )

    return turn


def describe_each(
    describe,
    turn: Turn,
    graph: dict,
    pictures: list,
    job,
    noun: str = "frame",
    cache: dict | None = None,
    *,
    prompts: Render,
    batch: int = BATCH,
) -> list[list[dict]] | None:
    """Describe each picture with the describe pipeline, for ``compare`` or ``group_looks``.

    ``pictures`` is ``[(key, load)]``: ``load()`` gives ``(bytes, suffix)``, and a ``key``
    other than None is looked up in, and saved to, ``cache`` -- describing is a ComfyUI run
    per picture, so a render checked twice is described once. Each run takes its turn on the
    render line (``turn``, see ``describer``). The pictures go ``batch`` at a time: ``job`` is
    told the phase ("described 64 of 150 (batch 3 of 5)") and the count, and asked before each
    picture whether to stop; a stop, or a picture taken off the line, answers None.
    """
    described: list[list[dict]] = []
    total = len(pictures)
    batches = -(-total // batch)
    for start in range(0, total, batch):
        where = (start, total, start // batch + 1, batches)
        said = _describe_batch(
            describe, turn, graph, pictures[start : start + batch], job, where, noun, cache, prompts
        )
        if said is None:
            return None
        described += said
    job.phase(f"described {total} of {total}")
    job.counts(total, total)
    return described


def _progress(done: int, total: int, number: int, batches: int) -> str:
    return f"described {done} of {total}" + (
        f" (batch {number} of {batches})" if batches > 1 else ""
    )


def _describe_batch(
    describe,
    turn: Turn,
    graph: dict,
    chunk: list,
    job,
    where: tuple[int, int, int, int],
    noun: str,
    cache: dict | None,
    prompts: Render,
) -> list[list[dict]] | None:
    """One batch of ``describe_each``: ``where`` is (the pictures before it, all of them, its
    number, how many batches there are); None when stopped."""
    start, total, number, batches = where
    described: list[list[dict]] = []
    for offset, (key, load) in enumerate(chunk):
        done = start + offset
        job.counts(done, total)
        if job.should_stop():
            return None
        job.phase(_progress(done, total, number, batches))
        if cache is not None and key is not None and key in cache:
            described.append(cache[key])
            continue
        said = turn(
            lambda client, _job, load=load: {
                "items": _describe_one(describe, client, graph, load, prompts)
            },
            f"{noun} {done + 1} of {total}",
        )
        if said is None:
            return None
        items = said["items"]
        if cache is not None and key is not None:
            cache[key] = items
        described.append(items)
    return described


def _describe_one(describe, client, graph: dict, load, prompts: Render) -> list[dict]:
    """One picture's description lines, as the likeness question asks for them."""
    data, suffix = load()
    result = describe.describe(
        client,
        graph,
        data,
        f"asset-workbench-likeness{suffix or '.png'}",
        prompts("likeness.question"),
        shape="labelled",
        detail="normal",
        temperature=0.2,
    )
    return [{"label": item["label"], "text": item["text"]} for item in result["items"]]


def _check_described(
    frames: list[list[dict]], minimum: int = MIN_FRAMES, maximum: int = MAX_FRAMES
) -> None:
    if not isinstance(frames, list) or not minimum <= len(frames) <= maximum:
        raise Invalid(
            "likeness.count",
            "check between {low} and {high} pictures at a time",
            low=minimum,
            high=maximum,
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


def _lines(items: list[dict]) -> str:
    """A description as the writer reads it: ``label: text``, one a line."""
    return "\n".join(f"{item['label']}: {item['text']}" for item in items)


def _summary(entry: dict, key: str = "summary") -> str:
    """What the model said in a few words, on one line and cut to length."""
    return " ".join(str(entry.get(key) or "").split())[:MAX_REASON]


def _words(entry: dict) -> dict:
    """The name and tags the writer gave a look: a short name or None, and at most
    ``MAX_WRITER_TAGS`` tags as the marks keep them (none that reads as a look's own tag)."""
    name = " ".join(str(entry.get("name") or "").split())[:MAX_LOOK_NAME]
    raw = entry.get("tags")
    said = raw if isinstance(raw, list) else []
    words = [" ".join(text.split())[:MAX_TAG_LENGTH] for text in said if isinstance(text, str)]
    tags = [tag for tag in tag_service.words(words) if not tag.startswith("look-")]
    return {"name": name or None, "tags": tags[:MAX_WRITER_TAGS]}


def _groups_reply(completer, messages: list[dict[str, str]]) -> list:
    """The ``groups`` list the model answered with; refused when it answered otherwise."""
    loaded = reply_object(completer.complete(messages))
    if not loaded or not isinstance(loaded.get("groups"), list):
        raise Invalid(
            "writer.bad_format",
            "the writer's model did not answer in the requested format; try again",
        )
    return loaded["groups"]


def _claim(values: list, count: int, placed: set[int]) -> list[int]:
    """The picture numbers in ``values`` not placed yet, counted from 0; each is now placed.
    A number the model made up is dropped."""
    members = []
    for value in values:
        at = _number(value, count)
        if at is not None and at not in placed:
            placed.add(at)
            members.append(at)
    return members


def _largest_first(groups: list[dict]) -> None:
    groups.sort(key=lambda group: (-len(group["pictures"]), group["pictures"][0]))


def build_messages(frames: list[list[dict]], *, prompts: Render) -> list[dict[str, str]]:
    blocks = [f"frame {at}:\n{_lines(items) or '(nothing)'}" for at, items in enumerate(frames, 1)]
    system = prompts("likeness.compare.system")
    system += "\n" + json_reply(prompts, "likeness.compare.reply")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n\n".join(blocks)}]


def compare(completer, frames: list[list[dict]], *, prompts: Render) -> dict:
    """``{odd: [{frame, reason}], agree}``, with ``frame`` counted from 0 in ``frames``' order.

    A frame named twice is kept once, and one the model made up (out of range) is dropped.
    """
    _check_described(frames)

    reply = completer.complete(build_messages(frames, prompts=prompts))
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
        odd.append({"frame": at, "reason": _summary(entry, "reason")})
    # Most of the frames must be the "rest" the odd ones are measured against.
    if len(odd) * 2 > len(frames):
        raise Invalid(
            "likeness.mostly_odd",
            "the model found most frames odd, so there is no common look to compare with; "
            "check fewer, more alike frames",
        )
    return {"odd": sorted(odd, key=lambda o: o["frame"]), "agree": _summary(loaded, "agree")}


def build_group_messages(pictures: list[list[dict]], *, prompts: Render) -> list[dict[str, str]]:
    blocks = [
        f"picture {at}:\n{_lines(items) or '(nothing)'}" for at, items in enumerate(pictures, 1)
    ]
    return [
        {
            "role": "system",
            "content": prompts("likeness.groups.system")
            + " "
            + json_reply(prompts, "likeness.groups.reply"),
        },
        {"role": "user", "content": "\n\n".join(blocks)},
    ]


def group_looks(completer, pictures: list[list[dict]], *, prompts: Render) -> list[dict]:
    """``[{pictures: [i...], summary, name, tags}]``, each a group showing one character, with
    ``i`` counted from 0 in ``pictures``' order and the largest group first; ``name`` and
    ``tags`` are what the writer called the character and the tags it picked (``_words``).

    A picture named in two groups stays in the first; a number the model made up is
    dropped; pictures it left out of every group are put together last, as "not placed by
    the model", so nothing silently disappears from the view.
    """
    _check_described(pictures, maximum=MAX_GROUPED)
    placed: set[int] = set()
    groups: list[dict] = []
    for entry in _groups_reply(completer, build_group_messages(pictures, prompts=prompts)):
        if not isinstance(entry, dict) or not isinstance(entry.get("pictures"), list):
            continue
        members = _claim(entry["pictures"], len(pictures), placed)
        if members:
            groups.append({"pictures": sorted(members), "summary": _summary(entry)} | _words(entry))
    if not groups:
        raise Invalid(
            "looks.writer_grouped_none", "the writer's model put no picture in any group; try again"
        )
    _largest_first(groups)
    left = [at for at in range(len(pictures)) if at not in placed]
    if left:
        groups.append({"pictures": left, "summary": UNPLACED, "name": None, "tags": []})
    return groups


def build_add_messages(
    known: list[dict], pictures: list[list[dict]], *, prompts: Render
) -> list[dict[str, str]]:
    looks = []
    for at, look in enumerate(known, start=1):
        lines = _lines(look.get("sample") or [])
        looks.append(
            f"look {at}: {look['summary'] or '(no summary)'}" + (f"\n{lines}" if lines else "")
        )
    blocks = [
        f"new picture {at}:\n{_lines(items) or '(nothing)'}" for at, items in enumerate(pictures, 1)
    ]
    text = prompts("likeness.add.message", looks="\n\n".join(looks), pictures="\n\n".join(blocks))
    system = prompts("likeness.add.system") + " " + json_reply(prompts, "likeness.add.reply")
    return [{"role": "system", "content": system}, {"role": "user", "content": text}]


def add_to_looks(
    completer, known: list[dict], pictures: list[list[dict]], *, prompts: Render
) -> dict:
    """File new ``pictures`` under the ``known`` looks (``[{summary, sample}]``, ``sample`` being
    one picture's description lines or nothing), without regrouping the ones already filed.

    ``{into: {look: [i...]}, new: [{pictures: [i...], summary, name, tags}], left: [i...]}``, the indices
    counted from 0 (looks in ``known``'s order, pictures in ``pictures``'). A picture named twice
    stays in the first place; a look or picture number the model made up is dropped; pictures it
    placed nowhere are ``left``, for the caller to keep in view.
    """
    _check_described(pictures, minimum=1, maximum=MAX_GROUPED)
    if not known:
        raise Invalid("looks.none_yet", "there are no looks to add to; group the renders first")
    placed: set[int] = set()
    into: dict[int, list[int]] = {}
    new: list[dict] = []
    for entry in _groups_reply(completer, build_add_messages(known, pictures, prompts=prompts)):
        filed = _filed_entry(entry, len(known), len(pictures), placed)
        if filed is None:
            continue
        look, members = filed
        if look is not None:
            into.setdefault(look, []).extend(members)
        else:
            new.append({"pictures": sorted(members), "summary": _summary(entry)} | _words(entry))
    if not placed:
        raise Invalid(
            "looks.writer_placed_none", "the writer's model put no picture in any look; try again"
        )
    _largest_first(new)
    return {
        "into": {look: sorted(members) for look, members in sorted(into.items())},
        "new": new,
        "left": [at for at in range(len(pictures)) if at not in placed],
    }


def _filed_entry(
    entry, look_count: int, picture_count: int, placed: set[int]
) -> tuple[int | None, list[int]] | None:
    """One group the model filed: its look (None for a new character) and its pictures not
    placed before; None when it names no such look or places no picture."""
    if not isinstance(entry, dict) or not isinstance(entry.get("pictures"), list):
        return None
    look = None
    if entry.get("look") is not None:
        look = _number(entry["look"], look_count)
        if look is None:
            return None  # a look that does not exist: its pictures are left, not guessed at
    members = _claim(entry["pictures"], picture_count, placed)
    return (look, members) if members else None
