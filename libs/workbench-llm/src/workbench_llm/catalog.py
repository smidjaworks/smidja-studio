"""What models can do, written down: a host's catalog of model families, each matched by its id.

A catalog is data a host keeps (a JSON file), in this shape::

    {
      "read": "2026-11-23",
      "models": [
        {"match": "^claude-opus-4-[78]", "provider": "anthropic", "label": "...", "tools": "yes",
         "sees": "yes", "temperature": "no", "thinking": "yes", "context": 1000000,
         "max_output": 128000, "note": "...", "source": "https://..."}
      ]
    }

``match`` is a regular expression searched in the model's id, case aside. ``provider`` limits an
entry to one provider's models. Every entry that matches says what it knows, and an earlier one
wins where two say the same thing; a provider's own entries count as earlier than any general
one (so ``{"match": "^claude-", "provider": "anthropic", "temperature": "no"}`` corrects one word of
each family entry below it, for that provider only). ``note`` and ``source`` are for the person reading the file. A catalog is the
bottom layer of what is known of a model: a provider's listing, what a call showed and what a
person said all lie over it (``ModelRegistry``).
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast

from .errors import BadRegistry
from .model import TOOLS, ModelInfo, model_from

_WORDS = ("tools", "sees", "temperature", "thinking")
_COUNTS = ("context", "max_output")
_TEXTS = ("match", "provider", "label", "note", "source")


@dataclass(frozen=True)
class CatalogEntry:
    """One model family: which ids it covers, for which provider (``""``: any), and what such a
    model can do (``words``, a ``ModelInfo`` whose id is unused)."""

    match: re.Pattern[str]
    words: ModelInfo
    provider: str = ""
    note: str = ""
    source: str = ""

    def covers(self, provider: str, model_id: str) -> bool:
        return (not self.provider or self.provider == provider) and bool(
            self.match.search(model_id)
        )


class ModelCatalog:
    """Model families in the order given, each answering for the ids it matches."""

    def __init__(self, entries: Iterable[CatalogEntry] = (), read_on: str = "") -> None:
        self.entries = list(entries)
        self.read_on = read_on  # when the words were last checked against their sources

    def lookup(self, provider: str, model_id: str) -> ModelInfo:
        """What the catalog says of ``model_id`` under ``provider``: every matching entry laid
        together, the provider's own first, an earlier entry winning; ``ModelInfo(model_id)`` when
        none matches."""
        matching = [
            entry
            for scoped in (True, False)
            for entry in self.entries
            if bool(entry.provider) == scoped and entry.covers(provider, model_id)
        ]
        found = ModelInfo(id=model_id)
        for entry in reversed(matching):
            found = replace(entry.words, id=model_id).over(found)
        return found

    @classmethod
    def from_data(cls, data: object) -> ModelCatalog:
        """A catalog kept as data (the module's shape); anything else raises ``BadRegistry``,
        saying where."""
        if not isinstance(data, Mapping):
            raise BadRegistry("the catalog is not an object")
        data = cast("Mapping[str, object]", data)
        extra = set(data) - {"read", "about", "models"}
        if extra:
            raise BadRegistry(f"the catalog has unknown keys {sorted(extra)}")
        listed = data.get("models")
        if not isinstance(listed, list):
            raise BadRegistry("models is not a list")
        read = data.get("read", "")
        entries = cast("list[object]", listed)
        return cls(
            [_entry_from(at, entry) for at, entry in enumerate(entries)],
            read_on=read if isinstance(read, str) else "",
        )

    @classmethod
    def read(cls, path: str | os.PathLike[str]) -> ModelCatalog:
        """The catalog in a JSON file (``from_data``'s shape)."""
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as failed:
            raise BadRegistry(f"{path} could not be read: {failed}") from failed
        return cls.from_data(data)


def _entry_from(at: int, entry: object) -> CatalogEntry:
    if not isinstance(entry, Mapping):
        raise BadRegistry(f"models[{at}] is not an object")
    entry = cast("Mapping[str, object]", entry)
    for key, value in entry.items():
        _check(at, key, value)
    if "match" not in entry:
        raise BadRegistry(f"models[{at}] needs a match")
    try:
        match = re.compile(str(entry["match"]), re.IGNORECASE)
    except re.error as failed:
        raise BadRegistry(f"models[{at}].match is not a pattern: {failed}") from None
    return CatalogEntry(
        match=match,
        words=model_from("", entry),
        provider=str(entry.get("provider", "")),
        note=str(entry.get("note", "")),
        source=str(entry.get("source", "")),
    )


def _check(at: int, key: str, value: object) -> None:
    where = f"models[{at}].{key}"
    if key in _TEXTS:
        if not isinstance(value, str):
            raise BadRegistry(f"{where} is not a text")
    elif key in _WORDS:
        if value not in TOOLS:
            raise BadRegistry(f"{where} is not one of {TOOLS}")
    elif key in _COUNTS:
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise BadRegistry(f"{where} is not a positive whole number")
    else:
        raise BadRegistry(f"models[{at}] has an unknown key {key!r}")
