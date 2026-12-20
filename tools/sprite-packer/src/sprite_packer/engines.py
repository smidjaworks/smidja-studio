"""Describe a packed sheet in the formats game engines load directly.

The atlas JSON is this tool's own; an engine wants its own description of the same
rectangles. The engines are adapters of their own (``libs/export-godot``,
``libs/export-unity``, ``libs/export-aseprite``), each reading nothing but the atlas
:func:`~sprite_packer.sheet.build_atlas` returns, so a sheet packed earlier can be exported
again from its ``.json`` alone. :data:`ADAPTERS` is the ones this tool offers:

* ``godot`` -- a Godot 4 ``SpriteFrames`` resource (``<sheet>.tres``).
* ``aseprite`` -- Aseprite's JSON export in its array form (``<sheet>.aseprite.json``).
* ``unity`` -- the ``<sheet>.png.meta`` Unity's importer reads.
"""

from __future__ import annotations

from pathlib import Path

from export_aseprite import ADAPTER as ASEPRITE
from export_godot import ADAPTER as GODOT
from export_model import DEFAULT_FPS, Registry
from export_unity import ADAPTER as UNITY

ADAPTERS = Registry([GODOT, ASEPRITE, UNITY])
ENGINES = ADAPTERS.names("sheet")

__all__ = ["ADAPTERS", "DEFAULT_FPS", "ENGINES", "export_path", "render_export", "write_exports"]


def export_path(sheet: Path, engine: str) -> Path:
    """Where ``engine``'s file for ``sheet`` goes: always beside it."""
    return sheet.with_name(ADAPTERS.writer(engine, "sheet").file_of(sheet.name))


def render_export(
    atlas: dict,
    engine: str,
    *,
    animation: str | None = None,
    fps: float = DEFAULT_FPS,
    loop: bool = True,
) -> str:
    """One engine's file for ``atlas``, as the text that would be written."""
    return ADAPTERS.writer(engine, "sheet").render(atlas, animation=animation, fps=fps, loop=loop)


def write_exports(
    atlas: dict,
    sheet: str | Path,
    engines: list[str] | tuple[str, ...],
    *,
    animation: str | None = None,
    fps: float = DEFAULT_FPS,
    loop: bool = True,
) -> list[dict]:
    """Write each engine's file beside ``sheet``; return what was written.

    The files describe the atlas's ``animations``; with none, or with
    ``animation`` named, one animation over the whole sheet (called
    ``animation``, default the sheet's stem) at ``fps``. Every engine is
    checked before anything is written, so a bad name leaves no
    half-finished set behind.
    """
    sheet = Path(sheet)
    unknown = [e for e in engines if e not in ENGINES]
    if unknown:
        raise ValueError(f"engine must be one of {', '.join(ENGINES)}, not {unknown[0]!r}")
    if not fps > 0:
        raise ValueError("fps must be above 0")
    if animation is None and not atlas.get("animations"):
        animation = sheet.stem
    rendered = [
        (
            engine,
            export_path(sheet, engine),
            render_export(atlas, engine, animation=animation, fps=fps, loop=loop),
        )
        for engine in dict.fromkeys(engines)
    ]
    written = []
    for engine, path, text in rendered:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        written.append({"engine": engine, "file": path.name})
    return written
