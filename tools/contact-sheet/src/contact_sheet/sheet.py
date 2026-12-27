"""Lay images out on one page, each with what made it written underneath.

A contact sheet is for looking, not for an engine: every image is scaled to fit
one square tile on a light ground, in a grid, with its prompt (wrapped to the
tile, at most three lines) and seed below -- or just the seed, its file name, or
nothing. ``compose`` does the drawing from records already in hand;
``write_contact_sheet`` reads a folder and writes the sheet and its manifest.
"""

from __future__ import annotations

import json
import os
import unicodedata
from bisect import bisect_right
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

from .captions import captions_of
from .images import find_images

CAPTIONS = ("auto", "prompt", "seed", "name", "none")
MAX_COLUMNS = 12
TILE_RANGE = (64, 1024)
DEFAULT_COLUMNS = 4
DEFAULT_TILE = 256

# The whole of the typeface Pillow's built-in font is a part of, with the letters that part lacks:
# the accented ones of Czech, Polish, German and the rest of Europe's. See fonts/README.md.
TYPEFACE = Path(__file__).with_name("fonts") / "Aileron-Regular.otf"

GAP = 16
PROMPT_LINES = 3
PAPER = (251, 250, 247)
INK = (40, 40, 40)
FAINT = (110, 110, 110)
FRAME = (221, 216, 204)


@dataclass
class Tile:
    """One image to lay out, and what to say about it."""

    file: Path
    prompt: str | None = None
    seed: int | None = None
    label: str | None = None  # what to call it, when the file name alone does not tell it apart

    @property
    def name(self) -> str:
        return self.label or self.file.name


def check_settings(columns: int, tile: int, caption: str) -> None:
    if not 1 <= columns <= MAX_COLUMNS:
        raise ValueError(f"columns must be 1 to {MAX_COLUMNS}")
    if not TILE_RANGE[0] <= tile <= TILE_RANGE[1]:
        raise ValueError(f"tile must be {TILE_RANGE[0]} to {TILE_RANGE[1]} pixels")
    if caption not in CAPTIONS:
        raise ValueError(f"caption must be one of {', '.join(CAPTIONS)}")


def resolve_caption(caption: str, tiles: list[Tile]) -> str:
    """``auto`` is the prompt when any image has one, else the file name."""
    if caption != "auto":
        return caption
    return "prompt" if any(t.prompt for t in tiles) else "name"


@lru_cache(maxsize=32)
def font_of(size: int) -> ImageFont.FreeTypeFont:
    """The sheet's typeface at ``size``. Its letters are placed by Pillow itself, not by the shaping
    library some systems have, so a sheet is the same wherever it is drawn."""
    return ImageFont.truetype(TYPEFACE, size, layout_engine=ImageFont.Layout.BASIC)


