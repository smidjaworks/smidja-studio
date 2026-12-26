"""Chosen images out of the gallery: one zip, or a folder, with a manifest saying where each came from
(packed by workbench_export.bundle), or a contact sheet."""

from __future__ import annotations

import io
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict, cast

from sprite_workbench.web.errors import Invalid
from workbench_export.bundle import Bundled, bundle_folder, bundle_zip
from workbench_fs import current

from .. import clock

if TYPE_CHECKING:  # drawing a sheet is what loads them
    from PIL import Image

    from contact_sheet import FigureError, Tile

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
    are at, and how tall it is in percent of the one measured against. What is left out is found."""

    name: str | None
    head: int | None
    soles: int | None
    tall: float | None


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
    return _sheet_png(sheet, tiles, skipped, source, settings)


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
    some, by id. Drawn by the contact-sheet tool, answered as :func:`contact_sheet` does."""
    from contact_sheet import FigureError, Stand, line_up, load_figure

    first = [item for item in items if item.get("id") == against]
    items = [*first, *(item for item in items if item not in first)]
    tiles, skipped = _sheet_tiles(items)
    ids = {Path(str(item["file"])): str(item.get("id")) for item in items}
    standing = []
    for one in tiles:
        told = figures.get(ids[one.file], {})
        tall = told.get("tall")
        stand = Stand(told.get("head"), told.get("soles"), None if tall is None else tall / 100)
        one.label = told.get("name") or one.file.stem
        standing.append(load_figure(one.file, one.label, stand))
    try:
        sheet, measures = line_up(standing, columns=columns, height=tile)
    except FigureError as exc:
        raise _not_standing(exc) from None
    except ValueError as exc:
        raise _sheet_settings(exc) from None
    settings = {
        "layout": "one-scale",
        "against": tiles[0].name,
        "columns": columns,
        "tile": tile,
        "tall": {one["name"]: round(one["tall"] * 100, 1) for one in measures},
    }
    return _sheet_png(sheet, tiles, skipped, source, settings)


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


def _sheet_tiles(items: Sequence[SheetItem]) -> tuple[list[Tile], list[str]]:
    """The pictures of ``items`` that can be drawn, and the names of what is left out."""
    from contact_sheet import Tile, readable

    pictures = [item for item in items if (item.get("media") or "image") == "image"]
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


def _sheet_png(
    sheet: Image.Image,
    tiles: list[Tile],
    skipped: list[str],
    source: str,
    settings: dict[str, object],
) -> tuple[bytes, dict[str, object]]:
    from PIL.PngImagePlugin import PngInfo

    from contact_sheet import build_manifest

    manifest = build_manifest(
        tiles,
        skipped,
        sheet_file="contact-sheet.png",
        size=sheet.size,
        source=source,
        settings=settings,
    )
    info = PngInfo()
    info.add_text("manifest", json.dumps(manifest))
    buffer = io.BytesIO()
    sheet.save(buffer, "PNG", pnginfo=info)
    return buffer.getvalue(), manifest
