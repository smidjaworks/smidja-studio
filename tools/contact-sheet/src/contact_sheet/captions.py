"""What to write under each image: read from a manifest beside them, when there is one.

Two manifests in this repository say what made each image, and either works:

* ``manifest.json``, what asset-workbench's export writes beside a folder of
  renders: ``{"images": [{"file", "prompt", "seed", ...}]}``, or the one
  comfy-batch writes, which names each image ``saved_as`` (its path) and
  ``filename`` (ComfyUI's name) instead of ``file``;
* ``frameset.json``, what a frame set holds: ``{"frames": [{"file", "prompt",
  "seed", ...}]}``.

Images a manifest does not mention, or a folder with none, get their file name.

Several folders can hold files of the same name (every comfy-batch run has a ``prompt-000_0.png``),
so a bare name is trusted only where it can mean one image: :func:`captions_of`.
"""

from __future__ import annotations

import json
from collections import Counter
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
    entries = _entries(Path(path))
    if entries is None:
        raise ValueError(f"{path} lists no images (no 'images' or 'frames')")
    return {Path(file).name: caption for file, caption in entries}


def captions_of(
    images: list[Path], folder: str | Path, *, manifest: str | Path | None = None
) -> tuple[dict[Path, dict], list[Path]]:
    """What the manifests say of each of ``images``, and the manifests asked.

    Given ``manifest``, only that one is asked. Otherwise an image's own folder's comes first,
    then the one in ``folder`` (the top of a recursive scan). A manifest found there that lists
    no images (sprite-cleaner's and frame-sizer's list ``files``) says nothing; one given that
    lists none is a ValueError.
    """
    if manifest is not None:
        read_captions(manifest)  # refuses one that lists no images
        asked = [Path(manifest)]
    else:
        folders = dict.fromkeys([*(image.parent for image in images), Path(folder)])
        found = [path for each in folders if (path := find_manifest(each)) is not None]
        asked = [path for path in found if _entries(path) is not None]
    said = {path: _Said(path, images) for path in asked}
    captions: dict[Path, dict] = {}
    for image in images:
        # Its own folder's manifest before any other.
        for path in sorted(asked, key=lambda path: path.parent != image.parent):
            if (caption := said[path].of(image)) is not None:
                captions[image] = caption
                break
    return captions, asked


class _Said:
    """One manifest's captions, looked up by image."""

    def __init__(self, manifest: Path, images: list[Path]) -> None:
        self._folder = manifest.parent.resolve()
        self._shared = {name for name, n in Counter(i.name for i in images).items() if n > 1}
        here = {image.resolve() for image in images}
        self._by_path: dict[Path, dict] = {}
        named: dict[str, dict[str, dict]] = {}
        for file, caption in _entries(manifest) or []:
            path = (self._folder / file).resolve()
            if path in here:
                self._by_path[path] = caption
            else:
                # comfy-batch's saved_as is seen from where the run started, and a manifest may
                # be kept away from its images: then only the name can say which one is meant.
                named.setdefault(Path(file).name, {})[file] = caption
        self._by_name = {
            name: next(iter(files.values())) for name, files in named.items() if len(files) == 1
        }

    def of(self, image: Path) -> dict | None:
        path = image.resolve()
        if path in self._by_path:
            return self._by_path[path]
        if path.parent == self._folder or image.name not in self._shared:
            return self._by_name.get(image.name)
        return None


def _entries(path: Path) -> list[tuple[str, dict]] | None:
    """Each entry's file as written (``/``-separated) and its caption, or None when the manifest
    lists no images; ValueError when it cannot be read."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot read {path} as a manifest: {exc}") from None
    entries = data.get("images") or data.get("frames") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return None
    out = []
    for entry in entries:
        file = _entry_file(entry) if isinstance(entry, dict) else None
        if file:
            out.append((file, {"prompt": entry.get("prompt") or None, "seed": entry.get("seed")}))
    return out


def _entry_file(entry: dict[str, object]) -> str | None:
    """The file an entry is about: ``file``, else comfy-batch's ``saved_as``, else
    ``filename``. A Windows path is split on its backslashes on any machine."""
    for key in ("file", "saved_as", "filename"):
        value = entry.get(key)
        if value:
            return str(value).replace("\\", "/")
    return None
