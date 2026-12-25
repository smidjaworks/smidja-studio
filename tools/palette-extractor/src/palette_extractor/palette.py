"""Reading a palette out of images, and writing it as JSON.

The steps: gather the pixels at or above the alpha threshold, snap them to the
depth, reduce the distinct colours to the palette with the method, snap the
palette again (a method's averages fall between levels), give each colour the
pixels closest to it, and order the result.
"""

from __future__ import annotations

import colorsys
import json
import os
import time
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

from .depth import Depth, depth_of, pack, snap, to_levels
from .images import SORTS, find_images
from .quantize import METHODS, distinct, nearest, reduce
from .roles import assign_roles

SCHEMA_ID = "https://smidja.studio/schema/palette-extractor/1/palette.schema.json"
SCHEMA_VERSION = 1

ORDERS = ("count", "importance", "luminance", "hue")
# fold: the colours that cover the images best, small bright ones melting into their
# neighbours. keep: read a wider palette and keep the most important colours, so an
# accent (eyes, a gem) is one of them.
ACCENTS = ("fold", "keep")
# With accents kept, this many colours (or three times the count, if more) are read
# before the most important are kept: enough for a 3% accent to be a colour of its own.
KEEP_WIDE = 16
MAX_COLORS = 256
DEFAULT_COLORS = 16
DEFAULT_METHOD = "median-cut"
DEFAULT_DEPTH = 24
# Half transparent and above counts. A cutout's soft edge is a blend of the
# figure and whatever was behind it, so its faintest pixels would add colours
# the figure does not have.
DEFAULT_ALPHA_THRESHOLD = 128

# A colour whose saturation is below this sorts with the greys under --order hue,
# so near-greys do not scatter among the hues by a hue they barely have.
GREY_SATURATION = 0.08

# The swatch: square cells, at most this many to a row.
SWATCH_CELL = 32
SWATCH_COLUMNS = 16


@dataclass(frozen=True)
class Colour:
    """One palette entry: its colour, its levels at the depth and the pixels it covers."""

    rgb: tuple[int, int, int]
    levels: tuple[int, int, int]
    packed: int
    pixels: int
    share: float
    # Filled in by roles.assign_roles once every colour's share is known.
    role: str = "detail"
    importance: float = 0.0

    @property
    def hex(self) -> str:
        return "#{:02x}{:02x}{:02x}".format(*self.rgb)


@dataclass(frozen=True)
class Palette:
    """The colours read out of a set of images, in order."""

    colours: list[Colour]
    depth: Depth
    pixels: int
    distinct: int


@dataclass(frozen=True)
class Source:
    """One image read: its name for the manifest, its size and its counted pixels."""

    file: str
    width: int
    height: int
    pixels: np.ndarray


def check_settings(
    *,
    colors: int,
    method: str,
    depth: int,
    alpha_threshold: int,
    order: str,
    accents: str = "fold",
) -> None:
    """Raise ValueError on a setting out of range, before any image is opened."""
    if not 1 <= colors <= MAX_COLORS:
        raise ValueError(f"colors must be 1 to {MAX_COLORS}")
    if method not in METHODS:
        raise ValueError(f"method must be one of {', '.join(METHODS)}")
    depth_of(depth)
    if not 0 <= alpha_threshold <= 255:
        raise ValueError("alpha threshold must be 0 to 255")
    if order not in ORDERS:
        raise ValueError(f"order must be one of {', '.join(ORDERS)}")
    if accents not in ACCENTS:
        raise ValueError(f"accents must be one of {', '.join(ACCENTS)}")


def counted_pixels(
    image: Image.Image, alpha_threshold: int = DEFAULT_ALPHA_THRESHOLD
) -> np.ndarray:
    """The RGB of every pixel whose alpha is at least ``alpha_threshold``, as (N, 3) uint8."""
    rgba = np.asarray(image.convert("RGBA")).reshape(-1, 4)
    return rgba[rgba[:, 3] >= alpha_threshold, :3]


