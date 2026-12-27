"""Turning the mask into files.

This is the glue: it reads an image (or a folder of them), asks :mod:`mask`
which pixels are background, writes the result out as RGBA PNGs, and reports
what it did.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .color import RGB, border_flatness, sample_background, sample_checker, to_hex
from .earlier import refuse_source, take_out_earlier
from .grid import Grid, detect_grid, from_cells, grid_of_size, to_cells
from .images import find_images
from .mask import (
    DEFAULT_HALO_TOLERANCE,
    DEFAULT_HALO_WIDTH,
    DEFAULT_OUTLINE_DARK,
    DEFAULT_OUTLINE_GAP,
    DEFAULT_TOLERANCE,
    background_mask,
    checker_mask,
    outline_mask,
    restroke,
    unmix,
)
from .mask import defringe as mask_defringe

DEFAULT_DEFRINGE = 2

# How the background is told from the sprite. smooth is the original key, made
# for anti-aliased pictures; the rest never fade a pixel, which is what pixel art
# needs, and differ in what they call background.
METHODS = ("smooth", "pixel", "checker", "outline", "halo")
DEFAULT_METHOD = "smooth"

# A key is one colour, a checkerboard's two, or none for outline.
Key = RGB | tuple[RGB, RGB] | None


def _one_colour(color: Key) -> RGB:
    """The one colour a smooth, flood or halo key takes (``_check_knobs`` has asked)."""
    if color is None or len(color) != 3:
        raise ValueError("this method keys one colour")
    return color


def _two_colours(color: Key) -> tuple[RGB, RGB]:
    """The two colours a checker key takes."""
    if color is None or len(color) != 2:
        raise ValueError("a checker keys two colours")
    return color


DEFAULT_DIR = Path("cutouts")
MANIFEST = "manifest.json"


@dataclass
class Cutout:
    """One image with its background gone, and what that cost."""

    image: Image.Image
    color: Key
    removed: int  # pixels taken all the way to transparent
    softened: int  # pixels left partly transparent
    path: Path | None = None  # what it was read from
    output: Path | None = None  # where it was (or would be) written
    # With a sampled key: the share of the border off its main colour (0 is flat).
    border_off: float | None = None
    method: str = DEFAULT_METHOD
    grid: Grid | None = None  # the grid the picture was snapped to, if any
    repainted: int = 0  # halo pixels given a sprite colour
    # With smooth: the cell of a pixel grid the picture looks drawn on, a hint
    # that a hard method would serve it better.
    blocky: int | None = None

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


def _is_pair(color: Key) -> bool:
    return isinstance(color, tuple) and len(color) == 2 and isinstance(color[0], tuple)


def _check_knobs(
    method: str,
    color: Key,
    *,
    soft: int,
    despill: bool,
    defringe: int,
    edges: bool,
    grid: Grid | int | str | None,
) -> None:
    """Refuse a setting the method would quietly ignore."""
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}; choose one of {', '.join(METHODS)}")
    _check_smooth_only(method, soft, despill, defringe, grid)
    _check_color_for(method, color, edges)


def _check_smooth_only(
    method: str, soft: int, despill: bool, defringe: int, grid: Grid | int | str | None
) -> None:
    if method != "smooth":
        for name, value in (("soft", soft), ("despill", despill), ("defringe", defringe)):
            if value:
                raise ValueError(f"{name} only applies to the smooth method, not {method}")
    elif grid is not None:
        raise ValueError("a grid only applies to the pixel, checker, outline and halo methods")


def _check_color_for(method: str, color: Key, edges: bool) -> None:
    if method == "outline":
        if color is not None:
            raise ValueError("the outline method keys no colour; leave it out")
        if not edges:
            raise ValueError("the outline method always works from the edge")
    elif method == "checker":
        if not _is_pair(color):
            raise ValueError("the checker method needs the checkerboard's two colours")
    elif color is None or _is_pair(color):
        raise ValueError(f"the {method} method needs one colour")


def resolve_grid(rgba: np.ndarray, grid: Grid | int | str | None) -> Grid | None:
    """``grid`` as a ``Grid``: ``"auto"`` detects one (or None), a number is a cell size, its
    cells starting where the picture's edges say."""
    if grid is None or isinstance(grid, Grid):
        return grid
    if grid == "auto":
        return detect_grid(rgba)
    if isinstance(grid, int) and not isinstance(grid, bool) and grid >= 1:
        # A one-pixel grid is no grid: every pixel is its own cell already.
        return None if grid == 1 else grid_of_size(rgba, grid)
    raise ValueError(f"grid must be 'auto' or a cell size of at least 1, not {grid!r}")


