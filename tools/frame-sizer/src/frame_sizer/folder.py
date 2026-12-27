"""A folder of frames surveyed, normalised, resized or cropped, and the folder written.

What the command does, as functions: :func:`survey_folder` measures and writes nothing;
:func:`size_folder` writes every frame (same name, PNG) into the output folder with a
``manifest.json`` beside them: the folder read, what was done and each frame's way through it.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from .crop import CropSettings, crop_set
from .earlier import refuse_source, take_out_earlier
from .images import find_images
from .resize import ResizeSettings, resize_set
from .size import DEFAULT_FLAG, NormaliseSettings, is_cut, measure, normalise_set, survey

MANIFEST = "manifest.json"
ANCHORS_FILE = "anchors.json"  # a set's marks (sprite-packer's); they sit on the old pixels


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
    images = []
    for path in paths:
        with Image.open(path) as image:
            images.append(image.convert("RGBA"))
        if on_progress is not None:
            on_progress(len(images), len(paths))
    return paths, images


def refuse_own_frames(folder: Path, output: Path) -> None:
    """Refuse (a ValueError) an ``output`` where the frames read from ``folder`` would be touched."""
    paths = find_images(folder)
    refuse_source(folder, output, paths, [output / f"{path.stem}.png" for path in paths])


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


def survey_folder(
    folder: str | Path,
    *,
    flag: int = DEFAULT_FLAG,
    target: int | None = None,
    sort: str = "natural",
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Each frame's character height against the set's median (or ``target``); nothing written.

    The answer is the survey (``frames``, ``median``, ``min``, ``max``, ``flag``, ``flagged``)
    with each frame's ``file`` and, under ``uncut``, the frames with no transparency, whose
    height is the whole frame's.
    """
    paths, images = load_frames(folder, sort=sort, on_progress=on_progress)
    found = survey([measure(image) for image in images], target=target, flag=flag).as_dict()
    for path, entry in zip(paths, found["frames"]):
        entry["file"] = path.name
    found["uncut"] = [path.name for path, image in zip(paths, images) if not is_cut(image)]
    return found


def size_folder(
    folder: str | Path,
    output: str | Path,
    *,
    normalise: NormaliseSettings | None = None,
    resize: ResizeSettings | None = None,
    crop: CropSettings | None = None,
    sort: str = "natural",
    dry_run: bool = False,
    replace: bool = False,
    on_replaced: Callable[[int], None] | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Normalise, resize or crop the folder's frames into ``output``, and answer the manifest.

    Exactly one of ``normalise``, ``resize`` and ``crop``. A dry run does the work and writes
    nothing.

    With ``replace`` the frames an earlier run wrote there (as its manifest lists them) are removed
    once the new ones are written, and no other file; ``on_replaced`` is given how many went (in a
    dry run, would go).
    """
    if sum(how is not None for how in (normalise, resize, crop)) != 1:
        raise ValueError("size_folder takes a normalise, a resize or a crop, one of them")
    folder, output = Path(folder), Path(output)
    refuse_own_frames(folder, output)
    paths, images = load_frames(folder, sort=sort, on_progress=on_progress)
    info: dict
    if normalise is not None:
        frames, info = normalise_set(images, normalise)
        how = "normalise"
    elif resize is not None:
        frames, info = resize_set(images, resize)
        how = "resize"
    else:
        assert crop is not None
        frames, cropped = crop_set(images, crop)
        info = dict(cropped)
        how = "crop"
    manifest = {
        "source": {"dir": _seen_from(folder, output), "count": len(paths)},
        how: info,
        "uncut": [path.name for path, image in zip(paths, images) if not is_cut(image)],
        "anchors_left": (folder / ANCHORS_FILE).is_file(),
        "files": [
            _entry(path, image, frame, info, index)
            for index, (path, image, frame) in enumerate(zip(paths, images, frames))
        ],
    }
    written = [output / entry["file"] for entry in manifest["files"]]
    if not dry_run:
        output.mkdir(parents=True, exist_ok=True)
        for path, frame in zip(written, frames):
            frame.save(path)
    if replace:
        gone = take_out_earlier(folder, output, [*paths, *written], dry_run=dry_run)
        if on_replaced is not None:
            on_replaced(gone)
    if not dry_run:
        text = json.dumps(manifest, indent=2)
        (output / MANIFEST).write_text(text, encoding="utf-8", newline="\n")
    return manifest


def _entry(path: Path, before: Image.Image, after: Image.Image, info: dict, index: int) -> dict:
    scales = info.get("scales")
    entry = {
        "source": path.name,
        "file": f"{path.stem}.png",
        "from": list(before.size),
        "to": list(after.size),
    }
    if scales is not None:
        entry["scale"] = scales[index]
    return entry


def _seen_from(folder: Path, output: Path) -> str:
    """The source folder as a path from the manifest's own folder (absolute across drives)."""
    try:
        return Path(os.path.relpath(folder.resolve(), output.resolve())).as_posix()
    except ValueError:
        return folder.resolve().as_posix()
