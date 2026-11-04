"""The documents the server alone writes, and who is told of each change (docs/spec/sync.md).

One store and one bus for the process: every board of every game goes through ``STORE``, so a
path has one lock however many requests reach it, and ``BUS`` is what ``/sync/stream`` tells the
pages. The page and any other writer send changes (``workbench_sync`` operations), never a
whole document, so two writers keep each other's work.
"""

from __future__ import annotations

from workbench_core.jsonstore import write_atomic
from workbench_sync import ChangeBus, DocStore

BUS = ChangeBus()
STORE = DocStore(BUS, write=write_atomic)


def tell(kind: str, **fields) -> None:
    """Something other than a document changed (``list``: a game's list of boards; ``gone``: a
    document taken away), told the same way."""
    BUS.publish({"kind": kind, **fields})
