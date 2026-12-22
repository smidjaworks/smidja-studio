"""Draws the loading animation: the logo's anvil struck by a hammer, as one row of square frames.

    uv run python branding/smidja-studio/anvil_sheet.py     (from apps/asset-workbench)

Writes `ui/static/anvil.png` and the copy inside the desktop window's `splash.html`, which shows
before any server can serve a picture. Nine frames of a blow, then the logo as it is, which is what
reduced motion shows. `style.css`'s `anvil-strike` says how long each frame holds.
"""

from __future__ import annotations

import base64
import io
import math
import re
from collections import Counter
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[4]
SHEET = REPO / "apps/asset-workbench/src/asset_workbench/ui/static/anvil.png"
SPLASH = REPO / "apps/desktop-shell/splash.html"
DATA_URI = re.compile(r"data:image/png;base64,[A-Za-z0-9+/=]+")

SIZE = 24  # a frame's side, in the logo's pixels
LEFT, TOP = 4, 10  # where the logo's 16 x 16 grid sits in a frame

COLOURS = {
    "edge": "#f2a06b",
    "body": "#e2793f",
    "foot": "#b4572a",
    "gem-light": "#8fb0ff",
    "gem": "#3a6ff0",
    "spark": "#e0a93b",
    "spark-hot": "#ffd97a",
    "spark-white": "#fff3d0",
    "steel-light": "#d5dae4",
    "steel": "#98a1b3",
    "steel-dark": "#626b7d",
    "wood": "#b98252",
    "wood-dark": "#7d5233",
}
# The anvil's rows, on the logo's grid: row, first and last column, colour.
ANVIL = [
    (6, 1, 13, "edge"),
    (7, 2, 13, "body"),
    (8, 4, 11, "body"),
    (9, 5, 10, "body"),
    (10, 5, 10, "body"),
    (11, 4, 11, "foot"),
    (12, 3, 12, "foot"),
    (13, 3, 12, "foot"),
]
GEM = (6, 3, ["llgg", "lggg", "gggg"])
GEM_STRUCK = (5, 4, ["llgggg", "lggggg"])

Points = list[tuple[int, int]]
Pixels = dict[tuple[int, int], str]
Gem = tuple[int, int, list[str]]

HEAD_X, HEAD_WIDTH, HEAD_HEIGHT = 5.5, 4, 5  # the hammer's head as it strikes
HANDLE = 8.5  # from the head's middle to the hand it turns about
HANDLE_HALF = 0.72
SAMPLES = 8  # a turned pixel is what most of its 8 x 8 samples say


def hammer_colour(x: float, y: float, face: int) -> str | None:
    """What the hammer is at a point as it strikes, its face on row `face`."""
    middle = face - HEAD_HEIGHT / 2
    if HEAD_X <= x < HEAD_X + HEAD_WIDTH and face - HEAD_HEIGHT <= y < face:
        if x < HEAD_X + 1:
            return "steel-light"
        return "steel-dark" if y >= face - 1 or x >= HEAD_X + HEAD_WIDTH - 1 else "steel"
    hand = HEAD_X + HEAD_WIDTH / 2 + HANDLE
    if HEAD_X + HEAD_WIDTH <= x < hand and abs(y - middle) < HANDLE_HALF:
        return "wood" if y < middle + 0.1 else "wood-dark"
    return None


def hammer(degrees: float, face: int) -> Pixels:
    """The hammer lifted by `degrees` about the hand that holds it."""
    hand_x, hand_y = HEAD_X + HEAD_WIDTH / 2 + HANDLE, face - HEAD_HEIGHT / 2
    cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    offsets = [(i + 0.5) / SAMPLES for i in range(SAMPLES)]
    pixels: Pixels = {}
    for y in range(-TOP, SIZE - TOP):
        for x in range(-LEFT, SIZE - LEFT):
            seen: Counter[str] = Counter()
            for down in offsets:
                for across in offsets:
                    dx, dy = x + across - hand_x, y + down - hand_y
                    colour = hammer_colour(
                        dx * cos + dy * sin + hand_x, dy * cos - dx * sin + hand_y, face
                    )
                    if colour:
                        seen[colour] += 1
            if seen.total() > SAMPLES * SAMPLES / 2:
                pixels[x, y] = seen.most_common(1)[0][0]
    return pixels


def scene(gem: Gem, sparks: dict[str, Points]) -> Pixels:
    """The anvil, what lies on it and the sparks about it."""
    pixels: Pixels = {
        (x, row): colour for row, first, last, colour in ANVIL for x in range(first, last + 1)
    }
    left, top, rows = gem
    for down, row in enumerate(rows):
        for across, letter in enumerate(row):
            pixels[left + across, top + down] = "gem-light" if letter == "l" else "gem"
    for colour, points in sparks.items():
        pixels.update(dict.fromkeys(points, colour))
    return pixels


def frames() -> list[Pixels]:
    """The blow, and last the logo itself."""
    hot = {"spark-hot": [(4, 4), (11, 4)], "spark-white": [(5, 3), (10, 3)]}
    flying: list[Points] = [
        [(3, 3), (12, 3), (2, 5), (13, 5)],
        [(2, 2), (12, 2), (13, 4), (1, 4)],
        [(1, 3), (13, 2)],
    ]
    return [
        scene(GEM, {}) | hammer(50, 3),
        scene(GEM, {}) | hammer(56, 3),
        scene(GEM, {}) | hammer(32, 3),
        scene(GEM, {}) | hammer(14, 3),
        scene(GEM_STRUCK, hot) | hammer(0, 4),
        scene(GEM_STRUCK, {"spark": flying[0]}) | hammer(0, 4),
        scene(GEM, {"spark": flying[1]}) | hammer(18, 3),
        scene(GEM, {"spark": flying[2]}) | hammer(38, 3),
        scene(GEM, {}) | hammer(48, 3),
        scene(GEM, {"spark": [(3, 2), (11, 2), (12, 3), (2, 4)]}),
    ]


def sheet() -> Image.Image:
    drawn = frames()
    image = Image.new("RGBA", (SIZE * len(drawn), SIZE), (0, 0, 0, 0))
    for index, pixels in enumerate(drawn):
        for (x, y), colour in pixels.items():
            red, green, blue = bytes.fromhex(COLOURS[colour][1:])
            image.putpixel((index * SIZE + x + LEFT, y + TOP), (red, green, blue, 255))
    return image


def main() -> None:
    held = io.BytesIO()
    sheet().save(held, "PNG", optimize=True)
    SHEET.write_bytes(held.getvalue())
    uri = "data:image/png;base64," + base64.b64encode(held.getvalue()).decode("ascii")
    page = SPLASH.read_text(encoding="utf-8")
    SPLASH.write_text(DATA_URI.sub(uri, page), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
