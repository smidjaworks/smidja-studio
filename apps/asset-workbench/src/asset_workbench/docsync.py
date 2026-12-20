"""The documents the server alone writes, and who is told of each change (docs/spec/sync.md).

One store and one bus for the process: every board of every game goes through ``STORE``, so a
path has one lock however many requests reach it, and ``BUS`` is what ``/sync/stream`` tells the
pages. The page and any other writer send changes (``workbench_sync`` operations), never a
whole document, so two writers keep each other's work.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from workbench_core.jsonstore import write_atomic
from workbench_sync import ChangeBus, DocStore

BUS = ChangeBus()
STORE = DocStore(BUS, write=write_atomic)


def scope_of(folder: str | Path) -> str:
    """The game whose folder this is, as a short token: every event about its documents carries
    it (``scope``), so ``/sync/stream`` under a game's prefix tells only that game's changes, and
    the page keeps unsent changes under it."""
    return hashlib.sha256(str(Path(folder).resolve()).encode("utf-8")).hexdigest()[:12]


def tell(kind: str, scope: str, **fields: object) -> None:
    """Something other than a document changed in the game ``scope`` (``list``: its list of
    boards; ``gone``: a document taken away), told the same way."""
    BUS.publish({"kind": kind, "scope": scope, **fields})