def remove_background(
    image: Image.Image,
    color: Key,
    *,
    method: str = DEFAULT_METHOD,
    tolerance: int = DEFAULT_TOLERANCE,
    soft: int = 0,
    despill: bool = False,
    edges: bool = True,
    defringe: int | None = None,
    grid: Grid | int | str | None = None,
    halo_width: int = DEFAULT_HALO_WIDTH,
    halo_tolerance: int = DEFAULT_HALO_TOLERANCE,
    outline_dark: int = DEFAULT_OUTLINE_DARK,
    outline_gap: int = DEFAULT_OUTLINE_GAP,
) -> Cutout:
    """Erase the background from ``image``, returning a new RGBA image.

    ``method`` picks how (see ``METHODS``). ``color`` is the key: one colour,
    the checker method's two, or None for outline. By default only background
    connected to the border of the image goes; pass ``edges=False`` to take
    every matching pixel wherever it sits. ``defringe`` is how many rows of kept
    pixels along the cut get the background's tint taken back out; None is 2
    for smooth and 0 for the rest, which refuse any other value.

    The methods other than smooth never fade a pixel: each one is kept as it
    was or cleared. ``grid`` -- ``"auto"``, a cell size, or a ``Grid`` -- first
    snaps the picture to the pixel grid it was drawn on, one flat colour per
    cell, and keys the cells; the result is still the original size. The
    halo's width then counts in cells, which is to say in art pixels.
    """
    if defringe is None:
        defringe = DEFAULT_DEFRINGE if method == "smooth" else 0
    if defringe < 0:
        raise ValueError("defringe must be >= 0")
    _check_knobs(
        method, color, soft=soft, despill=despill, defringe=defringe, edges=edges, grid=grid
    )

    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    if method == "smooth":
        return _smooth(
            rgba,
            _one_colour(color),
            tolerance=tolerance,
            soft=soft,
            despill=despill,
            edges=edges,
            defringe=defringe,
        )

    snapped = resolve_grid(rgba, grid)
    work = to_cells(rgba, snapped) if snapped else rgba.copy()
    if method == "outline":
        keep = outline_mask(work, dark=outline_dark, gap=outline_gap)
    elif method == "checker":
        keep = checker_mask(work, _two_colours(color), tolerance=tolerance, edges=edges)
    else:
        keep = background_mask(work, _one_colour(color), tolerance=tolerance, edges=edges)

    work[..., 3] = np.where(keep > 0, work[..., 3], 0)
    touched = np.zeros(work.shape[:2], dtype=bool)
    if method == "halo":
        before = work[..., :3].copy()
        work[..., :3], _ = restroke(
            work[..., :3],
            work[..., 3],
            _one_colour(color),
            width=halo_width,
            tolerance=halo_tolerance,
        )
        touched = (work[..., :3] != before).any(axis=2)
    out = from_cells(work, snapped, image.size) if snapped else work
    # Counted at full size, so a repainted cell counts as the pixels it covers.
    repainted = from_cells(touched, snapped, image.size) if snapped else touched

    gone = (out[..., 3] == 0) & (rgba[..., 3] > 0)
    return Cutout(
        image=Image.fromarray(out, mode="RGBA"),
        color=color,
        removed=int(np.count_nonzero(gone)),
        softened=0,
        method=method,
        grid=snapped,
        repainted=int(np.count_nonzero(repainted)),
    )


def _smooth(
    rgba: np.ndarray,
    color: RGB,
    *,
    tolerance: int,
    soft: int,
    despill: bool,
    edges: bool,
    defringe: int,
) -> Cutout:
    """The original key: fades where a pixel is part background, and clears the tint."""
    keep = background_mask(rgba, color, tolerance=tolerance, soft=soft, edges=edges)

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