def fonts(tile: int) -> tuple[ImageFont.FreeTypeFont, ImageFont.FreeTypeFont, int]:
    """The words' font, the small print's, and how high a line of either is."""
    size = max(11, tile // 20)
    return font_of(size), font_of(max(10, size - 2)), size + 4


def _text_rows(caption: str) -> int:
    return {"prompt": PROMPT_LINES + 1, "seed": 1, "name": 1, "none": 0}[caption]


def _cell_height(tile: int, caption: str) -> int:
    """A tile and the caption lines under it."""
    _, _, line = fonts(tile)
    rows_text = _text_rows(caption)
    return tile + (8 + rows_text * line if rows_text else 0)


def sheet_size(count: int, *, columns: int, tile: int, caption: str) -> tuple[int, int]:
    """How big the sheet for ``count`` images is, without drawing it."""
    cell_h = _cell_height(tile, caption)
    cols = min(columns, max(1, count))
    rows = -(-count // cols) if count else 0
    return GAP + cols * (tile + GAP), GAP + rows * (cell_h + GAP)


def wrapped(text: str, font, width: int, lines: int) -> list[str]:
    """``text`` broken into at most ``lines`` lines no wider than ``width``; the
    last ends in an ellipsis when the text runs on, and a word wider than
    ``width`` on its own is cut short with one."""
    words, out, line = text.split(), [], ""
    for count, word in enumerate(words):
        if len(out) == lines:
            return _ran_on(out, font, width)
        trial = f"{line} {word}".strip()
        if font.getlength(trial) <= width:
            line = trial
            continue
        if line:
            out.append(line)
        line = word
        if font.getlength(word) > width:
            out.append(cut_short(word, font, width))
            line = ""
            if len(out) > lines or (len(out) == lines and count + 1 < len(words)):
                return _ran_on(out[:lines], font, width)
    if line and len(out) < lines:
        out.append(line)
    elif line:
        return _ran_on(out, font, width)
    return out


def _ran_on(out: list[str], font, width: int) -> list[str]:
    """``out`` with its last line ending in an ellipsis: there was more to say."""
    if not out[-1].endswith("…"):
        out[-1] = cut_short(out[-1] + "…", font, width)
    return out


def cut_short(text: str, font, width: int) -> str:
    """``text`` as it is when it fits ``width``, else shortened to end in an ellipsis."""
    if font.getlength(text) <= width:
        return text
    text = text.removesuffix("…")
    fits = bisect_right(
        range(len(text) + 1), width, key=lambda letters: font.getlength(text[:letters] + "…")
    )
    return text[: max(0, fits - 1)].rstrip() + "…"


def drawable(text: str) -> str:
    """``text`` in letters the typeface has. One it lacks is written plain when it has the plain
    one (without its accent, or as what it stands for): that is read, the box drawn for a missing
    letter is not. A letter of another script stays, and is that box."""
    return "".join(map(_drawable_letter, unicodedata.normalize("NFC", text)))


@lru_cache(maxsize=1024)
def _drawable_letter(letter: str) -> str:
    if unicodedata.combining(letter):
        return ""
    if _in_typeface(letter):
        return letter
    plain = [one for one in unicodedata.normalize("NFKD", letter) if not unicodedata.combining(one)]
    return "".join(plain) if plain and all(map(_in_typeface, plain)) else letter


def _in_typeface(letter: str) -> bool:
    """Whether the typeface draws ``letter`` as itself, not as the box of one it lacks."""
    return _drawn(letter) != _drawn("\uffff")


def _drawn(letter: str) -> bytes:
    canvas = Image.new("L", (64, 64))
    ImageDraw.Draw(canvas).text((8, 8), letter, font=font_of(32), fill=255)
    return canvas.tobytes()


def readable(tiles: list[Tile]) -> tuple[list[Tile], list[str]]:
    """The tiles whose file loads as an image, and the names of those that do not.

    Each is loaded, not just verified: ``verify`` also refuses a PNG whose chunk
    checksum is off, which loads and shows everywhere else.
    """
    good, bad = [], []
    for tile in tiles:
        try:
            with Image.open(tile.file) as opened:
                opened.load()
            good.append(tile)
        # Pillow reports a broken file as any of these, depending on where it breaks.
        except (OSError, SyntaxError, ValueError, UnidentifiedImageError):
            bad.append(tile.name)
    return good, bad


def compose(
    tiles: list[Tile],
    *,
    columns: int = DEFAULT_COLUMNS,
    tile: int = DEFAULT_TILE,
    caption: str = "auto",
    on_progress: Callable[[int, int], None] | None = None,
) -> Image.Image:
    """The sheet for ``tiles``, which must all open as images (see ``readable``)."""
    check_settings(columns, tile, caption)
    if not tiles:
        raise ValueError("there are no images to lay out")
    caption = resolve_caption(caption, tiles)
    font, small, line = fonts(tile)
    width, height = sheet_size(len(tiles), columns=columns, tile=tile, caption=caption)
    cols = min(columns, len(tiles))
    cell_h = _cell_height(tile, caption)
    sheet = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(sheet)
    for i, item in enumerate(tiles):
        x = GAP + (i % cols) * (tile + GAP)
        y = GAP + (i // cols) * (cell_h + GAP)
        with Image.open(item.file) as opened:
            picture = opened.convert("RGBA")
        picture.thumbnail((tile, tile))
        # Transparency is drawn on the paper, so a cutout reads as the shape it is.
        backing = Image.new("RGBA", (tile, tile), (*PAPER, 255))
        backing.alpha_composite(
            picture, ((tile - picture.width) // 2, (tile - picture.height) // 2)
        )
        sheet.paste(backing.convert("RGB"), (x, y))
        draw.rectangle((x - 1, y - 1, x + tile, y + tile), outline=FRAME)
        ty = y + tile + 8
        if caption == "prompt":
            said = drawable(item.prompt or "no prompt recorded")
            for text in wrapped(said, font, tile, PROMPT_LINES):
                draw.text((x, ty), text, font=font, fill=INK)
                ty += line
        if caption in ("prompt", "seed"):
            draw.text(
                (x, ty),
                f"seed {item.seed}" if item.seed is not None else "no seed",
                font=small,
                fill=FAINT,
            )
        if caption == "name":
            said = wrapped(drawable(item.name), small, tile, 1)[0]
            draw.text((x, ty), said, font=small, fill=FAINT)
        if on_progress is not None:
            on_progress(i + 1, len(tiles))
    return sheet


def build_manifest(
    tiles: list[Tile],
    skipped: list[str],
    *,
    sheet_file: str,
    size: tuple[int, int],
    source: str | None,
    settings: dict,
) -> dict:
    """What the sheet shows, in order, and what was left out."""
    return {
        "sheet": {"file": sheet_file, "width": size[0], "height": size[1]},
        "source": source,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "settings": settings,
        "count": len(tiles),
        "skipped": skipped,
        "images": [
            {"tile": i + 1, "file": t.name, "prompt": t.prompt, "seed": t.seed}
            for i, t in enumerate(tiles)
        ],
    }


def tiles_from_folder(
    folder: str | Path,
    *,
    manifest: str | Path | None = None,
    recursive: bool = False,
    sort: str = "natural",
) -> tuple[list[Tile], list[Path]]:
    """Every image in ``folder`` with its caption, called by its path in ``folder``, and the
    manifests the captions came from."""
    paths = find_images(folder, recursive=recursive, sort=sort)
    captions, sources = captions_of(paths, folder, manifest=manifest)
    tiles = [
        Tile(path, **captions.get(path, {}), label=path.relative_to(folder).as_posix())
        for path in paths
    ]
    return tiles, sources


def refuse_a_picture_read(output: Path, read: Iterable[Path]) -> None:
    """The sheet never replaces a picture it shows, whatever was forced: a sheet kept in the folder
    it was made from would show itself."""
    if output.is_file() and any(output.samefile(path) for path in read):
        raise ValueError(
            f"the sheet would replace {output}, a picture it is made from; pick another output"
        )


def write_contact_sheet(
    folder: str | Path,
    output: str | Path,
    *,
    columns: int = DEFAULT_COLUMNS,
    tile: int = DEFAULT_TILE,
    caption: str = "auto",
    manifest: str | Path | None = None,
    recursive: bool = False,
    sort: str = "natural",
    dry_run: bool = False,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Lay ``folder`` out on one sheet at ``output``, with a ``.json`` sidecar.

    A dry run reads the folder and the manifest and works out the sheet's size,
    and draws and writes nothing. An ``output`` whose sidecar would replace a manifest
    the captions are read from is a ``ValueError``.
    """
    check_settings(columns, tile, caption)
    output = Path(output)
    tiles, sources = tiles_from_folder(folder, manifest=manifest, recursive=recursive, sort=sort)
    if not tiles:
        raise ValueError(f"no images found in {folder}")
    refuse_a_picture_read(output, [one.file for one in tiles])
    sidecar = output.with_suffix(".json")
    if sidecar.resolve() in [source.resolve() for source in sources]:
        raise ValueError(
            f"{sidecar} is where the captions are read from, and the sheet's own json would "
            "replace it; pick another output"
        )
    tiles, skipped = readable(tiles)
    if not tiles:
        raise ValueError(f"none of the images in {folder} could be read")
    shown = resolve_caption(caption, tiles)
    size = sheet_size(len(tiles), columns=columns, tile=tile, caption=shown)
    result = build_manifest(
        tiles,
        skipped,
        sheet_file=output.name,
        size=size,
        source=seen_from(Path(folder), output.parent),
        settings={
            "columns": columns,
            "tile": tile,
            "caption": shown,
            "captions_from": _captions_from(sources, output.parent),
            "sort": sort,
            "recursive": recursive,
            "dry_run": dry_run,
        },
    )
    if dry_run:
        return result
    sheet = compose(tiles, columns=columns, tile=tile, caption=shown, on_progress=on_progress)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    sidecar.write_text(json.dumps(result, indent=2), encoding="utf-8", newline="\n")
    return result


def _captions_from(sources: list[Path], here: Path) -> str | list[str] | None:
    """The manifest the captions came from, or a list when several folders have one each."""
    seen = [seen_from(source, here) for source in sources]
    return seen if len(seen) > 1 else seen[0] if seen else None


def seen_from(path: Path, here: Path) -> str:
    """``path`` as a ``/``-separated path from ``here`` (the manifest's folder): relative, or
    absolute when no relative path reaches it (another drive). The same as sprite-packer's
    ``paths.folder_seen_from``, kept here since tools stand alone."""
    try:
        return Path(os.path.relpath(path.resolve(), here.resolve())).as_posix()
    except ValueError:
        return path.resolve().as_posix()
