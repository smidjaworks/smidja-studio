"""Chosen images out of the gallery: one zip, or a folder, with a manifest saying where each came from
(packed by workbench_export.bundle), or a contact sheet."""

from __future__ import annotations

import io
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TypedDict, cast

from sprite_workbench.web.errors import Invalid
from workbench_export.bundle import Bundled, bundle_folder, bundle_zip
from workbench_fs import current

from .. import clock

if TYPE_CHECKING:  # drawing a sheet is what loads them
    from PIL import Image

    from contact_sheet import Figure, FigureError, Tile
    from contact_sheet.lineup import Measured

# A render or a library entry, as the app's lists hold it.
SheetItem = Mapping[str, object]

# What the manifest keeps of an image or a library entry. Anything else (paths on
# this machine, thumbnails' cache keys) means nothing to whoever unpacks the export.
_KEPT_FIELDS = ("prompt", "label", "seed", "starred", "tags", "project", "kind", "created")


def _kept(items: list[dict]) -> list[dict]:
    return [
        {"file": item["file"], **{k: item[k] for k in _KEPT_FIELDS if k in item}} for item in items
    ]


def export_zip(items: list[dict], *, source: str) -> bytes:
    """A zip of the images in ``items`` plus a ``manifest.json``."""
    return bundle_zip(_kept(items), source=source, exported=clock.now())


def export_folder(items: list[dict], folder: str | Path, *, source: str) -> Bundled:
    """Copy the images and a manifest into ``folder`` (made if missing); a name already taken there
    is kept and the new file gets a number (workbench_export.bundle). What the page chose is
    checked here, so each no has its code; the lib's own ValueError is then only the folder that
    could not be made."""
    if not str(folder).strip():
        raise Invalid("export.no_target", "choose a folder to copy into")
    target = current().typed(str(folder))
    if target.exists() and not target.is_dir():
        raise Invalid("export.target_is_file", "{path} is a file, not a folder", path=target)
    if not any(Path(item["file"]).is_file() for item in items):
        raise Invalid("export.images_gone", "none of those images are on disk any more")
    try:
        return bundle_folder(_kept(items), target, source=source, exported=clock.now())
    except ValueError as exc:
        raise Invalid("export.target_unusable", "could not use {path}", path=target) from exc


class FigureTold(TypedDict, total=False):
    """What is told of a picture that stands in a line-up: its name, the rows its head and soles
    are at, and how tall it is in percent of the one measured against (not read of that one: it is
    the measure). What is left out is found."""

    name: str | None
    head: int | None
    soles: int | None
    tall: float | None


# Why a picture cannot stand in a line-up: its background is there still, nothing shows in it, or
# its file is gone or opens as no picture.
NotStanding = Literal["uncut", "empty", "gone"]


class FigureFound(TypedDict):
    """Where a picture's figure stands: the rows of its head and its soles, of how many the picture
    has, and why it cannot stand in a line-up when it cannot (the rows are naught then)."""

    id: str
    head: int
    soles: int
    rows: int
    why: NotStanding | None


def figures_found(items: Sequence[SheetItem]) -> list[FigureFound]:
    """Where the figure in each of ``items`` stands, as :func:`line_up_sheet` finds it."""
    return [_found(item) for item in items]


def _found(item: SheetItem) -> FigureFound:
    from PIL import Image, UnidentifiedImageError

    from contact_sheet import FigureError, shown_in

    found: FigureFound = {"id": str(item["id"]), "head": 0, "soles": 0, "rows": 0, "why": "gone"}
    if not _is_picture(item):
        return found
    try:
        with Image.open(str(item["file"])) as picture:
            box, rows = shown_in(picture, found["id"]), picture.height
    except FigureError as exc:
        return {**found, "why": "uncut" if exc.why == "uncut" else "empty"}
    except (OSError, SyntaxError, ValueError, UnidentifiedImageError):
        return found
    return {**found, "head": box[1], "soles": box[3], "rows": rows, "why": None}


def contact_sheet(
    items: list[dict], *, source: str, columns: int = 4, tile: int = 256, caption: str = "prompt"
) -> tuple[bytes, dict]:
    """The pictures in ``items`` on one PNG, each with its prompt and seed below.

    Drawn by the contact-sheet tool. Clips and tracks have no picture to lay out
    and a file gone from disk cannot be drawn; both are left out and named. The
    manifest rides in the PNG as a text chunk (``manifest``), so the download stays
    one file. Returns the PNG and the manifest.
    """
    from contact_sheet import check_settings, compose

    try:
        check_settings(columns, tile, caption)
    except ValueError as exc:
        raise _sheet_settings(exc) from None
    tiles, skipped = _sheet_tiles(items)
    sheet = compose(tiles, columns=columns, tile=tile, caption=caption)
    settings = {"columns": columns, "tile": tile, "caption": caption}
    return _sheet_png(sheet, _sheet_manifest(tiles, skipped, sheet.size, source, settings))