def sample_key(
    image: Image.Image,
    method: str = DEFAULT_METHOD,
    *,
    color: RGB | None = None,
    border: int = 1,
    sample_from: str = "all",
) -> Key:
    """The key ``method`` wants for ``image``: the named colour, or one read off the border
    (``sample_from``: all of it, or its top alone).

    checker samples its two colours and outline keys none, so a named colour is
    refused for both rather than dropped.
    """
    if method in ("checker", "outline"):
        if color is not None:
            raise ValueError(f"the {method} method takes no colour; leave it out")
        return sample_checker(image, border=max(2, border)) if method == "checker" else None
    if color is not None:
        return color
    return sample_background(image, border=border, sample_from=sample_from)


def default_output(source: Path) -> Path:
    """``cutouts/<name>.png`` for a picture, ``cutouts/<folder>`` for a folder."""
    if source.is_file():
        return DEFAULT_DIR / f"{source.stem}.png"
    return DEFAULT_DIR / source.resolve().name


def plan(
    source: str | Path, output: str | Path | None = None, *, recursive: bool = False
) -> list[tuple[Path, Path]]:
    """Pair every input file with where its cutout goes.

    A single image becomes ``cutouts/<name>.png``; a folder becomes the folder
    ``cutouts/<folder name>`` of them, keeping the subfolder structure when the walk
    was recursive so two ``idle.png`` files in different animations cannot land on
    each other. Two images of one name in one folder (``idle.png``, ``idle.jpg``) are refused
    with a ValueError: their cutouts would be the same file. So is an ``output`` that would touch
    what is read.
    """
    source = Path(source)

    if source.is_file():
        if output is None:
            return [(source, default_output(source))]
        # -o may name the file or the folder to put it in; a name with no suffix is a folder,
        # there or not (a Path has already lost the slash it was typed with).
        target = Path(output)
        if target.is_dir() or not target.suffix:
            target = target / f"{source.stem}.png"
        if target.is_file() and target.samefile(source):
            raise ValueError(
                f"the cutout would replace {target}, the picture it is cut from; "
                "pick another output"
            )
        return [(source, target)]

    out_dir = Path(output) if output else default_output(source)
    pairs = []
    for path in find_images(source, recursive=recursive):
        rel = path.relative_to(source).parent
        pairs.append((path, out_dir / rel / f"{path.stem}.png"))
    _refuse_shared_targets(pairs, source)
    refuse_source(source, out_dir, [path for path, _ in pairs], [target for _, target in pairs])
    return pairs


def _refuse_shared_targets(pairs: list[tuple[Path, Path]], source: Path) -> None:
    """Every cutout is a PNG named after its image, so ``idle.png`` and ``idle.jpg``
    would land on one file and the second would silently replace the first."""
    seen: dict[Path, Path] = {}
    for path, target in pairs:
        first = seen.setdefault(target, path)
        if first != path:
            raise ValueError(
                f"{first.relative_to(source)} and {path.relative_to(source)} would both be "
                f"written to {target}; rename one of them"
            )


def _refuse_existing(output: Path) -> None:
    if output.is_dir():
        if any(output.iterdir()):
            raise FileExistsError(
                f"{output} is not empty; pass --force to replace what the last run left there"
            )
    elif output.exists():
        raise FileExistsError(f"{output} already exists; pass --force to overwrite it")


def _cut_one(
    path: Path,
    target: Path,
    color: RGB | None,
    border: int,
    sample_from: str,
    dry_run: bool,
    options: dict,
) -> Cutout:
    """Cut one image and, unless it is a dry run, save the result at ``target``."""
    with Image.open(path) as opened:
        image = opened.convert("RGBA")

    method = options.get("method", DEFAULT_METHOD)
    key = sample_key(image, method, color=color, border=border, sample_from=sample_from)
    cutout = remove_background(image, key, **options)
    # A busy border is news for a key sampled off it; outline samples nothing.
    if color is None and method in ("smooth", "pixel", "halo"):
        flat, _ = border_flatness(image, border=max(2, border), sample_from=sample_from)
        cutout.border_off = round(1 - flat, 3)
    if method == "smooth":
        found = detect_grid(np.asarray(image))
        cutout.blocky = found.cell if found else None
    cutout.path = path
    cutout.output = target

    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        cutout.image.save(target)
    return cutout


