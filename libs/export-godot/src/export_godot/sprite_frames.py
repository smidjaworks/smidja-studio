"""A packed sheet as a Godot 4 ``SpriteFrames`` resource (``<sheet>.tres``).

An entry per animation, whose frames are ``AtlasTexture`` regions of the sheet. The sheet is
referenced by the path the sheet names (relative to the resource, or a ``res://`` path the
caller put there), so keep the two together. A trimmed frame keeps its registration through
the atlas texture's margin.
"""

from __future__ import annotations

from collections import Counter

from export_model import DEFAULT_FPS, Sheet, played

from ._text import number, quoted


def _beat(durations: list[int]) -> int:
    """The duration most frames of an animation play for (the shorter on a tie): Godot's
    speed is one frame of it, and every frame's own duration a multiple of it."""
    counts = Counter(durations)
    return min(counts, key=lambda d: (-counts[d], d))


def sprite_frames(
    atlas: Sheet, *, animation: str | None = None, fps: float = DEFAULT_FPS, loop: bool = True
) -> str:
    """The sheet as a Godot 4 ``SpriteFrames`` ``.tres``, one entry per animation."""
    animations = played(atlas, animation, fps, loop)
    frames = atlas["frames"]
    # Godot reads only "/" in a resource path, on Windows too.
    texture = atlas["sheet"]["file"].replace("\\", "/")
    lines = [
        f'[gd_resource type="SpriteFrames" load_steps={len(frames) + 2} format=3]',
        "",
        f'[ext_resource type="Texture2D" path={quoted(texture)} id="1"]',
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
    blocks: list[str] = []
    for item in animations:
        beat = _beat(item["durations"])
        entries = ", ".join(
            f'{{\n"duration": {number(ms / beat)},\n"texture": SubResource("AtlasTexture_{i}")\n}}'
            for i, ms in zip(item["frames"], item["durations"])
        )
        blocks.append(
            "{\n"
            f'"frames": [{entries}],\n'
            f'"loop": {"true" if item["loop"] == 0 else "false"},\n'
            f'"name": &{quoted(item["name"])},\n'
            f'"speed": {number(round(1000 / beat, 6))}\n'
            "}"
        )
    lines += ["[resource]", f"animations = [{', '.join(blocks)}]", ""]
    return "\n".join(lines)
