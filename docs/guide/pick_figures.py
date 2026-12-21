"""The pick page's figures: what pick-frames keeps of a clip, before and after skipping blur,
drawn as strips into figures/. For another clip, choose CLOSE and
CLOSE_FRAMES again.

Real picks, never drawn by hand. Extract the clip's frames first, then run this with
frame-picker's environment, from the repository's root:

    uv run --project tools/frame-extractor extract-frames path/to/clip.mp4 -o out/fox
    uv run --project tools/frame-picker python docs/guide/pick_figures.py out/fox
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from frame_picker import pick_frames

FIGURES = Path(__file__).parent / "figures"
THUMB = 150  # each pick's tile, square
LABEL = 22  # the strip of words under each tile
CLOSE = (150, 60, 470, 380)  # the head and ears, where blur shows, in the clip's 640 px frame
CLOSE_FRAMES = (40, 45)  # mid-move and the first sharp frame after it


def strip(frames: list[tuple[Path, str]], tile: int) -> Image.Image:
    """The pictures side by side, each with its words under it."""
    font = ImageFont.load_default(size=14)
    sheet = Image.new("RGB", (tile * len(frames), tile + LABEL), "white")
    draw = ImageDraw.Draw(sheet)
    for at, (path, words) in enumerate(frames):
        with Image.open(path) as opened:
            sheet.paste(opened.convert("RGB").resize((tile, tile), Image.LANCZOS), (at * tile, 0))
        draw.text((at * tile + tile // 2, tile + 4), words, fill="black", font=font, anchor="mt")
    return sheet


def picks_strip(folder: Path, out: str, *, skip_blur: bool = False) -> list[int]:
    """What the pick page suggests on the page's own knobs, drawn as a strip into ``out``."""
    picks = pick_frames(folder, unique=True, skip_blur=skip_blur)
    tiles = [(p.path, f"frame {p.index} · blur {p.stats.blur:.2f}") for p in picks]
    strip(tiles, THUMB).save(FIGURES / out, optimize=True)
    return [p.index for p in picks]


def close_up(folder: Path, out: str) -> None:
    paths = sorted(folder.glob("*.png"))
    crops = []
    for index in CLOSE_FRAMES:
        crop = FIGURES / f".{index}.png"
        with Image.open(paths[index]) as opened:
            opened.convert("RGB").crop(CLOSE).save(crop)
        crops.append((crop, f"frame {index}"))
    strip(crops, CLOSE[2] - CLOSE[0]).save(FIGURES / out, optimize=True)
    for crop, _ in crops:
        crop.unlink()


def main(folder: Path) -> None:
    print("keep first:", picks_strip(folder, "pick-fox-first.png"))
    print("skip blurred:", picks_strip(folder, "pick-fox-skip-blur.png", skip_blur=True))
    close_up(folder, "pick-fox-close.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
