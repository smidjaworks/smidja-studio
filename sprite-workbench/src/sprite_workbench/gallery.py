"""The persisted library index: what `pack` and `animate` have actually saved.

Pure data in, data out -- no filesystem scanning here, and no second source
of truth for the files themselves. An entry is recorded once, at save time,
from the exact manifest the save just wrote (see `server.py`'s `SaveFlow`);
whether the file still exists on disk is checked fresh by the caller on
every read, never baked into what's stored here. A corrupt or missing index
is never fatal -- the caller just gets an empty list back.

The index lives beside what it describes, the same "manifest next to the
data" rule every tool in the chain follows: inside the library folder as
`library.json` when one is set, in the workbench home when it isn't (see
`settings.py`). Entries whose files live in the library store their paths
relative to its root, so the folder can be moved, backed up or pointed at
from another machine without a single entry going stale.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .settings import home, legacy_home

# Where a relative entry's paths start: the keys of an entry that name a
# file on disk.
_PATH_KEYS = ("file", "manifest_file")


def default_path() -> Path:
    """Where the index lives when no library folder is set."""
    return home() / "library.json"


def library_index_path(library_root: Path) -> Path:
    """Where the index lives inside a library folder: beside its files."""
    return Path(library_root) / "library.json"


def _migrate_legacy(path: Path) -> None:
    """Carry the index in from its pre-rename home, the first time only.

    The index lived in the platform config dir as `gallery.json` before the
    library folder existed. A user upgrading should not lose their saved
    sheets and animations -- but this only ever moves the user's own
    existing file, never fabricates one, and only into the index's one
    canonical home: anything else loading an index (a test, a library
    folder of its own) must not find the config dir's file spirited away.
    """
    if path != default_path() or path.exists():
        return
    legacy = legacy_home() / "gallery.json"
    if legacy.is_file():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(legacy, path)
        except OSError:
            pass


def load(path: Path) -> list[dict]:
    """The library's entries, or an empty list if there isn't one yet."""
    _migrate_legacy(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save(entries: list[dict], path: Path) -> None:
    """Write the index atomically, keys sorted, so it diffs cleanly.

    A library folder often sits inside a git-tracked project; stable
    formatting keeps it from churning a diff beyond its own entries.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(entries, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


def resolved(entry: dict, library_root: Path) -> dict:
    """A copy of `entry` with every relative path written out against `root`.

    A relative path is one written inside the library folder; absolute
    paths -- an entry pointing at a file still in its project's output --
    pass through untouched. Reading and relocating both go through here:
    reading wants the real file on disk, relocating wants the entry to
    survive leaving the folder it was written for.
    """
    root = Path(library_root)
    copy = dict(entry)
    for key in _PATH_KEYS:
        value = entry.get(key)
        if value and not Path(value).is_absolute():
            copy[key] = str(root / value)
    return copy


def merged(existing: list[dict], incoming: list[dict]) -> list[dict]:
    """Both entry lists as one, union by id, `existing` winning a collision.

    For an index arriving at a library that already holds one -- a folder
    that travelled in from another machine, say -- so nothing either side
    recorded is dropped and nothing is overwritten.
    """
    ids = {entry["id"] for entry in existing}
    return existing + [entry for entry in incoming if entry["id"] not in ids]


def make_entry(
    stage: str,
    manifest: dict,
    output: Path,
    *,
    project_path: Path,
    project_output_root: Path,
    project_label: str,
    project_id: str | None,
    library_root: Path | None = None,
) -> dict:
    """A new library entry for a `pack` or `animate` save, exactly as written.

    Every field comes from the manifest the save itself returned, or from
    the output file it just wrote -- nothing here is guessed. When the save
    was copied into a library folder, `output` is the copy and its paths
    are stored relative to `library_root`, so the entry follows the folder
    wherever it goes.
    """
    if stage == "pack":
        kind = "sheet"
        width = manifest["sheet"]["width"]
        height = manifest["sheet"]["height"]
        count = manifest["source"]["count"]
    else:
        animation = manifest["animation"]
        kind = animation["format"]
        width = animation["width"]
        height = animation["height"]
        count = animation["frames"]

    output = Path(output)
    manifest_file = output.with_suffix(".json")
    if library_root is not None:
        # Relative to the library root, and with / separators, so the entry
        # reads the same on every platform and survives the folder moving.
        output_str = output.relative_to(library_root).as_posix()
        manifest_str = manifest_file.relative_to(library_root).as_posix()
    else:
        output_str = str(output)
        manifest_str = str(manifest_file)
    return {
        "id": uuid.uuid4().hex[:12],
        "kind": kind,
        "file": output_str,
        "manifest_file": manifest_str,
        "width": width,
        "height": height,
        "count": count,
        "file_size": output.stat().st_size,
        "created": datetime.now(timezone.utc).isoformat(),
        "project_path": str(project_path),
        "project_output_root": str(project_output_root),
        "project_label": project_label,
        "project_id": project_id,
    }
