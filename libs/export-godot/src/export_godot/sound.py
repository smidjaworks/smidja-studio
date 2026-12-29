"""A sound and its takes as a Godot 4 ``AudioStreamRandomizer`` (``<sound>.tres``): the game plays
the one file, and Godot picks a take each time, never the same twice in a row.

One even for a single take, so what the game loads stays as it was when another is made. A loop is
the takes' own: Godot reads it from a wav's loop points when it imports the file.
"""

from __future__ import annotations

from export_model import Sound

from ._text import quoted


def sound_file(sound: str) -> str:
    """The resource beside a sound's takes: ``jump`` -> ``jump.tres``."""
    return f"{sound}.tres"


def randomizer(sound: Sound) -> str:
    """The sound as an ``AudioStreamRandomizer`` ``.tres``, a stream per take."""
    # Godot reads only "/" in a resource path, on Windows too.
    takes = [take.replace("\\", "/") for take in sound["takes"]]
    lines = [
        f'[gd_resource type="AudioStreamRandomizer" load_steps={len(takes) + 1} format=3]',
        "",
    ]
    for i, take in enumerate(takes, start=1):
        lines.append(f'[ext_resource type="AudioStream" path={quoted(take)} id="{i}"]')
    lines += ["", "[resource]", f"streams_count = {len(takes)}"]
    lines += [f'stream_{i}/stream = ExtResource("{i + 1}")' for i in range(len(takes))]
    return "\n".join([*lines, ""])