def cut_out(
    source: str | Path,
    output: str | Path | None = None,
    *,
    color: RGB | None = None,
    border: int = 1,
    sample_from: str = "all",
    recursive: bool = False,
    dry_run: bool = False,
    force: bool = False,
    on_replaced: Callable[[int], None] | None = None,
    on_done: Callable[[Cutout], None] | None = None,
    **options,
) -> list[Cutout]:
    """Cut the background out of a file or a folder of them. A folder gets a ``manifest.json``
    beside its cutouts.

    With ``color`` left as None each image is keyed on its own sampled border
    colour, so a batch of mismatched captures still comes out right. The rest
    of ``options`` go to ``remove_background``, ``method`` among them.

    Without ``force`` a picture already there, or a folder's output folder that is
    not empty, is a FileExistsError and nothing is written. With it, the cutouts an
    earlier run wrote into a folder's output (as its manifest lists them) are removed
    once the new ones are written, and no other file; ``on_replaced`` is given how many
    went (in a dry run, would go).
    """
    source = Path(source)
    if not source.exists():
        raise FileNotFoundError(f"no such file or folder: {source}")

    pairs = plan(source, output, recursive=recursive)
    if not pairs:
        raise ValueError(f"no images found in {source}")

    # A folder's cutouts share one folder, which is theirs alone; a picture's is one file.
    into = pairs[0][1] if source.is_file() else Path(output or default_output(source))
    if not (dry_run or force):
        _refuse_existing(into)

    results = []
    for path, target in pairs:
        cutout = _cut_one(path, target, color, border, sample_from, dry_run, options)
        results.append(cutout)
        if on_done is not None:
            on_done(cutout)
    if source.is_dir() and force:
        kept = [path for pair in pairs for path in pair]
        gone = take_out_earlier(source, into, kept, dry_run=dry_run)
        if on_replaced is not None:
            on_replaced(gone)
    if source.is_dir() and not dry_run:
        settings: dict[str, object] = {
            "color": _named(color),
            "border": border,
            "sample_from": sample_from,
        }
        settings |= {name: _cell_of(value) for name, value in options.items()}
        text = json.dumps(_manifest(source, into, settings, results), indent=2)
        (into / MANIFEST).write_text(text, encoding="utf-8", newline="\n")
    return results


def _manifest(
    source: Path, output: Path, settings: dict[str, object], cutouts: Sequence[Cutout]
) -> dict[str, object]:
    return {
        "source": {"dir": _seen_from(source, output), "count": len(cutouts)},
        "settings": settings,
        "files": [_entry(source, output, cutout) for cutout in cutouts],
    }


def _entry(source: Path, output: Path, cutout: Cutout) -> dict[str, object]:
    assert cutout.path is not None and cutout.output is not None
    return {
        "source": cutout.path.relative_to(source).as_posix(),
        "file": cutout.output.relative_to(output).as_posix(),
        "color": _named(cutout.color),
        "grid": _cell_of(cutout.grid),
        "removed": cutout.removed,
        "softened": cutout.softened,
        "repainted": cutout.repainted,
    }


def _named(color: Key) -> str | list[str] | None:
    """A key as the manifest says it: ``#rrggbb``, a checkerboard's two, or None."""
    if color is None:
        return None
    if len(color) == 2:
        return [to_hex(one) for one in color]
    return to_hex(color)


def _cell_of(value: object) -> object:
    """A grid as its cell size; any other value as it is."""
    return value.cell if isinstance(value, Grid) else value


def _seen_from(folder: Path, output: Path) -> str:
    """The source folder as a path from the manifest's own folder (absolute across drives)."""
    try:
        return Path(os.path.relpath(folder.resolve(), output.resolve())).as_posix()
    except ValueError:
        return folder.resolve().as_posix()
