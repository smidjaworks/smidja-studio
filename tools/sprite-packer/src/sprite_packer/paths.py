"""How a written file names the folder it was made from."""

from __future__ import annotations

import os
from pathlib import Path


def folder_seen_from(folder: Path, here: Path | None) -> str:
    """``folder`` as a path from ``here``: relative, or absolute when there is no ``here`` or
    no relative path reaches it (another drive). animation-builder keeps the same as
    ``animate._folder_seen_from``, since tools stand alone."""
    if here is not None:
        try:
            return Path(os.path.relpath(folder.resolve(), here.resolve())).as_posix()
        except ValueError:
            pass
    return folder.resolve().as_posix()
