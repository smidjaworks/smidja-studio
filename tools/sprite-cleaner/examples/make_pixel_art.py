"""Make examples/pixel-art/fox-strays.png from background-remover's fox-on-white.png.

That fox is pixel art as an image model paints it, an art pixel a soft block of eight. Here it
is cut out on its grid by background-remover, then given three strays a block each: one floating
beside it, one see-through in the dress, one green in the hair. Deterministic, so rerunning it
changes nothing.

    uv run --with ../background-remover python examples/make_pixel_art.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from background_remover import remove_background

HERE = Path(__file__).parent
SOURCE = HERE.parents[1] / "background-remover/examples/pixel-art/fox-on-white.png"
OUT = HERE / "pixel-art" / "fox-strays.png"
BLOCK = 8
STRAYS = {  # art pixel: its colour
    (28, 3): (24, 18, 28, 255),
    (9, 19): (0, 0, 0, 0),
    (10, 7): (60, 200, 90, 255),
}


def main() -> None:
    with Image.open(SOURCE) as opened:
        render = opened.convert("RGBA")
    fox = remove_background(
        render, (255, 255, 255), method="pixel", tolerance=24, grid="auto"
    ).image
    for (x, y), colour in STRAYS.items():
        fox.paste(colour, (x * BLOCK, y * BLOCK, (x + 1) * BLOCK, (y + 1) * BLOCK))
    OUT.parent.mkdir(exist_ok=True)
    fox.save(OUT)
    print(f"wrote {OUT.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
