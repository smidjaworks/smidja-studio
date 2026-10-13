"""Turning the mask into files.

This is the glue: it reads an image (or a folder of them), asks :mod:`mask`
which pixels are background, writes the result out as RGBA PNGs, and reports
what it did.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .color import RGB, border_flatness, sample_background
from .mask import DEFAULT_TOLERANCE, background_mask, unmix
from .mask import defringe as mask_defringe

DEFAULT_DEFRINGE = 2

# What counts as an image. Deliberately narrow: a stray .txt or .psd in the
# folder should be skipped rather than blow up half way through a batch.
SUFFIXES = frozenset(
    {".png", ".webp", ".gif", ".bmp", ".tga", ".jpg", ".jpeg", ".tif", ".tiff"}
)

DEFAULT_DIR = Path("cutouts")


@dataclass
class Cutout:
    """One image with its background gone, and what that cost."""

    image: Image.Image
    color: RGB
    removed: int  # pixels taken all the way to transparent
    softened: int  # pixels left partly transparent
    path: Path | None = None  # what it was read from
    output: Path | None = None  # where it was (or would be) written
    # With a sampled key: the share of the border off its main colour (0 is flat).
    border_off: float | None = None

    @property
    def size(self) -> tuple[int, int]:
        return self.image.size

    @property
    def total(self) -> int:
        return self.image.width * self.image.height

    @property
    def cleared(self) -> float:
        """Share of the image the key took, counting a fade as a fraction."""
        if not self.total:
            return 0.0
        return (self.removed + self.softened) / self.total


def remove_background(
    image: Image.Image,
    color: RGB,
    *,
    tolerance: int = DEFAULT_TOLERANCE,
    soft: int = 0,
    despill: bool = False,
    edges: bool = True,
    defringe: int = DEFAULT_DEFRINGE,
) -> Cutout:
    """Erase ``color`` from ``image``, returning a new RGBA image.

    By default only background connected to the border of the image goes; pass
    ``edges=False`` to take every matching pixel wherever it sits. ``defringe``
    is how many rows of kept pixels along the cut get the background's tint
    taken back out; 0 leaves them as the key found them.
    """
    if defringe < 0:
        raise ValueError("defringe must be >= 0")
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    keep = background_mask(
        rgba, color, tolerance=tolerance, soft=soft, edges=edges
    )

    was = rgba[..., 3].astype(np.float32)
    now = was * keep
    changed = now < was

    if despill:
        rgba[..., :3] = unmix(rgba[..., :3], now / 255.0, color, changed & (now > 0))
    if defringe:
        rgba[..., :3], now = mask_defringe(rgba[..., :3], was, now, color, defringe)
        changed = now < was
    rgba[..., 3] = np.rint(now).astype(np.uint8)

    return Cutout(
        image=Image.fromarray(rgba, mode="RGBA"),
        color=color,
        removed=int(np.count_nonzero(changed & (now <= 0))),
        softened=int(np.count_nonzero(changed & (now > 0))),
    )


def find_images(folder: str | Path, *, recursive: bool = False) -> list[Path]:
    """Every image in ``folder``, by name."""
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"not a directory: {folder}")

    walk = folder.rglob("*") if recursive else folder.iterdir()
    found = [p for p in walk if p.is_file() and p.suffix.lower() in SUFFIXES]
    return sorted(found, key=lambda p: str(p).lower())


def plan(
    source: str | Path, output: str | Path | None = None, *, recursive: bool = False
) -> list[tuple[Path, Path]]:
    """Pair every input file with where its cutout goes.

    A single image becomes ``cutouts/<name>.png``; a folder becomes a folder of
    them, keeping the subfolder structure when the walk was recursive so two
    ``idle.png`` files in different animations cannot land on each other.
    """
    source = Path(source)

    if source.is_file():
        if output is None:
            return [(source, DEFAULT_DIR / f"{source.stem}.png")]
        # -o may name the file or the folder to put it in.
        target = Path(output)
        if target.is_dir() or str(output).endswith(("/", "\\")):
            target = target / f"{source.stem}.png"
        return [(source, target)]

    out_dir = Path(output) if output else DEFAULT_DIR
    pairs = []
    for path in find_images(source, recursive=recursive):
        rel = path.relative_to(source).parent
        pairs.append((path, out_dir / rel / f"{path.stem}.png"))
    return pairs


def cut_out(
    source: str | Path,
    output: str | Path | None = None,
    *,
    color: RGB | None = None,
    border: int = 1,
    recursive: bool = False,
    dry_run: bool = False,
    force: bool = False,
    on_done: Callable[[Cutout], None] | None = None,
    **options,
) -> list[Cutout]:
    """Cut the background out of a file or a folder of them.

    With ``color`` left as None each image is keyed on its own sampled border
    colour, so a batch of mismatched captures still comes out right.
    """
    source = Path(source)
    if not source.exists():
        raise FileNotFoundError(f"no such file or folder: {source}")

    pairs = plan(source, output, recursive=recursive)
    if not pairs:
        raise ValueError(f"no images found in {source}")

    if not (dry_run or force):
        for _, target in pairs:
            if target.exists():
                raise FileExistsError(
                    f"{target} already exists; pass --force to overwrite it"
                )

    results = []
    for path, target in pairs:
        with Image.open(path) as opened:
            image = opened.convert("RGBA")

        key = color if color is not None else sample_background(image, border=border)
        cutout = remove_background(image, key, **options)
        if color is None:
            cutout.border_off = round(1 - border_flatness(image, border=max(2, border))[0], 3)
        cutout.path = path
        cutout.output = target

        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            cutout.image.save(target)

        results.append(cutout)
        if on_done is not None:
            on_done(cutout)
    return results
