"""Copies of the pictures prompts were made from, kept inside the project.

A render id only lives until the server restarts, a library entry can be removed,
and a file dropped from disk is gone once the dialog closes. So when a picture is
described, a copy goes into ``<project>/references/``, named by its content so the
same picture is never stored twice. ``prompts.json`` points at it by that name.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

FOLDER = "references"
_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def store_reference(project: Path, data: bytes, suffix: str) -> str:
    """Keep a copy of a picture; returns its path relative to the project (``references/ab12.png``)."""
    suffix = suffix.lower() if suffix.lower() in _SUFFIXES else ".png"
    name = hashlib.sha256(data).hexdigest()[:12] + suffix
    target = Path(project) / FOLDER / name
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        # Written beside the target and renamed, so a crash never leaves half a picture under a good name.
        scratch = target.with_name(name + ".part")
        scratch.write_bytes(data)
        os.replace(scratch, target)
    return f"{FOLDER}/{name}"


def resolve_reference(project: Path, name: str) -> Path:
    """The stored file for a name (or ``references/<name>``); ``KeyError`` when there is none.

    Only a bare file name inside the folder is accepted, so a request cannot reach anything else.
    """
    bare = name.split("/", 1)[1] if name.startswith(FOLDER + "/") else name
    if not bare or bare != Path(bare).name or bare in (".", "..") or "\\" in bare:
        raise KeyError(name)
    file = Path(project) / FOLDER / bare
    if not file.is_file():
        raise KeyError(name)
    return file
