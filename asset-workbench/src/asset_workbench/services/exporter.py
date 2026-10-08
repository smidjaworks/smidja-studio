"""Packing chosen images into one zip, with a manifest saying where each came from."""

from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")

# What the manifest keeps of an image or a library entry. Anything else (paths on
# this machine, thumbnails' cache keys) means nothing to whoever unpacks the zip.
_KEPT_FIELDS = ("prompt", "label", "seed", "starred", "tags", "project", "kind", "created")


def export_zip(items: list[dict], *, source: str) -> bytes:
    """A zip of the images in ``items`` plus a ``manifest.json``.

    Each item needs a ``file``. A file that is gone from disk is left out and named
    under ``skipped`` in the manifest rather than failing the rest; if none of them
    can be read there is nothing to export, and that is an error.

    Files are numbered so two renders with the same name (every run reuses
    ``prompt-000_0.png``) do not overwrite one another inside the zip.
    """
    present = [item for item in items if Path(item["file"]).is_file()]
    if not present:
        raise ValueError("none of those images are on disk any more")
    skipped = [Path(item["file"]).name for item in items if item not in present]

    entries = []
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for number, item in enumerate(present, start=1):
            file = Path(item["file"])
            name = f"{number:03d}_{_UNSAFE.sub('_', file.stem)}{file.suffix.lower()}"
            archive.write(file, name)
            entries.append({"file": name, **{k: item[k] for k in _KEPT_FIELDS if k in item}})
        manifest = {
            "exported": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": source,
            "count": len(entries),
            "skipped": skipped,
            "images": entries,
        }
        archive.writestr("manifest.json", json.dumps(manifest, indent=2))
    return buffer.getvalue()
