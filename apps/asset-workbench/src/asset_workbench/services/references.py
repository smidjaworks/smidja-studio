"""Copies of the pictures prompts were made from, kept inside the project.

A render id only lives until the server restarts, a library entry can be removed,
and a file dropped from disk is gone once the dialog closes. So when a picture is
described, a copy goes into ``<project>/references/``, named by its content so the
same picture is never stored twice. ``prompts.json`` points at it by that name.

A copy of a library picture also remembers the entry it is (``references.json`` in the
project's ``.asset-workbench/``, by the copy's name), so a render made from the copy is
linked back to that entry, or to its render, in the item history.
"""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Gone, Missing
from workbench_core.jsonstore import write_atomic_bytes

from ..frameset import IMAGE_SUFFIXES
from ..projectdir import project_file

FOLDER = "references"
# A source id naming a stored copy, ``ref:<name>``: how a render, an edit and the page say it.
REF_PREFIX = "ref:"

# A references.json is read, changed and written by one keep at a time.
_origins_lock = threading.Lock()


class ReferenceOrigin(TypedDict):
    """The library entry a stored copy is: what a render made from the copy links back to."""

    library_id: str
    file: str  # the entry's own file, for the history's snapshot
    render_id: NotRequired[str]  # the render the entry was kept from
    project_path: NotRequired[str]  # the project that holds that render
    label: NotRequired[str]
    prompt: NotRequired[str]
    seed: NotRequired[int]
    workflow: NotRequired[str]
    media: NotRequired[str]


def library_origin(entry: Mapping[str, object]) -> ReferenceOrigin:
    """A library entry (as the gallery gives it) as a copy of it remembers it."""
    params = entry.get("params")
    known = {
        "library_id": entry["id"],
        "file": str(entry["file"]),
        **{k: entry.get(k) for k in ("render_id", "project_path", "label", "prompt", "seed")},
        "workflow": params.get("workflow") if isinstance(params, dict) else None,
        "media": entry.get("kind"),
    }
    return cast(ReferenceOrigin, {k: v for k, v in known.items() if v not in (None, "")})


# What a sound handed in may be (a character's sound uploaded into the library); .wav the fallback.
AUDIO_SUFFIXES = (".wav", ".ogg", ".mp3", ".flac")
# A sound handed in is a short effect or a voice line, read whole into memory.
MAX_SOUND_BYTES = 20 * 1024 * 1024


def reference_file(
    project: Path, data: bytes, suffix: str, suffixes: Collection[str] = IMAGE_SUFFIXES
) -> Path:
    """Where the copy of ``data`` is kept (or would be): named by its content, so asking does
    not need it stored."""
    fallback = ".png" if suffixes is IMAGE_SUFFIXES else next(iter(suffixes))
    suffix = suffix.lower() if suffix.lower() in suffixes else fallback
    return Path(project) / FOLDER / (hashlib.sha256(data).hexdigest()[:12] + suffix)


def store_reference(
    project: Path, data: bytes, suffix: str, suffixes: Collection[str] = IMAGE_SUFFIXES
) -> str:
    """Keep a copy of a picture (or of a file of one of ``suffixes``, the first the fallback);
    returns its path relative to the project (``references/ab12.png``)."""
    target = reference_file(project, data, suffix, suffixes)
    name = target.name
    if not target.is_file():
        # Written beside the target and renamed, so a crash never leaves half a picture under a good name.
        write_atomic_bytes(target, data)
    return f"{FOLDER}/{name}"


def resolve_reference(project: Path, name: str) -> Path:
    """The stored file for a name (or ``references/<name>``); ``reference.missing`` (a
    ``Missing``) when there is none.

    Only a bare file name inside the folder is accepted, so a request cannot reach anything else.
    """
    bare = _bare(name)
    if not bare or bare != Path(bare).name or bare in (".", "..") or "\\" in bare:
        raise Missing("reference.missing", "no reference picture {name}", name=name)
    file = Path(project) / FOLDER / bare
    if not file.is_file():
        raise Missing("reference.missing", "no reference picture {name}", name=name)
    return file


def stored_or_gone(project: Path, name: str) -> Path:
    """The stored file for a name, refused as gone (a source the page still shows) when there
    is none."""
    try:
        return resolve_reference(project, name)
    except KeyError:
        raise Gone("source.not_stored", "that picture is no longer stored in the project") from None


def _bare(name: str) -> str:
    return name.split("/", 1)[1] if name.startswith(FOLDER + "/") else name


def ref_id(stored: str) -> str:
    """The source id of a stored copy (``references/ab12.png`` -> ``ref:ab12.png``)."""
    return REF_PREFIX + _bare(stored)


def is_ref(source_id: str) -> bool:
    """Whether ``source_id`` names a stored copy rather than a held render."""
    return source_id.startswith(REF_PREFIX)


def ref_name(source_id: str) -> str:
    """The stored copy's name in a ``ref:<name>`` id."""
    return source_id.removeprefix(REF_PREFIX)


def remember_origin(project: Path, name: str, origin: ReferenceOrigin) -> None:
    """Note that the stored copy ``name`` is the library picture ``origin`` (the last one kept
    under that name wins: the same content is the same picture)."""
    with _origins_lock:
        file = project_file(project, "references")
        origins = file.read()
        origins[_bare(name)] = dict(origin)
        file.write(origins)


def origin_of(project: Path, name: str) -> ReferenceOrigin | None:
    """The library picture the stored copy ``name`` was kept from, or None (a file from disk)."""
    found = project_file(project, "references").read().get(_bare(name))
    if not isinstance(found, dict) or not found.get("library_id"):
        return None
    return cast(
        ReferenceOrigin, {k: v for k, v in found.items() if k in ReferenceOrigin.__annotations__}
    )
