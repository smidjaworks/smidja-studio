"""Documents the server alone writes, each a JSON file, changed by operations.

A document's file holds the document and its ``rev``, raised by one each time it changes. Every
write of one path holds that path's lock, whichever object asked, so two requests changing the
same document never lose each other's change.

A batch carries who sent it (``client``) and its ``seq``: a batch sent again (its answer was
lost) is answered again, not applied twice.

The store remembers what it last wrote of each file. A file found otherwise was edited by hand
while the server ran: it is taken as it is, its ``rev`` raised, and listeners told, so a page
holding the document rereads it rather than writing over it.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from .bus import ChangeBus
from .ops import VERSION, Doc, Op, Shape, apply, validate

REMEMBERED = 64
REV = "rev"


@dataclass(frozen=True)
class Batch:
    """Changes from one writer: ``ops`` in order; ``client`` and ``seq`` name it for a retry."""

    # As sent: checked when the batch is applied.
    ops: Sequence[object]
    client: str = ""
    seq: int = 0
    v: int = VERSION


@dataclass(frozen=True)
class _Told:
    """What a change's event says of it: the document's key and scope, who sent it, its seq."""

    key: str
    scope: str
    client: str
    seq: int


@dataclass(frozen=True)
class Written:
    """A document after a write: as cleaned and kept, its rev, and the operations ignored."""

    doc: Doc
    rev: int
    ignored: list[Op] = field(default_factory=list[Op])
    repeated: bool = False


def write_text(path: Path, text: str) -> None:
    """Written whole or not at all: a file beside it, flushed to disk, then renamed over it.

    The same as workbench-core's ``write_atomic`` (see CONTRIBUTING's copies that stay): a temp
    name per write, fsync, a short retry where Windows refuses the rename, the temp removed on
    any failure.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with open(tmp, "wb") as handle:
            handle.write(text.encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        # Windows refuses os.replace while another replace of the same target is in flight.
        for attempt in range(10):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.01 * (attempt + 1))
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _set_aside(path: Path) -> None:
    try:
        path.rename(path.with_name(f"{path.name}.corrupt-{int(time.time())}"))
    except OSError:
        pass


class DocStore:
    """Every document the server writes, by path. ``bus`` hears each change as
    ``{kind: "doc", doc: key, rev, client, batch}``, plus ``scope`` when the caller named whose
    document it is (a host's token, such as its game), so a listener can hear one scope's
    changes only; ``write`` writes a file whole."""

    def __init__(
        self,
        bus: ChangeBus | None = None,
        *,
        write: Callable[[Path, str], None] = write_text,
        remembered: int = REMEMBERED,
    ) -> None:
        self.bus = bus
        self._write_file = write
        self._remembered = remembered
        self._guard = threading.Lock()
        self._locks: dict[str, threading.RLock] = {}
        self._digests: dict[str, str] = {}
        self._revs: dict[str, int] = {}
        self._answered: dict[str, OrderedDict[tuple[str, int], Written]] = {}

    # ---- reading ----------------------------------------------------------------

    def read(self, key: str, path: Path, shape: Shape, *, scope: str = "") -> tuple[Doc, int]:
        """The document, cleaned, and its rev (0 for one never written)."""
        with self.lock(path):
            return self._load(key, Path(path), shape, scope)

    def lock(self, path: Path) -> threading.RLock:
        """The lock every write of ``path`` holds."""
        name = self._name(path)
        with self._guard:
            return self._locks.setdefault(name, threading.RLock())

    # ---- changing ---------------------------------------------------------------

    def apply(
        self, key: str, path: Path, shape: Shape, batch: Batch, *, scope: str = ""
    ) -> Written:
        """``batch`` applied to the document as it is now, cleaned, kept and told."""
        ops = validate(list(batch.ops), shape, batch.v)
        path = Path(path)
        tag = (batch.client, batch.seq) if batch.client else None
        with self.lock(path):
            answered = self._answered.setdefault(self._name(path), OrderedDict())
            if tag is not None and tag in answered:
                doc, rev = self._load(key, path, shape, scope)
                return Written(doc, rev, answered[tag].ignored, repeated=True)
            doc, rev = self._load(key, path, shape, scope)
            changed, ignored = apply(doc, ops, shape)
            told = _Told(key, scope, batch.client, batch.seq)
            written = self._keep(told, path, shape, doc, rev, changed)
            written = Written(written.doc, written.rev, ignored)
            if tag is not None:
                answered[tag] = written
                while len(answered) > self._remembered:
                    answered.popitem(last=False)
            return written

    def replace(
        self,
        key: str,
        path: Path,
        shape: Shape,
        doc: Mapping[str, object],
        client: str = "",
        *,
        scope: str = "",
    ) -> Written:
        """The document replaced whole (an import, an older writer)."""
        path = Path(path)
        with self.lock(path):
            before, rev = self._load(key, path, shape, scope)
            return self._keep(_Told(key, scope, client, 0), path, shape, before, rev, dict(doc))

    # ---- inside -----------------------------------------------------------------

    def _keep(
        self, told: _Told, path: Path, shape: Shape, before: Doc, rev: int, after: Doc
    ) -> Written:
        cleaned = shape.clean(after)
        if cleaned == before and path.is_file():
            return Written(before, rev)
        rev += 1
        self._save(path, cleaned, rev)
        self._tell(told, rev)
        return Written(cleaned, rev)

    def _load(self, key: str, path: Path, shape: Shape, scope: str = "") -> tuple[Doc, int]:
        name = self._name(path)
        # A rev never goes below one this store gave out: a page ignores a lower one.
        last = self._revs.get(name, 0)
        try:
            text = path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            return shape.clean(shape.empty()), last
        except UnicodeDecodeError:  # not UTF-8: as broken as bad JSON
            _set_aside(path)
            return shape.clean(shape.empty()), last
        data = self._parsed(path, text)
        if data is None:
            return shape.clean(shape.empty()), last
        kept = data.pop(REV, 0)
        rev = kept if isinstance(kept, int) and not isinstance(kept, bool) and kept >= 0 else 0
        rev = max(rev, last)
        doc = shape.clean(data)
        known = self._digests.get(name)
        self._digests[name] = _digest(text)
        if known is not None and known != self._digests[name]:
            rev += 1
            self._save(path, doc, rev)
            self._tell(_Told(key, scope, "", 0), rev)
        return doc, rev

    @staticmethod
    def _parsed(path: Path, text: str) -> Doc | None:
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            _set_aside(path)
            return None
        return cast("Doc", data)

    def _save(self, path: Path, doc: Doc, rev: int) -> None:
        text = json.dumps({**doc, REV: rev}, indent=2, ensure_ascii=False)
        self._write_file(path, text)
        self._digests[self._name(path)] = _digest(text)
        self._revs[self._name(path)] = rev

    def _tell(self, told: _Told, rev: int) -> None:
        if self.bus is None:
            return
        event: dict[str, object] = {
            "kind": "doc",
            "doc": told.key,
            "rev": rev,
            "client": told.client,
            "batch": told.seq,
        }
        if told.scope:
            event["scope"] = told.scope
        self.bus.publish(event)

    @staticmethod
    def _name(path: Path) -> str:
        return os.path.normcase(os.path.abspath(path))
