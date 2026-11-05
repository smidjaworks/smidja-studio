"""The engines the app's exports write for: export adapters (``libs/export-<engine>``), in the order
the page offers them. An adapter knows its engine's files; which engines are offered, and that a
game may take none (``plain``: the png and its atlas only), is the app's.

The sheets themselves are packed by the pack stage (sprite-packer), which writes the engine's file
through the same adapters; this list must stay within sprite-packer's ``ENGINES``.
"""

from __future__ import annotations

from export_godot import ADAPTER as GODOT
from export_json import ADAPTER as JSON
from export_model import Registry
from export_tiled import ADAPTER as TILED
from export_unity import ADAPTER as UNITY

ENGINES = Registry([GODOT, UNITY, TILED, JSON])
# No engine's file: the png and its atlas, for a game that reads the atlas itself.
PLAIN = "plain"


def engine_list() -> list[dict]:
    """Each engine as the page offers it: its name, what a person reads, what it writes, and
    whether its game folder must be its project (Godot's holds project.godot)."""
    return [
        {
            "name": adapter.name,
            "label": adapter.label,
            "writes": [kind for kind in ("sheet", "level") if adapter.writes(kind)],
            "project": adapter.recognises is not None,
        }
        for adapter in ENGINES
    ]


def sheet_engines() -> tuple[str, ...]:
    """What a game export may write a sheet for: each engine, and ``plain``."""
    return (*ENGINES.names("sheet"), PLAIN)


def sheet_suffixes(engine: str, sheet_id: str) -> list[str]:
    """The files a sheet makes, as endings of its id: the png, its atlas and the engine's file
    (``.png``, ``.json``, ``.tres``). An adapter names its file after the sheet's stem."""
    stem = sheet_id.rsplit("/", 1)[-1]
    own = [] if engine == PLAIN else [ENGINES.writer(engine, "sheet").file_of(f"{stem}.png")]
    return [".png", ".json", *(name[len(stem) :] for name in own)]
