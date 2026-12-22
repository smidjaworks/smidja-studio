"""Where a new thing goes on a board, so a model never names coordinates, and which group each
thing is in, the way the page reckons it.

The page decides a thing's group by where it is (panels/board/model.ts groupAt): the smallest group
whose frame holds the thing's centre. Every change goes through the page's regroup the next time
the person edits the board, so a thing is put inside its group's frame rather than only named in
its ``group`` field, and :func:`regroup` answers the fields that agree with the frames.

Items are the board's own (``board.clean``'s :data:`~asset_workbench.board_shapes.Item`): ``id``, ``kind``, ``x``, ``y``, ``w``, ``h``,
``group`` when in one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict

from ....board_shapes import Item


class Frame(TypedDict):
    """A :class:`Rect` as an item's fields."""

    x: float
    y: float
    w: float
    h: float


# The space left between things placed.
GAP = 40
# A group's frame round what it holds (kinds.tsx createGroup): a margin each side, and room for
# its title above.
GROUP_SIDE = 24
GROUP_TOP = 44
# How many moves :func:`pushed` makes at most.
MOST_PUSHES = 2000


@dataclass(frozen=True)
class Rect:
    """A frame on the board, in board pixels."""

    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def overlaps(self, other: Rect) -> bool:
        return (
            self.x < other.right
            and other.x < self.right
            and self.y < other.bottom
            and other.y < self.bottom
        )

    def holds(self, x: float, y: float) -> bool:
        return self.x <= x <= self.right and self.y <= y <= self.bottom

    def fields(self) -> Frame:
        return {"x": self.x, "y": self.y, "w": self.w, "h": self.h}


def of(item: Item) -> Rect:
    """An item's frame."""
    return Rect(item["x"], item["y"], item["w"], item["h"])


def bounds(rects: Sequence[Rect]) -> Rect:
    """The frame round ``rects``; an empty one for none."""
    if not rects:
        return Rect(0, 0, 0, 0)
    left, top = min(r.x for r in rects), min(r.y for r in rects)
    right, bottom = max(r.right for r in rects), max(r.bottom for r in rects)
    return Rect(left, top, right - left, bottom - top)


def around(held: Rect) -> Rect:
    """A group's frame round what it holds."""
    return Rect(
        held.x - GROUP_SIDE,
        held.y - GROUP_TOP,
        held.w + 2 * GROUP_SIDE,
        held.h + GROUP_TOP + GROUP_SIDE,
    )


def below(items: Sequence[Item], w: float, h: float) -> Rect:
    """A w×h frame under everything on the board, at its left edge: free of every thing and in
    no group."""
    if not items:
        return Rect(0, 0, w, h)
    every = bounds([of(item) for item in items])
    return Rect(every.x, every.bottom + GAP, w, h)


def beside(items: Sequence[Item], near: Item, w: float, h: float) -> Rect:
    """A w×h frame to the right of ``near``, moved down until it overlaps nothing but the group
    ``near`` is in. In a group, only what stays put when that frame grows is in the way: what
    is over the frame already (:func:`pushed` moves the rest clear)."""
    within = near.get("group")
    in_the_way = _staying(items, within) if within else list(items)
    at = Rect(near["x"] + near["w"] + GAP, near["y"], w, h)
    for _ in range(200):
        if not _blocked(in_the_way, at, within):
            break
        at = Rect(at.x, at.y + GAP, w, h)
    return at


def _blocked(items: Sequence[Item], at: Rect, within: str | None) -> bool:
    """Whether ``at`` overlaps any thing, a group other than ``within`` (the group the new thing
    joins) counting as a thing."""
    return any(item["id"] != within and of(item).overlaps(at) for item in items)


def _staying(items: Sequence[Item], group_id: str) -> list[Item]:
    """What a growing group's frame never pushes: what is over its frame already."""
    frame = next((of(item) for item in items if item["id"] == group_id), None)
    if frame is None:
        return list(items)
    return [item for item in items if of(item).overlaps(frame)]


def into(items: Sequence[Item], group: Item, w: float, h: float) -> tuple[Rect, Rect]:
    """A w×h frame inside ``group``, under what it holds already (the things whose centre it
    holds, as :func:`regroup` reckons them), clear of what lies over its frame, and the group's
    frame grown to hold it. What the grown frame reaches is :func:`pushed` clear."""
    reckoned = groups_of(items)
    held = [of(item) for item in items if reckoned.get(item["id"]) == group["id"]]
    at = Rect(group["x"] + GROUP_SIDE, group["y"] + GROUP_TOP, w, h)
    if held:
        members = bounds(held)
        at = Rect(members.x, members.bottom + GAP, w, h)
    in_the_way = _staying(items, group["id"])
    for _ in range(200):
        if not _blocked(in_the_way, at, group["id"]):
            break
        at = Rect(at.x, at.y + GAP, w, h)
    room = Rect(at.x - GROUP_SIDE, at.y, at.w + 2 * GROUP_SIDE, at.h + GROUP_SIDE)
    return at, bounds([of(group), room])


