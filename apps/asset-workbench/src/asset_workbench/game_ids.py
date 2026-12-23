"""A game's id: which game it is, wherever its folder is.

The id is kept inside the game, in its work root's ``.asset-workbench/game.json`` (see
``projectdir``), so it travels with the folder: to another drive, another machine, from Windows
to Linux. What names a game's items for good (the history's links, ``lineage``) names it by this
id, never by its folder.

It is written once, the first time something needs it, and never changed. A listed game takes
the id its entry in the list already has; a game opened from the command line, or one no list
holds, gets a new one the same way.
"""

from __future__ import annotations

import threading
import uuid
from pathlib import Path
from typing import TypedDict

from workbench_fs import current

from .projectdir import project_file


class GameFile(TypedDict):
    """``game.json``: the game's id."""

    id: str


# Two threads asking for a new game's id at once must not each write their own.
_MAKING = threading.Lock()


def read(folder: str | Path) -> str | None:
    """The id kept in the game at ``folder``, or None when it has none yet."""
    held = project_file(folder, "game").read()
    value = held.get("id") if isinstance(held, dict) else None
    return value if isinstance(value, str) and value and not is_path(value) else None


def of(folder: str | Path, listed_id: str | None = None) -> str | None:
    """The game at ``folder``'s id, written into it the first time: ``listed_id`` (its entry's
    id in the games list) when given, else a new one. None when ``folder`` is not a folder: an id
    kept nowhere would not be the same the next time."""
    with _MAKING:
        held = read(folder)
        if held is not None:
            return held
        if not Path(folder).is_dir():
            return None
        made = listed_id if listed_id and not is_path(listed_id) else uuid.uuid4().hex[:12]
        project_file(folder, "game").write(GameFile(id=made))
        return made


def is_path(value: str) -> bool:
    """Whether ``value`` is a folder's path rather than a game's id (an id has no separator).
    Either slash counts, so a Windows path read on Linux is still one."""
    return "/" in value or "\\" in value


def slashed(path: str | Path) -> str:
    """A path as two compare it whatever wrote it: forward slashes, no trailing one, in the case
    this system compares."""
    return current().fold(str(path).replace("\\", "/").rstrip("/"))
