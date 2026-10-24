"""Packing chosen images into one zip, or a folder, with a manifest saying where each came from."""

from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from pathlib import Path

from workbench_core.jsonstore import write_atomic

from .. import clock

# What a file name made from a label or an id may not hold.
UNSAFE_IN_NAMES = re.compile(r"[^A-Za-z0-9._-]+")

# What the manifest keeps of an image or a library entry. Anything else (paths on
# this machine, thumbnails' cache keys) means nothing to whoever unpacks the export.
_KEPT_FIELDS = ("prompt", "label", "seed", "starred", "tags", "project", "kind", "created")


def _present(items: list[dict]) -> tuple[list[dict], list[str]]:
    """The items whose file is on disk, and the names of those whose file is gone.

    If none can be read there is nothing to export, and that is an error: a file
    gone from disk is otherwise left out and named, not allowed to fail the rest.
    """
    present = [item for item in items if Path(item["file"]).is_file()]
    if not present:
        raise ValueError("none of those images are on disk any more")
    return present, [Path(item["file"]).name for item in items if item not in present]


def _name(number: int, file: Path) -> str:
    """``001_deer.png``: numbered so two renders with the same name (every run reuses
    ``prompt-000_0.png``) do not overwrite one another."""
    return f"{number:03d}_{UNSAFE_IN_NAMES.sub('_', file.stem)}{file.suffix.lower()}"


def _manifest(entries: list[dict], skipped: list[str], source: str) -> str:
    return json.dumps(
        {
            "exported": clock.now(),
            "source": source,
            "count": len(entries),
            "skipped": skipped,
            "images": entries,
        },
        indent=2,
    )


def _entry(name: str, item: dict) -> dict:
    return {"file": name, **{k: item[k] for k in _KEPT_FIELDS if k in item}}


def export_zip(items: list[dict], *, source: str) -> bytes:
    """A zip of the images in ``items`` plus a ``manifest.json``."""
    present, skipped = _present(items)
    entries = []
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for number, item in enumerate(present, start=1):
            name = _name(number, Path(item["file"]))
            archive.write(item["file"], name)
            entries.append(_entry(name, item))
        archive.writestr("manifest.json", _manifest(entries, skipped, source))
    return buffer.getvalue()


def _free(folder: Path, name: str) -> str:
    """``name``, or ``stem-2.ext``, ``stem-3.ext``... when the folder already has it.

    Exporting twice into one folder must keep what was there, never overwrite it.
    """
    if not (folder / name).exists():
        return name
    path = Path(name)
    n = 2
    while (folder / f"{path.stem}-{n}{path.suffix}").exists():
        n += 1
    return f"{path.stem}-{n}{path.suffix}"


def export_folder(items: list[dict], folder: str | Path, *, source: str) -> dict:
    """Copy the images and a manifest into ``folder`` (made if missing).

    A name already taken in the folder is kept as it is and the new file gets a
    number, so a second export beside the first loses nothing. Returns what was
    written, how many files had to be renumbered, and the manifest's name.
    """
    if not str(folder).strip():
        raise ValueError("choose a folder to copy into")
    target = Path(folder).expanduser()
    if target.exists() and not target.is_dir():
        raise ValueError(f"{target} is a file, not a folder")
    present, skipped = _present(items)
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError(f"could not use {target}: {exc.strerror or exc}") from None

    entries, renamed = [], 0
    for number, item in enumerate(present, start=1):
        wanted = _name(number, Path(item["file"]))
        name = _free(target, wanted)
        renamed += name != wanted
        shutil.copy2(item["file"], target / name)
        entries.append(_entry(name, item))
    manifest = _free(target, "manifest.json")
    write_atomic(target / manifest, _manifest(entries, skipped, source))
    return {
        "folder": str(target), "written": len(entries), "renamed": renamed,
        "manifest": manifest, "skipped": skipped,
    }



def contact_sheet(
    items: list[dict], *, source: str, columns: int = 4, tile: int = 256, caption: str = "prompt"
) -> tuple[bytes, dict]:
    """The pictures in ``items`` on one PNG, each with its prompt and seed below.

    Drawn by the contact-sheet tool. Clips and tracks have no picture to lay out
    and a file gone from disk cannot be drawn; both are left out and named. The
    manifest rides in the PNG as a text chunk (``manifest``), so the download stays
    one file. Returns the PNG and the manifest.
    """
    from contact_sheet import Tile, build_manifest, check_settings, compose, readable
    from PIL.PngImagePlugin import PngInfo

    check_settings(columns, tile, caption)
    pictures = [item for item in items if (item.get("media") or "image") == "image"]
    skipped = [Path(item["file"]).name for item in items if item not in pictures]
    if not pictures:
        raise ValueError("a contact sheet is made of pictures; none of those are")
    tiles, unreadable = readable(
        [Tile(Path(item["file"]), prompt=item.get("prompt") or None, seed=item.get("seed")) for item in pictures]
    )
    if not tiles:
        raise ValueError("none of those images are on disk any more")
    sheet = compose(tiles, columns=columns, tile=tile, caption=caption)
    manifest = build_manifest(
        tiles, skipped + unreadable, sheet_file="contact-sheet.png", size=sheet.size, source=source,
        settings={"columns": columns, "tile": tile, "caption": caption},
    )
    info = PngInfo()
    info.add_text("manifest", json.dumps(manifest))
    buffer = io.BytesIO()
    sheet.save(buffer, "PNG", pnginfo=info)
    return buffer.getvalue(), manifest