def pushed(items: Sequence[Item], group_id: str, grown: Rect) -> dict[str, Rect]:
    """The new frames of what ``group_id``'s frame, grown from where ``items`` have it to
    ``grown``, would come over, so nothing stays overlapped. Each group (with the things it
    holds) and each thing in no group that the grown frame overlaps, and its old frame did not,
    moves clear by :data:`GAP`: to the right when it lay wholly right of the old frame, else
    down. What a moved one then comes over moves the same way, in turn. What was over the frame
    already stays where it is."""
    old = next(of(item) for item in items if item["id"] == group_id)
    blocks = _blocks(items)
    blocks.pop(group_id, None)
    frames = {key: bounds([of(item) for item in held]) for key, held in blocks.items()}
    shifts: dict[str, tuple[float, float]] = {}
    movers = [(group_id, old, grown)]
    # Every move is down or right, past what it clears: a few rounds settle it; the bound only
    # keeps a strange board from going on.
    for _ in range(MOST_PUSHES):
        if not movers:
            break
        mover, was, now = movers.pop(0)
        for key in list(frames):
            frame = frames[key]
            if key == mover or not frame.overlaps(now) or frame.overlaps(was):
                continue
            right = frame.x >= was.right
            dx, dy = (
                (now.right + GAP - frame.x, 0.0) if right else (0.0, now.bottom + GAP - frame.y)
            )
            frames[key] = Rect(frame.x + dx, frame.y + dy, frame.w, frame.h)
            sx, sy = shifts.get(key, (0.0, 0.0))
            shifts[key] = (sx + dx, sy + dy)
            movers.append((key, frame, frames[key]))
    return {
        item["id"]: Rect(item["x"] + dx, item["y"] + dy, item["w"], item["h"])
        for key, (dx, dy) in shifts.items()
        for item in blocks[key]
    }


def _blocks(items: Sequence[Item]) -> dict[str, list[Item]]:
    """What moves as one, by its key: a group with the things it holds, a thing in no group."""
    reckoned = groups_of(items)
    blocks: dict[str, list[Item]] = {}
    for item in items:
        key = item["id"] if item["kind"] == "group" else (reckoned[item["id"]] or item["id"])
        blocks.setdefault(key, []).append(item)
    return blocks


def groups_of(items: Sequence[Item]) -> dict[str, str]:
    """Every thing's group as the frames say (``""`` for none): the smallest group holding its
    centre, as the page's groupAt reckons it."""
    groups = sorted(
        (item for item in items if item["kind"] == "group"), key=lambda g: g["w"] * g["h"]
    )
    reckoned: dict[str, str] = {}
    for item in items:
        if item["kind"] == "group":
            continue
        cx, cy = item["x"] + item["w"] / 2, item["y"] + item["h"] / 2
        reckoned[item["id"]] = next((g["id"] for g in groups if of(g).holds(cx, cy)), "")
    return reckoned


def regroup(items: Sequence[Item]) -> dict[str, str]:
    """For every thing whose ``group`` field disagrees with the frames, the group it is in (""
    for none): the smallest group holding its centre, as the page's groupAt reckons it."""
    by_id = {item["id"]: item for item in items}
    return {
        item_id: inside
        for item_id, inside in groups_of(items).items()
        if inside != (by_id[item_id].get("group") or "")
    }


def given_away(items: Sequence[Item], changed: dict[str, str]) -> dict[str, Rect]:
    """For every group a thing leaves in ``changed`` (what :func:`regroup` answered), its frame
    fitted round what it still holds. A frame grows to take a thing in (beside a member, or
    into it); once another group takes that thing, the first frame shrinks back, so two frames
    never stay over each other. A group left holding nothing keeps its frame."""
    was = {item["id"]: item.get("group") or "" for item in items}
    left = {
        was[item_id] for item_id, now in changed.items() if was.get(item_id) and was[item_id] != now
    }
    frames: dict[str, Rect] = {}
    for group_id in sorted(left):
        kept = [
            of(item)
            for item in items
            if item["kind"] != "group" and changed.get(item["id"], was[item["id"]]) == group_id
        ]
        if kept:
            frames[group_id] = around(bounds(kept))
    return frames
