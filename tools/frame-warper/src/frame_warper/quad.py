"""Four corners onto four others: the arithmetic of a perspective, on plain numbers.

A matrix is nine numbers, its rows one after another. It takes a point ``(x, y)`` to
``((a·x + b·y + c) / w, (d·x + e·y + f) / w)`` with ``w = g·x + h·y + i``. All nine times one
number are the same map, so nothing here cares how they are scaled. Where ``g`` and ``h`` are 0,
parallel lines stay parallel: a floor or a wall seen in an isometric room.

Corners go round clockwise from the top left: top left, top right, bottom right, bottom left.
"""

from __future__ import annotations

Point = tuple[float, float]
Quad = tuple[Point, Point, Point, Point]
Matrix = tuple[float, float, float, float, float, float, float, float, float]

# Below this a turn at a corner is none: the corners lie on one line.
STRAIGHT = 1e-6


def rectangle(width: float, height: float) -> Quad:
    """The corners of a picture that size."""
    return ((0.0, 0.0), (float(width), 0.0), (float(width), float(height)), (0.0, float(height)))


def goes_round(quad: Quad) -> bool:
    """Whether the corners go round clockwise with no crossing and no dent: only then does each
    point between them come from one point of the picture."""
    for at in range(4):
        (ax, ay), (bx, by), (cx, cy) = quad[at], quad[(at + 1) % 4], quad[(at + 2) % 4]
        if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) <= STRAIGHT:
            return False
    return True


def area(quad: Quad) -> float:
    """What the corners enclose, in square pixels."""
    pairs = zip(quad, (*quad[1:], quad[0]))
    return abs(sum(ax * by - bx * ay for (ax, ay), (bx, by) in pairs)) / 2


def sides(quad: Quad) -> tuple[float, float]:
    """How wide and how high the corners are, each the mean of the two sides across."""

    def between(one: Point, other: Point) -> float:
        return ((one[0] - other[0]) ** 2 + (one[1] - other[1]) ** 2) ** 0.5

    top_left, top_right, bottom_right, bottom_left = quad
    return (
        (between(top_left, top_right) + between(bottom_left, bottom_right)) / 2,
        (between(top_left, bottom_left) + between(top_right, bottom_right)) / 2,
    )


def from_square(quad: Quad) -> Matrix:
    """The map from the square 0 to 1 onto the corners (Heckbert's closed form)."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = quad
    off_x, off_y = x0 - x1 + x2 - x3, y0 - y1 + y2 - y3
    ax, ay, bx, by = x1 - x2, y1 - y2, x3 - x2, y3 - y2
    turn = ax * by - bx * ay
    g, h = (off_x * by - bx * off_y) / turn, (ax * off_y - off_x * ay) / turn
    return (
        x1 - x0 + g * x1,
        x3 - x0 + h * x3,
        x0,
        y1 - y0 + g * y1,
        y3 - y0 + h * y3,
        y0,
        g,
        h,
        1.0,
    )


def inverse(m: Matrix) -> Matrix:
    """The map back, up to its scale."""
    a, b, c, d, e, f, g, h, i = m
    return (
        e * i - f * h,
        c * h - b * i,
        b * f - c * e,
        f * g - d * i,
        a * i - c * g,
        c * d - a * f,
        d * h - e * g,
        b * g - a * h,
        a * e - b * d,
    )


def after(second: Matrix, first: Matrix) -> Matrix:
    """The map that does ``first`` and then ``second``."""
    a, b, c, d, e, f, g, h, i = (
        sum(second[row * 3 + k] * first[k * 3 + column] for k in range(3))
        for row in range(3)
        for column in range(3)
    )
    return a, b, c, d, e, f, g, h, i


def moved(x: float, y: float) -> Matrix:
    """The map that moves every point by ``x``, ``y``."""
    return 1.0, 0.0, x, 0.0, 1.0, y, 0.0, 0.0, 1.0


def scaled(by: float) -> Matrix:
    """The map that brings every point ``by`` times as far from the corner."""
    return by, 0.0, 0.0, 0.0, by, 0.0, 0.0, 0.0, 1.0


def between(source: Quad, target: Quad) -> Matrix:
    """The map that takes ``source``'s corners to ``target``'s, one for one."""
    return after(from_square(target), inverse(from_square(source)))


def told(m: Matrix) -> list[float]:
    """The nine numbers to hand on, with the last of them 1 where it can be."""
    return [number / m[8] for number in m] if m[8] else list(m)


def landed(m: Matrix, point: Point) -> Point:
    """Where a point goes."""
    x, y = point
    w = m[6] * x + m[7] * y + m[8]
    return (m[0] * x + m[1] * y + m[2]) / w, (m[3] * x + m[4] * y + m[5]) / w
