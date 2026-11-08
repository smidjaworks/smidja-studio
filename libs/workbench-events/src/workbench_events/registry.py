"""The kinds there are, the steps between their versions, and reading and writing rows.

``parse`` reads a row as written by any version: a row without ``v`` is version 1, and
the upgraders for its kind are run one version at a time until it is current. Whatever
cannot be read that way (an unknown kind, a version newer than this code, a row that
does not validate) comes back as an ``UnknownEvent`` holding the row untouched, so one
odd row never costs the rest of the log.
"""

from __future__ import annotations

from collections.abc import Callable

from pydantic import ValidationError

from .model import Event, UnknownEvent

_KINDS: dict[str, type[Event]] = {}
_UPGRADERS: dict[tuple[str, int], Callable[[dict], dict]] = {}


def event_kind(model: type[Event]) -> type[Event]:
    """Register a model under its ``kind`` literal; a new kind is one decorated class."""
    kind = model.model_fields["kind"].default
    if not isinstance(kind, str) or not kind:
        raise TypeError(f"{model.__name__} needs a kind literal with a default")
    if _KINDS.get(kind, model) is not model:
        raise ValueError(f"kind {kind!r} is already {_KINDS[kind].__name__}")
    _KINDS[kind] = model
    return model


def upgrader(kind: str, from_v: int) -> Callable[[Callable[[dict], dict]], Callable[[dict], dict]]:
    """Register the step that turns a ``kind`` row of version ``from_v`` into ``from_v + 1``."""

    def register(step: Callable[[dict], dict]) -> Callable[[dict], dict]:
        _UPGRADERS[(kind, from_v)] = step
        return step

    return register


def kinds() -> dict[str, type[Event]]:
    """Every registered kind, in the order they were registered."""
    return dict(_KINDS)


def version_of(model: type[Event]) -> int:
    return model.model_fields["v"].default


def _unknown(raw: object) -> UnknownEvent:
    kind = raw.get("kind") if isinstance(raw, dict) else None
    return UnknownEvent.model_construct(kind=kind if isinstance(kind, str) else "", raw=raw)


def parse(raw: object) -> Event:
    """A stored row as its current model, upgraded on the way in."""
    if not isinstance(raw, dict):
        return _unknown(raw)
    kind = raw.get("kind")
    model = _KINDS.get(kind) if isinstance(kind, str) else None
    version = raw.get("v", 1)
    if model is None or not isinstance(version, int):
        return _unknown(raw)
    row, current = dict(raw), version_of(model)
    while version < current:
        step = _UPGRADERS.get((row["kind"], version))
        if step is None:
            return _unknown(raw)
        try:
            row = step(dict(row))
        except Exception:  # noqa: BLE001 -- one odd row never costs the rest of the log
            return _unknown(raw)
        if not isinstance(row, dict):
            return _unknown(raw)
        version += 1
    if version != current:
        return _unknown(raw)
    try:
        return model.model_validate({**row, "v": version})
    except ValidationError:
        return _unknown(raw)


def dump(event: Event) -> object:
    """The flat row an event is stored and sent as. A detail left at None is left out
    unless it was given, so an old row's explicit null survives a rewrite."""
    if isinstance(event, UnknownEvent):
        return event.raw
    given = event.model_fields_set | set(event.model_extra or {})
    return {
        key: value
        for key, value in event.model_dump(mode="json").items()
        if value is not None or key in given
    }
