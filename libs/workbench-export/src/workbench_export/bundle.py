"""Files packed into one zip, or copied into a folder, with a manifest saying where each came from;
or a ``FileSet`` packed into a zip as it is (``zip_files``).

An item is ``{"file": path, ...}``: the file, and what the manifest keeps of it (the host chooses;
paths on its machine mean nothing to whoever unpacks the export). Each file is renamed
``001_<stem>.<ext>``, numbered so two with the same name do not overwrite one another, and a file
gone from disk is left out and named rather than failing the rest.
"""

from __future__ import annotations

import io
import json
import shutil
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TypedDict

from workbench_fs import write_atomic_bytes

from .files import FileSet, data_of
from .names import UNSAFE_IN_NAMES

# An item: its "file" (a path, str or Path), and what the manifest keeps of it.
Item = Mapping[str, object]


class Bundled(TypedDict):
    """What :func:`bundle_folder` wrote."""

    folder: str
    written: int
    renamed: int
    manifest: str
    skipped: list[str]


def _file(item: Item) -> Path:
    return Path(str(item["file"]))


def _present(items: Sequence[Item]) -> tuple[list[Item], list[str]]:
    """The items whose file is on disk, and the names of those whose file is gone.

    If none can be read there is nothing to export, and that is an error: a file
    gone from disk is otherwise left out and named, not allowed to fail the rest.
    """
    present = [item for item in items if _file(item).is_file()]
    if not present:
        raise ValueError("none of those images are on disk any more")
    return present, [_file(item).name for item in items if item not in present]


def _name(number: int, file: Path) -> str:
    """``001_deer.png``: numbered so two renders with the same name (every run reuses
    ``prompt-000_0.png``) do not overwrite one another."""
    return f"{number:03d}_{UNSAFE_IN_NAMES.sub('_', file.stem)}{file.suffix.lower()}"


def _manifest(
    entries: list[dict[str, object]], skipped: list[str], source: str, exported: str
) -> str:
    return json.dumps(
        {
            "exported": exported,
            "source": source,
            "count": len(entries),
            "skipped": skipped,
            "images": entries,
        },
        indent=2,
    )


def _entry(name: str, item: Item) -> dict[str, object]:
    return {"file": name, **{k: v for k, v in item.items() if k != "file"}}


def bundle_zip(items: Sequence[Item], *, source: str, exported: str) -> bytes:
    """A zip of the items' files plus a ``manifest.json``; ``exported`` is the time it says."""
    present, skipped = _present(items)
    entries: list[dict[str, object]] = []
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for number, item in enumerate(present, start=1):
            name = _name(number, _file(item))
            archive.write(_file(item), name)
            entries.append(_entry(name, item))
        archive.writestr("manifest.json", _manifest(entries, skipped, source, exported))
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


def bundle_folder(
    items: Sequence[Item], folder: str | Path, *, source: str, exported: str
) -> Bundled:
    """Copy the items' files and a manifest into ``folder`` (made if missing).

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

    entries: list[dict[str, object]] = []
    renamed = 0
    for number, item in enumerate(present, start=1):
        wanted = _name(number, _file(item))
        name = _free(target, wanted)
        renamed += name != wanted
        shutil.copy2(_file(item), target / name)
        entries.append(_entry(name, item))
    manifest = _free(target, "manifest.json")
    write_atomic_bytes(
        target / manifest, _manifest(entries, skipped, source, exported).encode("utf-8")
    )
    return {
        "folder": str(target),
        "written": len(entries),
        "renamed": renamed,
        "manifest": manifest,
        "skipped": skipped,
    }


def zip_files(files: FileSet) -> bytes:
    """A ``FileSet``'s files in one zip, each at its own path, the ``primary`` first."""
    order = sorted(files.files, key=lambda path: (path != files.primary, path))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in order:
            archive.writestr(path, data_of(files.files[path]))
    return buffer.getvalue()
