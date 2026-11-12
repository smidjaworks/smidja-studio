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
    ``near`` is in."""
    at = Rect(near["x"] + near["w"] + GAP, near["y"], w, h)
    for _ in range(200):
        if not _blocked(items, at, near.get("group")):
            break
        at = Rect(at.x, at.y + GAP, w, h)
    return at


def _blocked(items: Sequence[Item], at: Rect, within: str | None) -> bool:
    """Whether ``at`` overlaps any thing, a group other than ``within`` (the group the new thing
    joins) counting as a thing."""
    return any(item["id"] != within and of(item).overlaps(at) for item in items)


def into(items: Sequence[Item], group: Item, w: float, h: float) -> tuple[Rect, Rect]:
    """A w×h frame inside ``group``, under what it holds already, and the group's frame grown to
    hold it."""
    held = [of(item) for item in items if item.get("group") == group["id"]]
    at = Rect(group["x"] + GROUP_SIDE, group["y"] + GROUP_TOP, w, h)
    if held:
        members = bounds(held)
        at = Rect(members.x, members.bottom + GAP, w, h)
    room = Rect(at.x - GROUP_SIDE, at.y, at.w + 2 * GROUP_SIDE, at.h + GROUP_SIDE)
    return at, bounds([of(group), room])


def regroup(items: Sequence[Item]) -> dict[str, str]:
    """For every thing whose ``group`` field disagrees with the frames, the group it is in (""
    for none): the smallest group holding its centre, as the page's groupAt reckons it."""
    groups = sorted(
        (item for item in items if item["kind"] == "group"), key=lambda g: g["w"] * g["h"]
    )
    changed: dict[str, str] = {}
    for item in items:
        if item["kind"] == "group":
            continue
        cx, cy = item["x"] + item["w"] / 2, item["y"] + item["h"] / 2
        inside = next((g["id"] for g in groups if of(g).holds(cx, cy)), "")
        if inside != (item.get("group") or ""):
            changed[item["id"]] = inside
    return changed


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
