"""Choosing a set number of frames by pose: the N that say a movement best.

Grouping (:mod:`frame_picker.pick`) answers "what differs from the frame before it", and how
many frames that leaves is whatever the footage gives. An animation is drawn the other way
round: a walk is eight frames, and the question is which eight. Three steps answer it:

1. :func:`distances` measures how far apart every two frames' poses are, over the part of the
   picture that moves, so a small figure on a large plain ground counts as much as a big one.
2. :func:`find_cycle` finds one round of a movement that repeats, so a loop is picked from one
   cycle and its last frame leads into its first.
3. :func:`choose` cuts the stretch into N neighbouring parts and keeps the frame each part is
   best told by: the split with the least left unsaid. A held pose is one part however long it
   lasts, an extreme is a part of its own, and a part's length says how long its frame stood.

Quality only ever chooses between frames of the same pose. A blurred frame that is the only one
of its pose (the middle of a swing) is kept.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .metrics import FrameStats

# A pixel counts as moving when it changes by more than this (0-255) somewhere in the clip, and a
# difference no larger than NOISE is compression, not motion.
MOVING = 32
NOISE = 8

# Two frames show the same pose when they are closer than this share of how far apart the clip's
# frames get (its 95th percentile), and never less than the outright floor (0-255), so the noise
# of a clip that stands still is not taken for poses.
SAME_POSE = 0.12
SAME_FLOOR = 2.0

# Another frame of the same pose is taken over the one that tells its part best only when it is
# this much crisper (metrics.blur): less than that is a blink, and moving the pick for it would
# put two picks side by side.
CRISPER = 0.015

# The shortest cycle looked for, in frames, and how much of the clip's usual distance may be left
# between a frame and the one a cycle later for the movement to count as repeating.
SHORTEST_CYCLE = 6
CYCLE_MATCH = 0.6
# How much of the clip's movement the frames compared must hold, as a share of how far apart its
# frames get.
MOST_OF_IT = 0.75
# Several rounds match about as well as one, and by chance a little better, so the shortest cycle
# within this much of the best match is the one. Half a walk (the other leg forward) is further off.
CYCLE_SLACK = 0.12

# A stretch longer than this is thinned evenly before choosing; the work grows with the cube.
MOST_FRAMES = 240


@dataclass(frozen=True)
class Cycle:
    """One round of a repeating movement: frames ``start`` up to, not including, ``end``."""

    start: int
    end: int
    match: float  # 0 the round closes exactly .. 1 no closer than any two frames

    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass(frozen=True)
class Chosen:
    """A frame chosen, and how many frames of the stretch it stands for."""

    at: int
    stands_for: int


@dataclass(frozen=True)
class PosePicks:
    """What :func:`pick_poses` settled on, by position in the frames it was given."""

    chosen: list[Chosen]
    first: int  # the stretch picked from, both ends in it
    last: int
    cycle: Cycle | None  # the round a loop was cut to, when one was found


def pick_poses(
    frames: Sequence[FrameStats],
    count: int,
    *,
    loop: bool = False,
    stretch: tuple[int, int] | None = None,
) -> PosePicks:
    """The ``count`` frames that say a movement best, or fewer when it has fewer poses.

    ``stretch`` is the first and last frame to pick from, by position; without it a ``loop`` is
    cut to the one round :func:`find_cycle` finds, and anything else is the whole clip.
    """
    if count < 1:
        raise ValueError("count must be 1 or more")
    if stretch is not None and not 0 <= stretch[0] <= stretch[1] < len(frames):
        raise ValueError(f"range must lie within the {len(frames)} frames")
    if not frames:
        return PosePicks([], 0, 0, None)
    first, last = stretch or (0, len(frames) - 1)
    held = _thinned(first, last)
    table = distances([frames[at] for at in held])
    cycle = find_cycle(table) if loop and stretch is None else None
    if cycle is not None:
        held, table = held[cycle.start : cycle.end], _within(table, cycle)
        cycle = Cycle(held[0], held[-1] + 1, cycle.match)
        first, last = held[0], held[-1]
    chosen = choose(table, count, [frames[at].blur for at in held], loop=loop)
    # Thinned, a frame held speaks for the ones skipped beside it too.
    share = (last - first + 1) / len(held)
    return PosePicks(
        [Chosen(held[one.at], max(1, round(one.stands_for * share))) for one in chosen],
        first,
        last,
        cycle,
    )


def _thinned(first: int, last: int) -> list[int]:
    """Every position from ``first`` to ``last``, or MOST_FRAMES of them spread evenly."""
    if last - first < MOST_FRAMES:
        return list(range(first, last + 1))
    step = (last - first) / (MOST_FRAMES - 1)
    return [first + round(at * step) for at in range(MOST_FRAMES)]


def _within(table: np.ndarray, cycle: Cycle) -> np.ndarray:
    return table[cycle.start : cycle.end, cycle.start : cycle.end]


def distances(frames: Sequence[FrameStats]) -> np.ndarray:
    """How far apart the poses of every two frames are, 0-255, over the pixels that move."""
    copies = np.stack([frame.pose for frame in frames]).astype(np.int16)
    count = len(copies)
    moving = (copies.max(axis=0) - copies.min(axis=0)).max(axis=-1) > MOVING
    if not moving.any():
        return np.zeros((count, count))
    pixels = copies[:, moving].reshape(count, -1)
    table = np.zeros((count, count))
    for at in range(count - 1):
        apart = np.abs(pixels[at + 1 :] - pixels[at])
        apart[apart <= NOISE] = 0
        table[at, at + 1 :] = apart.mean(axis=1)
    return table + table.T


def same_pose(table: np.ndarray) -> float:
    """The distance under which two frames of this clip show the same pose."""
    return max(SAME_FLOOR, SAME_POSE * float(np.percentile(table, 95)))


def find_cycle(table: np.ndarray, shortest: int = SHORTEST_CYCLE) -> Cycle | None:
    """One round of the movement, or ``None`` when it does not repeat within the clip.

    For every length, how far a frame is from the one that much later, over the whole clip; the
    lengths where that dips are rounds. The start is where the round closes best.
    """
    count = len(table)
    longest = count - max(2, shortest // 2)
    usual = float(table[np.triu_indices(count, 1)].mean()) if count > 1 else 0.0
    if longest <= shortest or usual <= SAME_FLOOR:
        return None
    match = [_match(table, lag) for lag in range(longest + 1)]
    dips = [
        lag
        for lag in range(shortest, longest)
        if match[lag] <= match[lag - 1]
        and match[lag] <= match[lag + 1]
        and match[lag] <= CYCLE_MATCH
    ]
    if not dips:
        return None
    best = min(match[lag] for lag in dips)
    length = next(lag for lag in dips if match[lag] <= best + CYCLE_SLACK)
    closing = np.diagonal(table, length)
    start = int(np.argmin(closing))
    return Cycle(start=start, end=start + length, match=round(match[length], 3))


def _match(table: np.ndarray, lag: int) -> float:
    """How far frames ``lag`` apart are, against how far the same frames are from any other.

    Against those frames and not the whole clip: a clip that mostly stands still would match
    itself at any length, the stillness speaking for the one movement in it.
    """
    count = len(table)
    # Stillness before a movement and after it match exactly, and say nothing of a second round:
    # the frames compared have to go through most of the movement themselves.
    if table[: count - lag, : count - lag].max() < MOST_OF_IT * np.percentile(table, 95):
        return 1.0
    from_any = table.sum(axis=1) / (count - 1)
    expected = (from_any[: count - lag] + from_any[lag:]).sum() / 2
    return float(np.diagonal(table, lag).sum() / expected) if expected > 0 else 1.0


def choose(
    table: np.ndarray, count: int, blur: Sequence[float], *, loop: bool = False
) -> list[Chosen]:
    """``count`` frames of a stretch, or fewer when it has fewer poses, in order.

    ``table`` is the stretch's own distances and ``blur`` each frame's score, lower better.
    A one-way movement keeps its first and last frame's poses; a ``loop`` has no ends, and the
    cut may fall anywhere in it.
    """
    if count < 1:
        raise ValueError("count must be 1 or more")
    total = len(table)
    same = same_pose(table)
    wanted = min(count, total)
    while True:
        parts = _best_parts(table, wanted, loop=loop)
        kept = [_cleanest(table, part, blur, same) for part in parts]
        if wanted == 1 or _all_differ(table, kept, same, loop=loop):
            break
        wanted -= 1
    return sorted(
        (Chosen(at, len(part)) for at, (_, part) in zip(kept, parts, strict=True)),
        key=lambda item: item.at,
    )


_Part = tuple[int, list[int]]  # the frame that tells a part best, and the part's frames


def _best_parts(table: np.ndarray, count: int, *, loop: bool) -> list[_Part]:
    total = len(table)
    if not loop:
        return _split(table, count, list(range(total)), ends=count > 1)[1]
    # A loop is cut open somewhere: the best place is within one part's length of its start.
    turns = range(max(1, -(-total // count) + 1))
    tries = (_split(table, count, [(at + turn) % total for at in range(total)]) for turn in turns)
    return min(tries, key=lambda answer: answer[0])[1]


def _split(
    table: np.ndarray, count: int, order: list[int], *, ends: bool = False
) -> tuple[float, list[_Part]]:
    """The cut of ``order`` into ``count`` parts that leaves the least unsaid, and what it leaves.

    What a part leaves unsaid is the squared distance of its frames from the one that tells it;
    squared, so an extreme pose is worth a part of its own. With ``ends`` the first and the last
    frame tell theirs.
    """
    total = len(order)
    squared = table[np.ix_(order, order)] ** 2
    # summed[t, m]: frames before t, told by frame m.
    summed = np.vstack([np.zeros(total), np.cumsum(squared, axis=0)])
    cost = np.full((total, total + 1), np.inf)
    teller = np.zeros((total, total + 1), dtype=int)
    later = np.triu(np.ones((total, total), dtype=bool), 1)
    for start in range(total):
        told = summed[start + 1 :, start:] - summed[start, start:]
        told[later[start:, start:]] = np.inf  # a frame past the part's end cannot tell it
        best = np.argmin(told, axis=1)
        cost[start, start + 1 :] = told[np.arange(total - start), best]
        teller[start, start + 1 :] = start + best
    if ends:
        cost[0], teller[0] = summed[:, 0], 0
        cost[:, total] = summed[total, total - 1] - summed[:-1, total - 1]
        teller[:, total] = total - 1

    left = np.full((count + 1, total + 1), np.inf)
    came = np.zeros((count + 1, total + 1), dtype=int)
    left[0, 0] = 0.0
    for part in range(1, count + 1):
        for stop in range(part, total + 1):
            sums = left[part - 1, :stop] + cost[:stop, stop]
            came[part, stop] = int(np.argmin(sums))
            left[part, stop] = sums[came[part, stop]]

    parts: list[_Part] = []
    stop = total
    for part in range(count, 0, -1):
        start = int(came[part, stop])
        parts.append((order[int(teller[start, stop])], order[start:stop]))
        stop = start
    return float(left[count, total]), parts[::-1]


def _cleanest(table: np.ndarray, part: _Part, blur: Sequence[float], same: float) -> int:
    """The part's teller, or a clearly crisper frame of the part showing the same pose."""
    teller, frames = part
    alike = [at for at in frames if table[teller, at] <= same / 2]
    crispest = min(alike, key=lambda at: blur[at])
    return crispest if blur[teller] - blur[crispest] > CRISPER else teller


def _all_differ(table: np.ndarray, kept: list[int], same: float, *, loop: bool) -> bool:
    """Whether every frame kept differs from the one after it, the last from the first in a loop."""
    after = kept[1:] + kept[:1] if loop else kept[1:]
    return all(table[a, b] > same for a, b in zip(kept, after, strict=False))
