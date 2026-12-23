"""Where a project keeps the workbench's own state: ``<project>/.asset-workbench/``.

Like an IDE's settings folder, it holds what only the workbench reads (the render
index, the waiting renders, the groups of looks, the chosen
pipeline) so the project folder itself is left to the person's files: renders,
frames and the build output. A prompt batch goes to ``forge-prompts`` by an explicit export.

``folder`` is always the game's *work root* (``projects.work_root``): its folder, or for a game in
a Godot project ``<project>/smidja/`` (ADR 0006), so the state goes where the work goes.
"""

from __future__ import annotations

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


# Every per-project JSON file, by the key the code asks for it with. A new file is
# one line here; reading, writing and corrupt-file handling follow.
STATE = {
    "prompts": StateFile("prompts.json"),
    "queue": StateFile("render_queue.json", list),
    "looks": StateFile("looks.json"),
    "pipeline": StateFile("pipeline.json"),
    "images": StateFile("images.json", list),
    "recipe": StateFile("recipe.json"),
    "refine": StateFile("refine.json", list),
    "recipe_runs": StateFile("recipe_runs.json", list),
    "recipes": StateFile("recipes.json", list),
    "preferences": StateFile("preferences.json", sort_keys=True),
    "sources": StateFile("sources.json", list),
    "tabs": StateFile("tabs.json"),
    "board": StateFile("board.json"),
    "boards": StateFile("boards.json"),
    # The looks the game keeps for recolouring its sets (features/frames/recolour.py).
    "recolours": StateFile("recolours.json"),
    "references": StateFile("references.json", sort_keys=True),
    # A game in a Godot project: its art folder and when it was last synced (godot_sync.py).
    "godot": StateFile("godot.json", sort_keys=True),
    # What each file synced into a Godot project was made from, by its res:// path (made_by.py).
    "godot_origins": StateFile("godot-origins.json", sort_keys=True),
    # Which game this is, kept in it so it moves with the folder (game_ids.py).
    "game": StateFile("game.json", sort_keys=True),
}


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
