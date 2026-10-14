"""Where a project keeps the workbench's own state: ``<project>/.asset-workbench/``.

Like an IDE's settings folder, it holds what only the workbench reads (the render
index, the activity log, the waiting renders, the groups of looks, the chosen
pipeline) so the project folder itself is left to the person's files: renders,
frames and the build output. A prompt batch goes to ``forge-prompts`` by an explicit export.

Projects opened before this folder existed kept these files loose in the folder;
``adopt_legacy`` moves them in, and ``readable`` lets a read-only caller (the
landing page's cards, which never open a Studio) find them before that happens.
"""

from __future__ import annotations

import os
from pathlib import Path

DIRNAME = ".asset-workbench"

# Each state file's old place, relative to the project, by its name in DIRNAME.
LEGACY = {
    "prompts.json": "prompts.json",
    "events.json": "events.json",
    "waiting.json": "waiting.json",
    "looks.json": "looks.json",
    "pipeline.json": "pipeline.json",
    "images.json": "renders/images.json",
    "recipe.json": "renders/recipe.json",
}


def state_dir(folder: str | Path) -> Path:
    return Path(folder) / DIRNAME


def state_file(folder: str | Path, name: str) -> Path:
    """Where ``name`` lives for this project; nothing is created."""
    return state_dir(folder) / name


def readable(folder: str | Path, name: str) -> Path:
    """The file to read: the new place, or the old one for a project not yet adopted."""
    path = state_file(folder, name)
    if path.exists():
        return path
    old = Path(folder) / LEGACY.get(name, name)
    return old if old.exists() else path


def adopt_legacy(folder: str | Path) -> list[str]:
    """Move any state files still loose in the project into DIRNAME; the names moved.

    A file already in DIRNAME wins and the old one is left alone, so nothing is ever
    overwritten. A folder that cannot be written to (read-only media) still opens:
    the failure is swallowed, and that project simply starts without its history.
    """
    folder = Path(folder)
    moved: list[str] = []
    for name, old_rel in LEGACY.items():
        old = folder / old_rel
        new = state_file(folder, name)
        try:
            if not old.is_file() or new.exists():
                continue
            new.parent.mkdir(parents=True, exist_ok=True)
            os.replace(old, new)
        except OSError:
            continue
        moved.append(name)
    return moved
