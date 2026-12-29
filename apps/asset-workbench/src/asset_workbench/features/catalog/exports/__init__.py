"""The catalog's exports: its finished sheets to a game (``game.py``) with the sounds in use
(``sounds.py``; what a row of either says is ``told.py``), a level for each engine
(``level.py``), and the engines they write for (``engines.py``). See ``exports/__init__.py``.

What both exports ask of what they are sent is checked here once: the game's folder chosen
(``chosen_folder``) and there (``game_root``), and what to do with a file changed in the game
(``check_conflicts``)."""

from __future__ import annotations

from pathlib import Path

from sprite_workbench.web.errors import Invalid
from workbench_export import CONFLICTS
from workbench_fs import current


def chosen_folder(folder: str | None) -> Path:
    """The game's folder as typed, spaces round it dropped; ``export.no_folder`` when none is."""
    text = (folder or "").strip()
    if not text:
        raise Invalid("export.no_folder", "choose the game's folder")
    return current().typed(text)


def game_root(folder: str | None) -> Path:
    """The game's folder, which must be there (``export.folder_missing`` otherwise)."""
    root = chosen_folder(folder)
    if not root.is_dir():
        raise Invalid("export.folder_missing", "{path} is not a folder", path=root)
    return root


def check_conflicts(value: str) -> str:
    """What to do with a file changed in the game: one of ``CONFLICTS``
    (``export.conflicts_unknown`` otherwise)."""
    if value not in CONFLICTS:
        raise Invalid(
            "export.conflicts_unknown",
            "conflicts is one of {allowed}",
            allowed=", ".join(CONFLICTS),
        )
    return value
