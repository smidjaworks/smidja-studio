"""Chosen images out of the gallery: one zip, or a folder, with a manifest saying where each came from
(packed by workbench_export.bundle), or a contact sheet."""

from __future__ import annotations

import io
import json
from pathlib import Path

from sprite_workbench.web.errors import Invalid
from workbench_export.bundle import Bundled, bundle_folder, bundle_zip
from workbench_fs import current

from .. import clock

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


def contact_sheet(
    items: list[dict], *, source: str, columns: int = 4, tile: int = 256, caption: str = "prompt"
) -> tuple[bytes, dict]:
    """The pictures in ``items`` on one PNG, each with its prompt and seed below.

    Drawn by the contact-sheet tool. Clips and tracks have no picture to lay out
    and a file gone from disk cannot be drawn; both are left out and named. The
    manifest rides in the PNG as a text chunk (``manifest``), so the download stays
    one file. Returns the PNG and the manifest.
    """
    from PIL.PngImagePlugin import PngInfo

    from contact_sheet import Tile, build_manifest, check_settings, compose, readable

    try:
        check_settings(columns, tile, caption)
    except ValueError as exc:
        raise Invalid(
            "export.sheet_settings", "contact sheet settings: {reason}", reason=str(exc)
        ) from None
    pictures = [item for item in items if (item.get("media") or "image") == "image"]
    skipped = [Path(item["file"]).name for item in items if item not in pictures]
    if not pictures:
        raise Invalid(
            "export.sheet_no_pictures", "a contact sheet is made of pictures; none of those are"
        )
    tiles, unreadable = readable(
        [
            Tile(Path(item["file"]), prompt=item.get("prompt") or None, seed=item.get("seed"))
            for item in pictures
        ]
    )
    if not tiles:
        raise Invalid("export.images_gone", "none of those images are on disk any more")
    sheet = compose(tiles, columns=columns, tile=tile, caption=caption)
    manifest = build_manifest(
        tiles,
        skipped + unreadable,
        sheet_file="contact-sheet.png",
        size=sheet.size,
        source=source,
        settings={"columns": columns, "tile": tile, "caption": caption},
    )
    info = PngInfo()
    info.add_text("manifest", json.dumps(manifest))
    buffer = io.BytesIO()
    sheet.save(buffer, "PNG", pnginfo=info)
    return buffer.getvalue(), manifest