def line_up_sheet(
    items: Sequence[SheetItem],
    *,
    source: str,
    figures: Mapping[str, FigureTold],
    against: str | None = None,
    columns: int = 4,
    tile: int = 256,
) -> tuple[bytes, dict[str, object]]:
    """The cut-out figures in ``items`` on one line and at one scale, beside the one ``against``
    names (the first when None), which is ``tile`` pixels tall; ``figures`` is what is told of
    some, by id. Drawn by the contact-sheet tool, answered as :func:`contact_sheet` does; the
    manifest says of each picture where it stood and how tall it came out, in percent."""
    from contact_sheet import FigureError, SheetTooLarge, line_up

    first = [item for item in items if item.get("id") == against]
    ordered = [*first, *(item for item in items if item not in first)]
    tiles, skipped = _sheet_tiles(ordered)
    ids = {Path(str(item["file"])): str(item.get("id")) for item in items}
    if against is not None and ids[tiles[0].file] != against:
        name = figures.get(against, {}).get("name") or against
        raise Invalid(
            "export.sheet_against",
            "{name} cannot be drawn, so nothing is measured against it; choose another",
            name=name,
        )
    standing = [_figure(one, figures.get(ids[one.file], {})) for one in tiles]
    try:
        sheet, measures = line_up(standing, columns=columns, height=tile)
    except FigureError as exc:
        raise _not_standing(exc) from None
    except SheetTooLarge as exc:
        raise Invalid(
            "export.sheet_too_large",
            "the sheet would be {width}x{height} pixels; make the figures smaller",
            width=exc.size[0],
            height=exc.size[1],
        ) from None
    except ValueError as exc:
        raise _sheet_settings(exc) from None
    settings: dict[str, object] = {
        "layout": "one-scale",
        "against": standing[0].name,
        "columns": columns,
        "tile": tile,
    }
    manifest = _sheet_manifest(tiles, skipped, sheet.size, source, settings)
    _stood(manifest, measures)
    return _sheet_png(sheet, manifest)


def _figure(tile: Tile, told: FigureTold) -> Figure:
    from contact_sheet import Figure, Stand

    tall = told.get("tall")
    stand = Stand(told.get("head"), told.get("soles"), None if tall is None else tall / 100)
    return Figure(tile.file, told.get("name") or tile.file.stem, stand)


def _stood(manifest: dict[str, object], measures: Sequence[Measured]) -> None:
    """Write into the manifest what each picture was called and where it stood."""
    from contact_sheet import told_with

    images = cast("list[dict[str, object]]", manifest["images"])
    told_with(images, measures)
    for image, one in zip(images, measures):
        image["name"] = one["name"]


def _not_standing(why: FigureError) -> Invalid:
    if why.why == "uncut":
        return Invalid(
            "export.sheet_uncut",
            "{name} has its background still; cut it out before it is lined up",
            name=why.name,
        )
    if why.why == "empty":
        return Invalid("export.sheet_empty", "nothing shows in {name}", name=why.name)
    return Invalid(
        "export.sheet_height",
        "{name} cannot stand so: the top of the head goes above the soles, both inside the "
        "picture, and it is 5 to 2000 % as tall as the first",
        name=why.name,
    )


def _sheet_settings(why: ValueError) -> Invalid:
    return Invalid("export.sheet_settings", "contact sheet settings: {reason}", reason=str(why))


def _is_picture(item: SheetItem) -> bool:
    """Not a clip or a track, as a render (``media``) or a library entry (``kind``) says it."""
    return (item.get("media") or "image") == "image" and item.get("kind") not in ("clip", "track")


def _sheet_tiles(items: Sequence[SheetItem]) -> tuple[list[Tile], list[str]]:
    """The pictures of ``items`` that can be drawn, and the names of what is left out."""
    from contact_sheet import Tile, readable

    pictures = [item for item in items if _is_picture(item)]
    skipped = [Path(str(item["file"])).name for item in items if item not in pictures]
    if not pictures:
        raise Invalid(
            "export.sheet_no_pictures", "a contact sheet is made of pictures; none of those are"
        )
    tiles, unreadable = readable(
        [
            Tile(
                Path(str(item["file"])),
                prompt=cast("str | None", item.get("prompt") or None),
                seed=cast("int | None", item.get("seed")),
            )
            for item in pictures
        ]
    )
    if not tiles:
        raise Invalid("export.images_gone", "none of those images are on disk any more")
    return tiles, skipped + unreadable


def _sheet_manifest(
    tiles: list[Tile],
    skipped: list[str],
    size: tuple[int, int],
    source: str,
    settings: dict[str, object],
) -> dict[str, object]:
    from contact_sheet import build_manifest

    return build_manifest(
        tiles,
        skipped,
        sheet_file="contact-sheet.png",
        size=size,
        source=source,
        settings=settings,
    )


def _sheet_png(sheet: Image.Image, manifest: dict[str, object]) -> tuple[bytes, dict[str, object]]:
    from PIL.PngImagePlugin import PngInfo

    info = PngInfo()
    info.add_text("manifest", json.dumps(manifest))
    buffer = io.BytesIO()
    sheet.save(buffer, "PNG", pnginfo=info)
    return buffer.getvalue(), manifest
