"""What an earlier run of this tool left in its output folder, and what a run may do there.

``--force`` takes out what the tool's own last run wrote and nothing else: what is read, another
tool's manifest and a picture no manifest names are never touched.

The same in every tool that writes a folder of frames but for ``_OWN`` and ``_LIST``; tools stand
alone, so a fix to one copy is made to the others by hand.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

# A key only this tool's manifest has, at its top or in each file's row, and the key its files are
# listed under. Another tool's manifest lists that tool's files.
_OWN = "frames_extracted"
_LIST = "frames"
_MANIFEST = "manifest.json"
# What the next step would take for a frame, as ``images.py`` has it (extract-frames has no copy).
_PICTURES = (".png", ".webp", ".gif", ".bmp", ".tga", ".jpg", ".jpeg", ".tif", ".tiff")


def refuse_source(
    source: Path, output: Path, read: Iterable[Path], written: Iterable[Path] = ()
) -> None:
    """Refuse (a ValueError) an ``output`` that would touch what is read, whatever was forced: the
    folder ``source`` itself, one in it that pictures of ``read`` lie in, or a file of ``written``
    that is one of them. They may be the only copies. extract-frames, which reads a video, has no
    use for it."""
    read = list(read)
    read_from = {source, *(source / up for one in read for up in one.relative_to(source).parents)}
    pictures = {_identity(path) for path in read}
    if (
        output.is_dir() and _identity(output) in {_identity(folder) for folder in read_from}
    ) or any(path.is_file() and _identity(path) in pictures for path in written):
        raise ValueError("the frames cannot be written into the folder they are read from")


def refuse_other_manifest(output: Path) -> None:
    """Refuse (a ValueError) a folder whose ``manifest.json`` another tool wrote: writing over it
    would lose what only it says, as the prompts and seeds of renders."""
    manifest = output / _MANIFEST
    if manifest.exists() and _own_rows(output) is None:
        raise ValueError(
            f"{manifest} is not one this command wrote, and it would be lost; pick another output"
        )


def take_out_earlier(
    source: Path, output: Path, kept: Iterable[Path], *, dry_run: bool = False
) -> int:
    """Delete the files an earlier run wrote into ``output`` that are none of those ``kept`` (what
    this run read and wrote), and answer how many went; a dry run only counts them. Told apart by
    the file itself, not its name, which some systems compare without case."""
    keep = {_identity(path) for path in kept if path.is_file()}
    files = {_identity(path): path for path in _files_of_earlier_run(source, output)}
    left = [path for identity, path in files.items() if identity not in keep]
    if not dry_run:
        for path in left:
            path.unlink()
    return len(left)


def others_in(output: Path, known: Iterable[Path], *, recursive: bool = False) -> int:
    """How many pictures in ``output`` are none of those ``known``: the next step would take them
    for frames."""
    keep = {_identity(path) for path in known if path.is_file()}
    found = output.rglob("*") if recursive else output.iterdir()
    pictures = [path for path in found if path.is_file() and path.suffix.lower() in _PICTURES]
    return sum(_identity(path) not in keep for path in pictures)


def said_taken_out(count: int, output: Path, *, dry_run: bool) -> str:
    """The summary's line for what :func:`take_out_earlier` counted."""
    files = f"{count} file{'s' if count != 1 else ''} of the last run"
    return f"{files} {'would be ' if dry_run else ''}taken out of {output}"


def said_others(count: int, output: Path) -> str:
    """The note for what :func:`others_in` counted. No manifest names them (a run that was stopped
    wrote none), so they are never deleted."""
    many = count != 1
    return (
        f"\nnote: {count} other picture{'s are' if many else ' is'} in {output}. No "
        f"manifest says this\n      command wrote {'them' if many else 'it'}, so "
        f"{'they stay' if many else 'it stays'}; delete by hand what an earlier run left."
    )


def _own_rows(output: Path) -> list[dict[str, object]] | None:
    """The rows of the manifest in ``output``, None when there is none or this tool did not write
    it."""
    try:
        manifest = json.loads((output / _MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    listed = manifest.get(_LIST) if isinstance(manifest, dict) else None
    if not isinstance(listed, list):
        return None
    rows = [row for row in listed if isinstance(row, dict)]
    return rows if _OWN in manifest or any(_OWN in row for row in rows) else None


def _files_of_earlier_run(source: Path, output: Path) -> list[Path]:
    """The files the manifest in ``output`` lists as written there, when this tool wrote it. None
    when the folder read lies in ``output``: they are the pictures beside it, and what they were
    made from may be gone."""
    if source.is_dir() and output.resolve() in source.resolve().parents:
        return []
    names = [row.get("file") for row in _own_rows(output) or []]
    files = [output / name for name in names if isinstance(name, str) and _is_inside(output, name)]
    return [path for path in files if path.is_file()]


def _is_inside(output: Path, name: str) -> bool:
    """Whether ``name`` (``a.png``, or ``walk/a.png`` of a recursive run) is a frame in ``output``:
    a manifest is a file anyone can edit, and one that points elsewhere, or at a JSON file kept
    beside the frames, must not get that file deleted."""
    parts = name.split("/")
    if any(not part.strip(". ") or any(sign in part for sign in "\\:\0") for part in parts):
        return False
    if name.lower().endswith(".json"):
        return False
    # A subfolder that is a link leads out of the folder.
    return (output / name).parent.resolve().is_relative_to(output.resolve())


def _identity(path: Path) -> tuple[int, int]:
    found = path.stat()
    return found.st_dev, found.st_ino