def extract_palette(
    images: Iterable[Image.Image | np.ndarray],
    *,
    colors: int = DEFAULT_COLORS,
    method: str = DEFAULT_METHOD,
    depth: int = DEFAULT_DEPTH,
    alpha_threshold: int = DEFAULT_ALPHA_THRESHOLD,
    order: str = "count",
    accents: str = "fold",
) -> Palette:
    """One palette shared by ``images`` (Pillow images, or (N, 3) arrays of counted pixels).

    ``accents="keep"`` reads a wider palette and keeps the ``colors`` most important,
    so a small bright colour survives; ``exact`` keeps every colour either way.
    """
    check_settings(
        colors=colors, method=method, depth=depth, alpha_threshold=alpha_threshold,
        order=order, accents=accents,
    )  # fmt: skip
    pixels = _gather(images, alpha_threshold)
    if len(pixels) == 0:
        raise ValueError(
            f"no pixel has alpha {alpha_threshold} or more; lower --alpha-threshold to count them"
        )
    target = depth_of(depth)
    colours, counts = distinct(snap(pixels, target))
    chosen = _chosen(colours, counts, colors, method, target, accents)
    entries = assign_roles(_entries(colours, counts, chosen, target))
    return Palette(_ordered(entries, order), target, int(counts.sum()), len(colours))


def _chosen(
    colours: np.ndarray, counts: np.ndarray, size: int, method: str, depth: Depth, accents: str
) -> np.ndarray:
    """The palette's colours: ``size`` read straight, or the most important of a wider read."""
    wide = min(MAX_COLORS, max(KEEP_WIDE, 3 * size))
    if accents == "fold" or method == "exact" or len(colours) <= size:
        return _reduced(colours, counts, size, method, depth)
    read = assign_roles(
        _entries(colours, counts, _reduced(colours, counts, wide, method, depth), depth)
    )
    kept = sorted(read, key=lambda c: (-c.importance, -c.pixels, c.hex))[:size]
    return np.array([c.rgb for c in kept], dtype=np.uint8)


def _reduced(
    colours: np.ndarray, counts: np.ndarray, size: int, method: str, depth: Depth
) -> np.ndarray:
    """At most ``size`` colours by ``method``, snapped to the depth, each once."""
    return np.unique(snap(reduce(colours, counts, size, method), depth), axis=0)


def _gather(images: Iterable[Image.Image | np.ndarray], alpha_threshold: int) -> np.ndarray:
    """Every image's counted pixels in one (N, 3) array."""
    parts = [
        counted_pixels(image, alpha_threshold) if isinstance(image, Image.Image) else image
        for image in images
    ]
    if not parts:
        raise ValueError("no images to read a palette from")
    return np.concatenate(parts).astype(np.uint8)


def _entries(
    colours: np.ndarray, counts: np.ndarray, chosen: np.ndarray, depth: Depth
) -> list[Colour]:
    """A :class:`Colour` per chosen colour some pixel is closest to."""
    covered = np.bincount(nearest(colours, chosen), weights=counts, minlength=len(chosen))
    total = int(counts.sum())
    levels = to_levels(chosen, depth)
    entries = []
    for rgb, level, pixels in zip(chosen, levels, covered.astype(np.int64), strict=True):
        if pixels == 0:
            continue
        triple = (int(level[0]), int(level[1]), int(level[2]))
        entries.append(
            Colour(
                rgb=(int(rgb[0]), int(rgb[1]), int(rgb[2])),
                levels=triple,
                packed=pack(triple, depth),
                pixels=int(pixels),
                share=round(int(pixels) / total, 4),
            )
        )
    return entries


