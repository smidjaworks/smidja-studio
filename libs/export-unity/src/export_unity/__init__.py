"""Unity: a packed sheet as the ``<sheet>.png.meta`` Unity's importer reads.

The texture as a multiple-sprite sheet with one named rect per frame. Only the fields the
slicing needs are written; Unity fills in its defaults on import. A trimmed frame keeps its
registration through a pivot that sits where the untrimmed frame's centre was. Unity plays no
animations from a meta, so ``animation``, ``fps`` and ``loop`` change nothing.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from export_model import DEFAULT_FPS, Adapter, Sheet, SheetWriter

# A fixed namespace, so the same sheet always gets the same Unity GUIDs and a
# re-export does not break the references a Unity project already holds.
_UNITY_NAMESPACE = uuid.UUID("6f1c2a52-4f0e-4d1e-9a51-2b6d1b0c7e10")


def texture_meta(atlas: Sheet) -> str:
    """The sheet's Unity importer ``.meta``: a multiple-sprite texture. The GUIDs come from
    ``sheet.file``, so two sheets of one project need two names there (a path tells them apart)."""
    sheet = atlas["sheet"]
    guid = uuid.uuid5(_UNITY_NAMESPACE, sheet["file"]).hex
    names = _unique([frame["name"] for frame in atlas["frames"]])
    lines = [
        "fileFormatVersion: 2",
        f"guid: {guid}",
        "TextureImporter:",
        "  serializedVersion: 12",
        "  mipmaps:",
        "    enableMipMap: 0",
        "  textureSettings:",
        "    serializedVersion: 2",
        "    filterMode: 0",
        "    wrapU: 1",
        "    wrapV: 1",
        "  textureType: 8",
        "  spriteMode: 2",
        "  spritePixelsToUnits: 100",
        "  alphaIsTransparency: 1",
        "  spriteSheet:",
        "    serializedVersion: 2",
        "    sprites:",
    ]
    for frame, name in zip(atlas["frames"], names):
        source = frame["source"]
        # Unity measures rects from the bottom of the texture, not the top.
        y = sheet["height"] - frame["y"] - frame["h"]
        # The pivot is the untrimmed frame's centre, in the trimmed rect's terms.
        pivot_x = (source["w"] / 2 - source["offset_x"]) / frame["w"]
        pivot_y = (frame["h"] - (source["h"] / 2 - source["offset_y"])) / frame["h"]
        custom = abs(pivot_x - 0.5) > 1e-9 or abs(pivot_y - 0.5) > 1e-9
        lines += [
            "    - serializedVersion: 2",
            f"      name: {name}",
            "      rect:",
            "        serializedVersion: 2",
            f"        x: {frame['x']}",
            f"        y: {y}",
            f"        width: {frame['w']}",
            f"        height: {frame['h']}",
            f"      alignment: {9 if custom else 0}",
            f"      pivot: {{x: {_short(pivot_x)}, y: {_short(pivot_y)}}}",
            "      border: {x: 0, y: 0, z: 0, w: 0}",
            f"      spriteID: {uuid.uuid5(_UNITY_NAMESPACE, sheet['file'] + '/' + name).hex}",
        ]
    lines += ["  userData:", "  assetBundleName:", "  assetBundleVariant:", ""]
    return "\n".join(lines)


def _short(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".") or "0"


def _unique(names: list[str]) -> list[str]:
    """Unity keys sprites by name, so two frames may not share one."""
    taken = set(names)
    used: set[str] = set()
    out: list[str] = []
    for name in names:
        unique, count = name, 0
        # A name already given, or one a later frame holds as its own: count on until free.
        while unique in used or (count and unique in taken):
            count += 1
            unique = f"{name}_{count}"
        used.add(unique)
        out.append(unique)
    return out


def _render(
    atlas: Sheet, *, animation: str | None = None, fps: float = DEFAULT_FPS, loop: bool = True
) -> str:
    return texture_meta(atlas)


def sheet_file(sheet: str) -> str:
    """The meta beside ``sheet``: ``fox.png`` -> ``fox.png.meta``."""
    return sheet.replace("\\", "/").rsplit("/", 1)[-1] + ".meta"


def is_project(root: Path) -> bool:
    """Whether ``root`` is a Unity project's folder: it holds ``Assets/`` and ``ProjectSettings/``."""
    root = Path(root)
    return (root / "Assets").is_dir() and (root / "ProjectSettings").is_dir()


ADAPTER = Adapter(
    name="unity",
    label="Unity",
    sheet=SheetWriter(file_of=sheet_file, render=_render),
    recognises=is_project,
)

__all__ = ["ADAPTER", "is_project", "sheet_file", "texture_meta"]
