"""What to write under each image: read from a manifest beside them, when there is one.

Two manifests in this repository say what made each image, and either works:

* ``manifest.json``, what asset-workbench's export writes beside a folder of
  renders: ``{"images": [{"file", "prompt", "seed", ...}]}``, or the one
  comfy-batch writes, which names each image ``saved_as`` (its path) and
  ``filename`` (ComfyUI's name) instead of ``file``;
* ``frameset.json``, what a frame set holds: ``{"frames": [{"file", "prompt",
  "seed", ...}]}``.

Images a manifest does not mention, or a folder with none, get their file name.
"""

from __future__ import annotations

import json
from pathlib import Path

MANIFEST_NAMES = ("manifest.json", "frameset.json")


def find_manifest(folder: str | Path) -> Path | None:
    """The first manifest found beside the images, or None."""
    for name in MANIFEST_NAMES:
        path = Path(folder) / name
        if path.is_file():
            return path
    return None


def read_captions(path: str | Path) -> dict[str, dict]:
    """``{file name: {"prompt", "seed"}}`` from a manifest; ValueError if it is not one."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot read {path} as a manifest: {exc}") from None
    entries = data.get("images") or data.get("frames") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise ValueError(f"{path} lists no images (no 'images' or 'frames')")
    out = {}
    for entry in entries:
        name = _entry_name(entry) if isinstance(entry, dict) else None
        if name:
            out[name] = {"prompt": entry.get("prompt") or None, "seed": entry.get("seed")}
    return out


def _entry_name(entry: dict[str, object]) -> str | None:
    """The file name an entry is about: ``file``, else comfy-batch's ``saved_as``, else
    ``filename``. A Windows path is split on its backslashes on any machine."""
    for key in ("file", "saved_as", "filename"):
        value = entry.get(key)
        if value:
            return Path(str(value).replace("\\", "/")).name
    return None
