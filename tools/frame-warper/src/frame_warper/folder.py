"""A folder of pictures warped, and the folder written.

Every frame is written as a PNG under its own name, with a ``manifest.json`` beside them: the
folder read, what was asked, and where each one's corners went.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

from PIL import Image

from .earlier import drop_earlier, files_of_earlier_run
from .images import find_images
from .warp import WarpInfo, WarpSettings, warp_set

MANIFEST = "manifest.json"
ANCHORS_FILE = "anchors.json"  # a set's marks (sprite-packer's); they sit on the old pixels


class Source(TypedDict):
    dir: str
    count: int


# "from" is a Python word, so the row is written out in this form.
WarpedFile = TypedDict(
    "WarpedFile",
    {
        "source": str,
        "file": str,
        "corners": list[list[float]],
        "from": list[int],
        "to": list[int],
    },
)


class Manifest(TypedDict):
    source: Source
    warp: WarpInfo
    anchors_left: bool
    files: list[WarpedFile]


def load_frames(
    folder: str | Path,
    *,
    sort: str = "natural",
    on_progress: Callable[[int, int], None] | None = None,
) -> tuple[list[Path], list[Image.Image]]:
    """The folder's images in order, each read as RGBA.

    Two images that share a name (``a.png``, ``a.webp``) are refused: each is written as its
    stem's PNG, so one would overwrite the other.
    """
    paths = find_images(folder, sort=sort)
    if not paths:
        raise ValueError(f"no images found in {folder}")
    _refuse_shared_stems(paths)
    images: list[Image.Image] = []
    for path in paths:
        with Image.open(path) as image:
            images.append(image.convert("RGBA"))
        if on_progress is not None:
            on_progress(len(images), len(paths))
    return paths, images


def _refuse_shared_stems(paths: list[Path]) -> None:
    by_stem: dict[str, list[str]] = {}
    for path in paths:
        by_stem.setdefault(path.stem.lower(), []).append(path.name)
    shared = [names for names in by_stem.values() if len(names) > 1]
    if shared:
        raise ValueError(
            "frames that share a name would be written over each other: "
            + "; ".join(", ".join(names) for names in shared)
        )


def warp_folder(
    folder: str | Path,
    output: str | Path,
    settings: WarpSettings,
    *,
    sort: str = "natural",
    dry_run: bool = False,
    replace: bool = False,
    on_progress: Callable[[int, int], None] | None = None,
) -> Manifest:
    """Warp the folder's pictures into ``output``, and answer the manifest. A dry run does the
    work and writes nothing.

    With ``replace`` the frames an earlier run wrote there (as its manifest lists them) are removed
    once the new ones are written, and no other file.
    """
    folder, output = Path(folder), Path(output)
    paths, images = load_frames(folder, sort=sort, on_progress=on_progress)
    frames, info = warp_set(images, settings)
    manifest: Manifest = {
        "source": {"dir": _seen_from(folder, output), "count": len(paths)},
        "warp": info,
        "anchors_left": (folder / ANCHORS_FILE).is_file(),
        "files": [
            {
                "source": path.name,
                "file": f"{path.stem}.png",
                "corners": corners,
                "from": list(image.size),
                "to": list(frame.size),
            }
            for path, image, frame, corners in zip(paths, images, frames, info["corners"])
        ],
    }
    if not dry_run:
        _write(output, manifest, frames, paths, replace=replace)
    return manifest


def _write(
    output: Path,
    manifest: Manifest,
    frames: list[Image.Image],
    read: list[Path],
    *,
    replace: bool,
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for entry, frame in zip(manifest["files"], frames):
        frame.save(output / entry["file"])
    if replace:
        written = [output / entry["file"] for entry in manifest["files"]]
        drop_earlier(files_of_earlier_run(output), [*read, *written])
    (output / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")


def _seen_from(folder: Path, output: Path) -> str:
    """The source folder as a path from the manifest's own folder (absolute across drives)."""
    try:
        return Path(os.path.relpath(folder.resolve(), output.resolve())).as_posix()
    except ValueError:
        return folder.resolve().as_posix()
