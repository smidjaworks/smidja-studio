"""Where a project keeps the workbench's own state: ``<project>/.asset-workbench/``.

Like an IDE's settings folder, it holds what only the workbench reads (the render
index, the waiting renders, the groups of looks, the chosen
pipeline) so the project folder itself is left to the person's files: renders,
frames and the build output. A prompt batch goes to ``forge-prompts`` by an explicit export.

Projects opened before this folder existed kept these files loose in the folder;
``adopt_legacy`` moves them in, and ``readable`` lets a read-only caller (the
landing page's cards, which never open a Studio) find them before that happens.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from workbench_core.jsonstore import JsonFile

DIRNAME = ".asset-workbench"


@dataclass(frozen=True)
class StateFile:
    """One file the workbench keeps per project: its name in DIRNAME and what it holds."""

    name: str
    kind: type = dict
    indent: int = 2
    sort_keys: bool = False
    legacy: str | None = None  # where projects from before DIRNAME kept it, relative to the project


# Every per-project JSON file, by the key the code asks for it with. A new file is
# one line here; reading, writing, corrupt-file handling and adoption follow.
STATE = {
    "prompts": StateFile("prompts.json", legacy="prompts.json"),
    "waiting": StateFile("waiting.json", list, legacy="waiting.json"),
    "queue": StateFile("render_queue.json", list),
    "looks": StateFile("looks.json", legacy="looks.json"),
    "pipeline": StateFile("pipeline.json", legacy="pipeline.json"),
    "images": StateFile("images.json", list, legacy="renders/images.json"),
    "recipe": StateFile("recipe.json", legacy="renders/recipe.json"),
    "refine": StateFile("refine.json", list),
    "recipe_runs": StateFile("recipe_runs.json", list),
    "recipes": StateFile("recipes.json", list),
    "preferences": StateFile("preferences.json", sort_keys=True),
    "sources": StateFile("sources.json", list),
    "tabs": StateFile("tabs.json"),
    "board": StateFile("board.json"),
    "boards": StateFile("boards.json"),
    "kept": StateFile("kept.json", list),
    # The looks the game keeps for recolouring its sets (features/frames/recolour.py).
    "recolours": StateFile("recolours.json"),
    "references": StateFile("references.json", sort_keys=True),
}

# Each state file's old place, relative to the project, by its name in DIRNAME.
LEGACY = {f.name: f.legacy for f in STATE.values() if f.legacy}


def state_dir(folder: str | Path) -> Path:
    return Path(folder) / DIRNAME


def state_file(folder: str | Path, name: str) -> Path:
    """Where ``name`` lives for this project; nothing is created."""
    return state_dir(folder) / name


def project_file(folder: str | Path, key: str) -> JsonFile:
    """The project's state file ``key`` (a key of STATE), to read and write."""
    spec = STATE[key]
    return JsonFile(
        state_file(folder, spec.name), spec.kind, indent=spec.indent, sort_keys=spec.sort_keys
    )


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
