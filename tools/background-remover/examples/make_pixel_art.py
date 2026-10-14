"""Make examples/pixel-art/ from one frame of the sample clip.

The methods other than smooth are for pixel art as an image model paints it:
each art pixel a soft-edged block of eight, a little grain, and whatever is
behind the sprite blended into its rim. This turns a frame of
samples/fox-girl.mp4 (already in examples/input) into exactly that, three
times over: on flat white, on a painted transparency checkerboard, and on a
gradient. Deterministic, so rerunning it changes nothing.

    uv run python examples/make_pixel_art.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from background_remover import remove_background, sample_background

HERE = Path(__file__).parent
SOURCE = HERE / "input" / "frame_000018_t0.750s.png"
OUT = HERE / "pixel-art"
ART = 32  # art pixels a side
BLOCK = 8  # screen pixels per art pixel
COLOURS = 12
OUTLINE = (24, 18, 28)


def sprite() -> Image.Image:
    """The frame's character at ART x ART, a few flat colours, with a dark outline."""
    with Image.open(SOURCE) as opened:
        frame = opened.convert("RGBA")
    cut = remove_background(frame, sample_background(frame), soft=40, despill=True).image
    small = cut.resize((ART, ART), Image.Resampling.BOX)
    rgba = np.array(small)
    solid = rgba[..., 3] >= 128
    flat = Image.fromarray(rgba[..., :3]).quantize(COLOURS, dither=Image.Dither.NONE).convert("RGB")
    art = np.dstack([np.array(flat), np.where(solid, 255, 0).astype(np.uint8)])

    # Pixel art draws its silhouette: every solid pixel touching empty space.
    rim = np.zeros_like(solid)
    padded = np.pad(solid, 1)
    for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2)):
        rim |= ~padded[dy : dy + ART, dx : dx + ART]
    art[solid & rim, :3] = OUTLINE
    return Image.fromarray(art, "RGBA")


def checkerboard(light=(255, 255, 255), dark=(204, 204, 204), square=2) -> Image.Image:
    y, x = np.mgrid[0:ART, 0:ART]
    board = np.where((((x // square) + (y // square)) % 2 == 0)[..., None], light, dark)
    return Image.fromarray(board.astype(np.uint8), "RGB").convert("RGBA")


def gradient() -> Image.Image:
    y, x = np.mgrid[0:ART, 0:ART] / (ART - 1)
    board = np.dstack([90 + 120 * x, 150 + 60 * y, 220 - 80 * x, np.ones_like(x)])
    board[..., 3] = 255
    return Image.fromarray(board.astype(np.uint8), "RGBA")


def painted(background: Image.Image, art: Image.Image, seed: int) -> Image.Image:
    """``art`` over ``background``, blown up, blurred and grained like a render."""
    scene = background.copy()
    scene.alpha_composite(art)
    big = scene.convert("RGB").resize((ART * BLOCK, ART * BLOCK), Image.Resampling.NEAREST)
    soft = np.array(big.filter(ImageFilter.GaussianBlur(1.2))).astype(np.int16)
    soft += np.random.default_rng(seed).integers(-5, 6, soft.shape, dtype=np.int16)
    return Image.fromarray(soft.clip(0, 255).astype(np.uint8), "RGB")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    art = sprite()
    white = Image.new("RGBA", (ART, ART), (255, 255, 255, 255))
    for seed, (name, background) in enumerate(
        (("on-white", white), ("on-checker", checkerboard()), ("on-gradient", gradient()))
    ):
        target = OUT / f"fox-{name}.png"
        painted(background, art, seed).save(target)
        print(f"wrote {target.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
