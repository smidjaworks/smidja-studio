"""Values as Godot's text resources write them."""

from __future__ import annotations

import json


def number(value: float) -> str:
    """A float as Godot writes one: always with a decimal point."""
    text = repr(float(value))
    return text if "." in text or "e" in text else text + ".0"


def quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)
