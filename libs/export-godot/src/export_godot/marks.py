"""What a host says of a file it wrote, kept in the file as Godot metadata: ``metadata/<name>`` on
the resource (``.tres``) or on the scene's root node (``.tscn``), a Dictionary of strings. Godot
shows it in the inspector, keeps it when the file is saved there, and answers it to a script as
``get_meta(name)``."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping

from ._text import quoted

# Where a file's own properties start: a resource's section, or the scene's first node (the root).
_OWN = re.compile(r"^\[(?:resource|node [^\n]*)\]$", re.MULTILINE)
_STRING = r'"(?:[^"\\]|\\.)*"'


def with_mark(text: str, name: str, values: Mapping[str, str]) -> str:
    """``text`` (a ``.tres`` or ``.tscn`` this library wrote) with ``values`` as its metadata
    ``name``; as it was when it has no resource or node to carry it."""
    found = _OWN.search(text)
    if found is None:
        return text
    rows = ",\n".join(f"{quoted(key)}: {quoted(value)}" for key, value in values.items())
    after = text.find("\n[", found.end())
    end = len(text) if after < 0 else after
    own = text[found.end() : end].rstrip("\n")
    left = text[found.end() + len(own) : end]
    return f"{text[: found.end()]}{own}\nmetadata/{name} = {{\n{rows}\n}}{left}{text[end:]}"


def read_mark(text: str, name: str) -> dict[str, str]:
    """The metadata ``name`` of a ``.tres`` or ``.tscn``, written here or saved again by Godot;
    empty when it has none. Only strings are read."""
    held = re.search(
        rf"^metadata/{re.escape(name)} = \{{((?:{_STRING}|[^}}\"])*)\}}", text, re.MULTILINE
    )
    if held is None:
        return {}
    pairs = re.findall(rf"({_STRING}):\s*({_STRING})", held.group(1))
    return {_said(key): _said(value) for key, value in pairs}


def _said(literal: str) -> str:
    try:
        return str(json.loads(literal))
    except ValueError:  # an escape of Godot's own
        return literal[1:-1]
