"""Reading a list a person keeps as a JSON file: what ``tiled-set`` and sprite-workbench's
``cut-list`` both ask of one before they look at what it says. The app holds the paths an agent
names to the same rule about other computers."""

from __future__ import annotations

import json
from pathlib import Path


def read_json_list(source: Path) -> object:
    """What the file says; a ValueError, in words for whoever wrote it, when it cannot be told."""
    try:
        return json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=_once)
    except FileNotFoundError:
        raise ValueError(f"no such list: {source}") from None
    except UnicodeDecodeError:
        raise ValueError(f"{source} is not a text file in UTF-8") from None
    except json.JSONDecodeError as wrong:
        raise ValueError(
            f"{source} is not JSON: line {wrong.lineno}, column {wrong.colno}: {wrong.msg}"
        ) from None


def on_another_computer(path: str) -> bool:
    """Whether ``path`` is a share or a device (``//host/share``, either slash): opening one sends
    this computer's sign-in to it, which whoever wrote a list, or an agent, must not decide."""
    return path.replace("\\", "/").startswith("//")


def _once(told: list[tuple[str, object]]) -> dict[str, object]:
    """A JSON object, refused when it says a key twice: the last would go unnoticed."""
    made = dict(told)
    if len(made) < len(told):
        names = [name for name, _ in told]
        twice = next(name for name in names if names.count(name) > 1)
        whose = f" (the one named {made['name']!r})" if "name" in made else ""
        raise ValueError(f'the list says "{twice}" twice in one object{whose}')
    return made
