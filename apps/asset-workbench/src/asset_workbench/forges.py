"""The forges the writer writes for: prompt-forge's built-in ones and those the person imported.

A forge is prompt-forge's per-model translator, one Markdown file (TOML front matter, then the
model's formatting rules; tools/prompt-forge/README.md#forges). The imported ones are kept as
``<id>.md`` in ``forges/`` in the workbench home, beside the settings, so every game has them.
The app hands ``use_store`` the store as it starts; ``loaded()`` reads the folder afresh, so the
writer, the target-model setting and ``/forges.json`` agree the moment one is added or removed.

A forge's text is a contract for prompt-forge's writer alone. It reaches a model only through
``prompt_forge.system_prompt`` (the prompts stage), never a turn that offers tools (the board's
chat, the recipes planner): ``tests/core/test_forges_stay_out_of_tool_turns.py`` holds that.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TypedDict

from prompt_forge.forges import Forge, ForgeError, builtin_forges, gathered, read_forge
from workbench_core.jsonstore import write_atomic_bytes

log = logging.getLogger(__name__)


class ForgeRow(TypedDict):
    """A forge as ``/forges.json`` lists it."""

    id: str
    name: str
    description: str
    kind: str
    imported: bool


class ForgeStore:
    """The imported forges, one file each in ``folder``."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def imported(self) -> list[Forge]:
        """The imported forges by file name; a file that no longer reads, or whose id another
        already has, is skipped (and logged) rather than taking the writer down with it."""
        if not self.folder.is_dir():
            return []
        held = {forge.id for forge in builtin_forges()}
        kept: list[Forge] = []
        for path in sorted(self.folder.glob("*.md")):
            try:
                forge = read_forge(path)
            except (OSError, ForgeError) as error:
                log.warning("forge %s skipped: %s", path.name, error)
                continue
            if forge.id in held:
                log.warning("forge %s skipped: %s is a forge already", path.name, forge.id)
                continue
            held.add(forge.id)
            kept.append(forge)
        return kept

    def loaded(self) -> dict[str, Forge]:
        """Every forge the writer can write for, by id: the built-in ones, then the imported."""
        return gathered([*builtin_forges(), *self.imported()])

    def add(self, forge: Forge, data: bytes) -> Forge:
        """Keep an imported forge's file (``data``, as it was handed in) as ``<id>.md``; raises
        ``ForgeError`` when its id is a forge's already."""
        gathered([*self.loaded().values(), forge])
        path = self.folder / f"{forge.id}.md"
        write_atomic_bytes(path, data)
        return read_forge(path)

    def remove(self, forge_id: str) -> None:
        """Forget an imported forge: its file goes (the caller has refused a built-in one)."""
        for forge in self.imported():
            if forge.id == forge_id and forge.path is not None:
                forge.path.unlink(missing_ok=True)


def row(forge: Forge) -> ForgeRow:
    return {
        "id": forge.id,
        "name": forge.name,
        "description": forge.description,
        "kind": forge.kind,
        "imported": not forge.builtin,
    }


_store: ForgeStore | None = None


def use_store(store: ForgeStore | None) -> None:
    """The store ``loaded()`` reads (``None``: the built-in forges only)."""
    global _store
    _store = store


def loaded() -> dict[str, Forge]:
    """Every forge the writer can write for now, by id."""
    if _store is None:
        return gathered(builtin_forges())
    return _store.loaded()


__all__ = ["ForgeRow", "ForgeStore", "loaded", "row", "use_store"]
