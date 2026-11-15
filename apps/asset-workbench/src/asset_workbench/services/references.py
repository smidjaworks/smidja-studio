"""Copies of the pictures prompts were made from, kept inside the project.

A render id only lives until the server restarts, a library entry can be removed,
and a file dropped from disk is gone once the dialog closes. So when a picture is
described, a copy goes into ``<project>/references/``, named by its content so the
same picture is never stored twice. ``prompts.json`` points at it by that name.
"""

from __future__ import annotations

import hashlib
from collections.abc import Collection
from pathlib import Path

from sprite_workbench.web.errors import Missing
from workbench_core.jsonstore import write_atomic_bytes

from ..frameset import IMAGE_SUFFIXES

FOLDER = "references"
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
    """The stored file for a name (or ``references/<name>``); ``KeyError`` when there is none.

    Only a bare file name inside the folder is accepted, so a request cannot reach anything else.
    """
    bare = name.split("/", 1)[1] if name.startswith(FOLDER + "/") else name
    if not bare or bare != Path(bare).name or bare in (".", "..") or "\\" in bare:
        raise Missing("reference.missing", "no reference picture {name}", name=name)
    file = Path(project) / FOLDER / bare
    if not file.is_file():
        raise Missing("reference.missing", "no reference picture {name}", name=name)
    return file
