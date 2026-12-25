"""Linux and macOS: names compared as they are, ``$NAME`` and ``~``, a rename that readers do not
hold up.

macOS compares names in any case by default, but a disk may be set otherwise; it is answered as
Linux is, as Python's own ``os.path.normcase`` does.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path

from .system import FileSystem

_VARIABLE = re.compile(r"\$(?:\{(\w+)\}|(\w+))")


class Posix(FileSystem):
    folds_case = False

    def __init__(self, name: str = "linux") -> None:
        self.name = name

    def fold(self, text: str) -> str:
        return text

    def home(self, env: Mapping[str, str]) -> Path:
        return Path(env["HOME"]) if env.get("HOME") else Path.home()

    def expand(self, text: str, env: Mapping[str, str]) -> str:
        return _VARIABLE.sub(lambda m: env.get(m.group(1) or m.group(2), m.group(0)), text)

    def from_url(self, host: str, path: str) -> str:
        return path

    def replace(self, temp: Path, path: Path) -> None:
        os.replace(temp, path)

    def move_folder(self, folder: Path, target: Path) -> None:
        os.rename(folder, target)

    def read_bytes(self, path: Path) -> bytes:
        return path.read_bytes()