def _ordered(entries: list[Colour], order: str) -> list[Colour]:
    """``entries`` in the order named; ties fall back to the hex code, so it is stable."""
    if order == "count":
        return sorted(entries, key=lambda c: (-c.pixels, c.hex))
    if order == "importance":
        return sorted(entries, key=lambda c: (-c.importance, -c.pixels, c.hex))
    if order == "luminance":
        return sorted(entries, key=lambda c: (luminance(c.rgb), c.hex))
    return sorted(entries, key=lambda c: (*_hue_key(c.rgb), c.hex))


def luminance(rgb: tuple[int, int, int]) -> float:
    """Relative luminance (Rec. 709 weights over linear light), 0 black to 1 white."""
    linear = [_linear(channel / 255) for channel in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _linear(value: float) -> float:
    """One sRGB channel, 0-1, as linear light."""
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _hue_key(rgb: tuple[int, int, int]) -> tuple[int, float, float]:
    """Greys first, dark to light; then round the colour wheel from red, dark to light."""
    hue, lightness, saturation = colorsys.rgb_to_hls(*(channel / 255 for channel in rgb))
    if saturation < GREY_SATURATION or lightness in (0.0, 1.0):
        return (0, 0.0, lightness)
    return (1, hue, lightness)


def swatch(palette: Palette) -> Image.Image:
    """The palette as a strip of squares, in its order, up to 16 to a row."""
    count = len(palette.colours)
    columns = min(count, SWATCH_COLUMNS)
    rows = -(-count // columns)
    image = Image.new("RGBA", (columns * SWATCH_CELL, rows * SWATCH_CELL), (0, 0, 0, 0))
    for index, colour in enumerate(palette.colours):
        left = (index % columns) * SWATCH_CELL
        top = (index // columns) * SWATCH_CELL
        image.paste((*colour.rgb, 255), (left, top, left + SWATCH_CELL, top + SWATCH_CELL))
    return image


def schema() -> dict:
    """The JSON Schema every palette file follows."""
    return json.loads(schema_text())


def schema_text() -> str:
    """The JSON Schema every palette file follows, as the text the package ships."""
    return (files("palette_extractor") / "schema" / "palette.schema.json").read_text(
        encoding="utf-8"
    )


def build_manifest(
    palette: Palette,
    *,
    name: str,
    source: Path,
    images: list[Source],
    skipped: list[str],
    settings: dict,
    swatch_file: str | None,
) -> dict:
    """The palette file's contents, as the schema says."""
    return {
        "$schema": SCHEMA_ID,
        "version": SCHEMA_VERSION,
        "name": name,
        "source": source.as_posix(),
        "settings": settings,
        "depth": {
            "bits": palette.depth.bits,
            "name": palette.depth.name,
            "channels": list(palette.depth.channels),
        },
        "pixels": palette.pixels,
        "distinct": palette.distinct,
        "count": len(palette.colours),
        "colors": [_colour_entry(index, c) for index, c in enumerate(palette.colours)],
        "images": [
            {"file": s.file, "width": s.width, "height": s.height, "pixels": len(s.pixels)}
            for s in images
        ],
        "skipped": skipped,
        "swatch": swatch_file,
    }


def _colour_entry(index: int, colour: Colour) -> dict:
    return {
        "index": index,
        "hex": colour.hex,
        "rgb": list(colour.rgb),
        "levels": list(colour.levels),
        "packed": colour.packed,
        "pixels": colour.pixels,
        "share": colour.share,
        "role": colour.role,
        "importance": colour.importance,
    }


def read_sources(
    input: str | Path,
    *,
    alpha_threshold: int = DEFAULT_ALPHA_THRESHOLD,
    recursive: bool = False,
    sort: str = "natural",
    on_progress: Callable[[int, int], None] | None = None,
) -> tuple[list[Source], list[str]]:
    """The images ``input`` names (one file, or a folder's) and the files that would not open."""
    input = Path(input)
    if input.is_file():
        paths, base = [input], input.parent
    else:
        paths, base = find_images(input, recursive=recursive, sort=sort), input
    sources, skipped = [], []
    for done, path in enumerate(paths, 1):
        name = path.relative_to(base).as_posix()
        try:
            with Image.open(path) as image:
                image.load()
                sources.append(
                    Source(name, image.width, image.height, counted_pixels(image, alpha_threshold))
                )
        except (UnidentifiedImageError, OSError):
            skipped.append(name)
        if on_progress:
            on_progress(done, len(paths))
    return sources, skipped


def write_palette(
    input: str | Path,
    output: str | Path,
    *,
    colors: int = DEFAULT_COLORS,
    method: str = DEFAULT_METHOD,
    depth: int = DEFAULT_DEPTH,
    alpha_threshold: int = DEFAULT_ALPHA_THRESHOLD,
    order: str = "count",
    accents: str = "fold",
    swatch_png: bool = False,
    recursive: bool = False,
    sort: str = "natural",
    dry_run: bool = False,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Read one palette from an image or a folder of images and write it to ``output``.

    Returns what was (or with ``dry_run`` would be) written. ``swatch_png`` also
    writes the palette as squares, ``output`` with ``.png`` for ``.json``; a
    ``ValueError`` when that is one of the pictures read.
    """
    input, output = Path(input), Path(output)
    check_settings(
        colors=colors, method=method, depth=depth, alpha_threshold=alpha_threshold,
        order=order, accents=accents,
    )  # fmt: skip
    if sort not in SORTS:
        raise ValueError(f"sort must be one of {', '.join(SORTS)}")
    swatch_path = output.with_suffix(".png") if swatch_png else None
    if swatch_path is not None:
        _refuse_a_picture_read(swatch_path, input, recursive=recursive)
    sources, skipped = read_sources(
        input, alpha_threshold=alpha_threshold, recursive=recursive, sort=sort,
        on_progress=on_progress,
    )  # fmt: skip
    if not sources:
        raise ValueError(f"no images could be read in {input}")
    palette = extract_palette(
        [s.pixels for s in sources],
        colors=colors, method=method, depth=depth, alpha_threshold=alpha_threshold, order=order,
        accents=accents,
    )  # fmt: skip
    settings = {
        "colors": colors, "method": method, "depth": depth, "alpha_threshold": alpha_threshold,
        "order": order, "accents": accents, "sort": sort, "recursive": recursive,
    }  # fmt: skip
    manifest = build_manifest(
        palette,
        name=input.stem if input.is_file() else input.resolve().name,
        source=input.resolve(),
        images=sources,
        skipped=skipped,
        settings=settings,
        swatch_file=swatch_path.name if swatch_path else None,
    )
    if not dry_run:
        _write(output, manifest, swatch(palette) if swatch_path else None, swatch_path)
    return manifest


def _refuse_a_picture_read(swatch_path: Path, input: Path, *, recursive: bool) -> None:
    """The swatch never replaces a picture the palette is made from, whatever was forced."""
    if not swatch_path.is_file():
        return
    read = [input] if input.is_file() else find_images(input, recursive=recursive)
    if any(swatch_path.samefile(path) for path in read):
        raise ValueError(
            f"the swatch would replace {swatch_path}, a picture the palette is read from; "
            "pick another output"
        )


def _write(
    output: Path, manifest: dict, picture: Image.Image | None, picture_path: Path | None
) -> None:
    """The JSON (written whole, then moved into place) and the swatch beside it."""
    _write_atomic(output, (json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    if picture is not None and picture_path is not None:
        picture.save(picture_path)


def _write_atomic(path: Path, data: bytes) -> None:
    """Whole or not at all, as workbench-core's ``write_atomic_bytes`` (see CONTRIBUTING's copies
    that stay): a temp name per write, fsync, a short retry, the temp removed on any failure."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with open(tmp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        # Windows refuses os.replace while another replace of the same target is in flight.
        for attempt in range(10):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.01 * (attempt + 1))
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
