"""Describe a packed sheet in the formats game engines load directly.

The atlas JSON is this tool's own; an engine wants its own description of
the same rectangles. Each writer here reads nothing but the atlas
:func:`~sprite_packer.sheet.build_atlas` returns, so a sheet packed earlier can
be exported again from its ``.json`` alone.

* ``godot`` -- a Godot 4 ``SpriteFrames`` resource (``<sheet>.tres``): one
  animation whose frames are ``AtlasTexture`` regions of the sheet. The sheet
  is referenced by a path relative to the resource, so keep the two together.
* ``aseprite`` -- Aseprite's JSON export in its array form
  (``<sheet>.aseprite.json``), with a frame tag spanning every frame. Most 2D
  engines and loaders read this one (Phaser, LÖVE libraries, Defold, ...).
* ``unity`` -- the ``<sheet>.png.meta`` Unity's importer reads: the texture
  as a multiple-sprite sheet with one named rect per frame. Only the fields the
  slicing needs are written; Unity fills in its defaults on import.

Trimmed frames keep their registration everywhere: Godot through the atlas
texture's margin, Aseprite through ``spriteSourceSize``, and Unity through a
pivot that sits where the untrimmed frame's centre was.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

ENGINES = ("godot", "aseprite", "unity")

DEFAULT_FPS = 12.0

# A fixed namespace, so the same sheet always gets the same Unity GUIDs and a
# re-export does not break the references a Unity project already holds.
_UNITY_NAMESPACE = uuid.UUID("6f1c2a52-4f0e-4d1e-9a51-2b6d1b0c7e10")


def export_path(sheet: Path, engine: str) -> Path:
    """Where ``engine``'s file for ``sheet`` goes: always beside it."""
    if engine == "godot":
        return sheet.with_suffix(".tres")
    if engine == "aseprite":
        return sheet.with_suffix(".aseprite.json")
    if engine == "unity":
        return sheet.with_name(sheet.name + ".meta")
    raise ValueError(f"engine must be one of {', '.join(ENGINES)}")


def _check(fps: float) -> None:
    if not fps > 0:
        raise ValueError("fps must be above 0")


def _number(value: float) -> str:
    """A float as Godot writes one: always with a decimal point."""
    text = repr(float(value))
    return text if "." in text or "e" in text else text + ".0"


def _quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def godot_sprite_frames(
    atlas: dict, *, animation: str, fps: float = DEFAULT_FPS, loop: bool = True
) -> str:
    """The sheet as a Godot 4 ``SpriteFrames`` ``.tres``."""
    _check(fps)
    frames = atlas["frames"]
    lines = [
        f'[gd_resource type="SpriteFrames" load_steps={len(frames) + 2} format=3]',
        "",
        f'[ext_resource type="Texture2D" path={_quoted(atlas["sheet"]["file"])} id="1"]',
        "",
    ]
    for i, frame in enumerate(frames):
        source = frame["source"]
        lines += [
            f'[sub_resource type="AtlasTexture" id="AtlasTexture_{i}"]',
            'atlas = ExtResource("1")',
            f"region = Rect2({frame['x']}, {frame['y']}, {frame['w']}, {frame['h']})",
        ]
        # The margin pads a trimmed frame back out to its source size, so it
        # draws where the untrimmed one would have.
        pad_w = source["w"] - frame["w"]
        pad_h = source["h"] - frame["h"]
        if source["offset_x"] or source["offset_y"] or pad_w or pad_h:
            lines.append(
                f"margin = Rect2({source['offset_x']}, {source['offset_y']}, {pad_w}, {pad_h})"
            )
        lines.append("")
    entries = ", ".join(
        f'{{\n"duration": 1.0,\n"texture": SubResource("AtlasTexture_{i}")\n}}'
        for i in range(len(frames))
    )
    lines += [
        "[resource]",
        "animations = [{",
        f'"frames": [{entries}],',
        f'"loop": {"true" if loop else "false"},',
        f'"name": &{_quoted(animation)},',
        f'"speed": {_number(fps)}',
        "}]",
        "",
    ]
    return "\n".join(lines)


def aseprite_json(
    atlas: dict, *, animation: str, fps: float = DEFAULT_FPS, loop: bool = True
) -> dict:
    """The sheet as Aseprite's JSON export (array form, one frame tag)."""
    _check(fps)
    duration = round(1000 / fps)
    frames = []
    for frame in atlas["frames"]:
        source = frame["source"]
        trimmed = (frame["w"], frame["h"]) != (source["w"], source["h"])
        frames.append(
            {
                "filename": frame["file"],
                "frame": {"x": frame["x"], "y": frame["y"], "w": frame["w"], "h": frame["h"]},
                "rotated": False,
                "trimmed": trimmed,
                "spriteSourceSize": {
                    "x": source["offset_x"],
                    "y": source["offset_y"],
                    "w": frame["w"],
                    "h": frame["h"],
                },
                "sourceSize": {"w": source["w"], "h": source["h"]},
                "duration": duration,
            }
        )
    tag = {"name": animation, "from": 0, "to": max(0, len(frames) - 1), "direction": "forward"}
    if not loop:
        # Aseprite's own way of saying "play once".
        tag["repeat"] = "1"
    return {
        "frames": frames,
        "meta": {
            "app": "sprite-packer",
            "version": "1",
            "image": atlas["sheet"]["file"],
            "format": "RGBA8888",
            "size": {"w": atlas["sheet"]["width"], "h": atlas["sheet"]["height"]},
            "scale": "1",
            "frameTags": [tag],
        },
    }


def unity_meta(atlas: dict) -> str:
    """The sheet's Unity importer ``.meta``: a multiple-sprite texture."""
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
        "  textureType: 8",
        "  spriteMode: 2",
        "  spritePixelsToUnits: 100",
        "  alphaIsTransparency: 1",
        "  filterMode: 0",
        "  wrapU: 1",
        "  wrapV: 1",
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
    seen: dict[str, int] = {}
    out = []
    for name in names:
        count = seen.get(name, 0)
        seen[name] = count + 1
        out.append(name if count == 0 else f"{name}_{count}")
    return out


def render_export(
    atlas: dict,
    engine: str,
    *,
    animation: str,
    fps: float = DEFAULT_FPS,
    loop: bool = True,
) -> str:
    """One engine's file for ``atlas``, as the text that would be written."""
    if engine == "godot":
        return godot_sprite_frames(atlas, animation=animation, fps=fps, loop=loop)
    if engine == "aseprite":
        return json.dumps(aseprite_json(atlas, animation=animation, fps=fps, loop=loop), indent=2)
    if engine == "unity":
        return unity_meta(atlas)
    raise ValueError(f"engine must be one of {', '.join(ENGINES)}")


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

    ``animation`` names the one animation (default: the sheet's stem). Every
    engine is checked before anything is written, so a bad name leaves no
    half-finished set behind.
    """
    sheet = Path(sheet)
    unknown = [e for e in engines if e not in ENGINES]
    if unknown:
        raise ValueError(f"engine must be one of {', '.join(ENGINES)}, not {unknown[0]!r}")
    _check(fps)
    name = animation or sheet.stem
    rendered = [
        (engine, export_path(sheet, engine), render_export(atlas, engine, animation=name, fps=fps, loop=loop))
        for engine in dict.fromkeys(engines)
    ]
    written = []
    for engine, path, text in rendered:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append({"engine": engine, "file": path.name})
    return written
