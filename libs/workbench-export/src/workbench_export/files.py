"""What an export hands to a target: the files it would write, and what it held back and why."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Held:
    """Something the export could not carry: a layer with no picture, a slot not approved."""

    name: str
    why: str


@dataclass
class FileSet:
    """``files`` maps a path under the target's folder (``/`` separated) to its bytes, or to a file
    on disk whose bytes are copied. ``primary`` (the scene, the manifest) comes first in a plan."""

    files: dict[str, bytes | Path] = field(default_factory=dict)
    held: list[Held] = field(default_factory=list)
    primary: str | None = None


def data_of(content: bytes | Path) -> bytes:
    return content if isinstance(content, bytes) else Path(content).read_bytes()


def size_of(content: bytes | Path) -> int:
    return len(content) if isinstance(content, bytes) else Path(content).stat().st_size
