"""A document and the operations that change it.

A document is a JSON object: plain fields, and *collections*, each an ordered list of entities
with a string ``id``. Its :class:`Shape` names the collections and how the host cleans a
document after a change.

Four operations change it (``v`` 1):

- ``set``: fields merged into one entity (``coll``, ``id``), or into the document's own fields
  when there is no ``coll``; ``unset`` names fields taken away. A merge per field: one writer
  moving a thing and another renaming it both keep their change.
- ``put``: a whole entity, added or replacing the one with its id; ``after`` (an id, or None for
  the first place) places it, otherwise it stays where it was or goes last.
- ``drop``: an entity taken away.
- ``order``: the collection's order. The ids named come first in that order; any it does not
  name (added meanwhile) follow, in the order they had.

The rules are the same wherever they are applied (the page has a copy, ``lib/sync/ops.ts``):
operations apply in order; within a field the last writer wins; a ``set`` on an entity that is
not there is ignored and reported, so a removal wins over an edit; a ``put`` brings one back;
a ``drop`` of one that is not there does nothing.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Literal, NotRequired, TypedDict, cast

VERSION = 1
KINDS = ("set", "put", "drop", "order")
MAX_OPS = 2000
MAX_ID = 200

# A document, and an entity of one of its collections: JSON objects whose fields are the host's.
Doc = dict[str, object]
Entity = dict[str, object]


class SetOp(TypedDict):
    """Fields merged into an entity (``coll``, ``id``), or into the document's own without them."""

    op: Literal["set"]
    fields: dict[str, object]
    unset: list[str]
    coll: NotRequired[str]
    id: NotRequired[str]


class PutOp(TypedDict):
    """A whole entity, added or replacing the one with its id; ``after`` places it."""

    op: Literal["put"]
    coll: str
    id: str
    entity: Entity
    after: NotRequired[str | None]


class DropOp(TypedDict):
    """An entity taken away."""

    op: Literal["drop"]
    coll: str
    id: str


class OrderOp(TypedDict):
    """A collection's order: the ids named first, the rest after, as they were."""

    op: Literal["order"]
    coll: str
    ids: list[str]


# An operation as checked (:func:`validate`): what is applied, ignored and answered.
Op = SetOp | PutOp | DropOp | OrderOp


class OpError(ValueError):
    """A batch that cannot be applied: its ``code`` says why (``sync.*``)."""

    def __init__(self, code: str, message: str, **params: object) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.params = params


def _as_is(doc: Doc) -> Doc:
    return doc


@dataclass(frozen=True)
class Shape:
    """What a kind of document holds: its collections, and how the host cleans it after a change
    (what cannot be kept is left out; the result is what is written and answered)."""

    collections: tuple[str, ...]
    clean: Callable[[Doc], Doc] = field(default=_as_is)

    def empty(self) -> Doc:
        return {name: [] for name in self.collections}


# ---- checking ---------------------------------------------------------------


def _bad(index: int, why: str) -> OpError:
    return OpError("sync.bad_op", "change {index} is not one: {why}", index=index, why=why)


def _id(value: object, index: int) -> str:
    if not isinstance(value, str) or not value or len(value) > MAX_ID:
        raise _bad(index, "it names no id")
    return value


# A change as sent, before it is checked.
Sent = Mapping[str, object]


def _object(value: object) -> dict[str, object] | None:
    """``value`` as a JSON object, or None when it is not one."""
    return cast("dict[str, object]", value) if isinstance(value, dict) else None


def _coll_of(op: Sent, shape: Shape, index: int) -> str:
    coll = op.get("coll")
    if not isinstance(coll, str) or coll not in shape.collections:
        raise _bad(index, "it names no collection of this document")
    return coll


def _checked_set(op: Sent, shape: Shape, index: int) -> SetOp:
    coll = None if op.get("coll") is None else _coll_of(op, shape, index)
    fields = _object(op.get("fields", {}))
    unset = op.get("unset", [])
    if fields is None or not isinstance(unset, list):
        raise _bad(index, "its fields are not an object")
    names = [key for key in cast("list[object]", unset) if isinstance(key, str)]
    if len(names) != len(cast("list[object]", unset)):
        raise _bad(index, "it unsets something that is not a field")
    touched = set(fields) | set(names)
    if coll is not None and "id" in touched:
        raise _bad(index, "an entity's id does not change")
    if coll is None and touched & set(shape.collections):
        raise _bad(index, "a collection changes by its own operations")
    out: SetOp = {"op": "set", "fields": copy.deepcopy(fields), "unset": names}
    if coll is not None:
        out["coll"] = coll
        out["id"] = _id(op.get("id"), index)
    return out


def _checked_put(op: Sent, shape: Shape, index: int) -> PutOp:
    coll = _coll_of(op, shape, index)
    entity_id = _id(op.get("id"), index)
    entity = _object(op.get("entity"))
    if entity is None:
        raise _bad(index, "it puts no entity")
    out: PutOp = {
        "op": "put",
        "coll": coll,
        "id": entity_id,
        "entity": {**copy.deepcopy(entity), "id": entity_id},
    }
    if "after" in op:
        after = op["after"]
        out["after"] = None if after is None else _id(after, index)
    return out


def _checked_drop(op: Sent, shape: Shape, index: int) -> DropOp:
    return {"op": "drop", "coll": _coll_of(op, shape, index), "id": _id(op.get("id"), index)}


def _checked_order(op: Sent, shape: Shape, index: int) -> OrderOp:
    coll = _coll_of(op, shape, index)
    ids = op.get("ids")
    if not isinstance(ids, list):
        raise _bad(index, "it orders no ids")
    named = [_id(entity_id, index) for entity_id in cast("list[object]", ids)]
    return {"op": "order", "coll": coll, "ids": named}


_CHECKS: dict[str, Callable[[Sent, Shape, int], Op]] = {
    "set": _checked_set,
    "put": _checked_put,
    "drop": _checked_drop,
    "order": _checked_order,
}


def validate(ops: object, shape: Shape, version: int = VERSION) -> list[Op]:
    """The operations as they will be applied, checked; :class:`OpError` for the first that is
    not one, or for a batch too large or of another version."""
    if version != VERSION:
        raise OpError("sync.bad_version", "changes of version {v} are not understood", v=version)
    if not isinstance(ops, list):
        raise OpError("sync.bad_op", "the changes are not a list")
    sent = cast("list[object]", ops)
    if len(sent) > MAX_OPS:
        raise OpError("sync.batch_too_large", "at most {max} changes at once", max=MAX_OPS)
    checked: list[Op] = []
    for index, raw in enumerate(sent):
        op = _object(raw)
        kind = op.get("op") if op is not None else None
        check = _CHECKS.get(kind) if isinstance(kind, str) else None
        if op is None or check is None:
            raise _bad(index, "it is no set, put, drop or order")
        checked.append(check(op, shape, index))
    return checked


# ---- applying ---------------------------------------------------------------


def _rows(doc: Doc, coll: str) -> list[Entity]:
    """A collection's entities: after :func:`apply` has tidied it, a list of objects with ids."""
    rows = doc.get(coll)
    return cast("list[Entity]", rows) if isinstance(rows, list) else []


def _index(rows: list[Entity], entity_id: str) -> int:
    return next((i for i, row in enumerate(rows) if row.get("id") == entity_id), -1)


def _apply_set(doc: Doc, op: SetOp) -> bool:
    coll, entity_id = op.get("coll"), op.get("id")
    if coll is None or entity_id is None:
        target = doc
    else:
        rows = _rows(doc, coll)
        at = _index(rows, entity_id)
        if at < 0:
            return False
        target = rows[at]
    target.update(copy.deepcopy(op["fields"]))
    for key in op["unset"]:
        target.pop(key, None)
    return True


def _apply_put(doc: Doc, op: PutOp) -> bool:
    rows = _rows(doc, op["coll"])
    entity = copy.deepcopy(op["entity"])
    at = _index(rows, op["id"])
    if "after" not in op:
        if at < 0:
            rows.append(entity)
        else:
            rows[at] = entity
        return True
    if at >= 0:
        rows.pop(at)
    rows.insert(_place_after(rows, op.get("after")), entity)
    return True


def _place_after(rows: list[Entity], after: str | None) -> int:
    """Where an entity put after ``after`` goes: first for None, last when ``after`` is gone."""
    if after is None:
        return 0
    at = _index(rows, after)
    return len(rows) if at < 0 else at + 1


def _apply_drop(doc: Doc, op: DropOp) -> bool:
    rows = _rows(doc, op["coll"])
    doc[op["coll"]] = [row for row in rows if row.get("id") != op["id"]]
    return True


def _apply_order(doc: Doc, op: OrderOp) -> bool:
    rows = _rows(doc, op["coll"])
    by_id = {row.get("id"): row for row in rows}
    named: list[Entity] = []
    seen: set[str] = set()
    for entity_id in op["ids"]:
        if entity_id in by_id and entity_id not in seen:
            seen.add(entity_id)
            named.append(by_id[entity_id])
    doc[op["coll"]] = named + [row for row in rows if row.get("id") not in seen]
    return True


def _applied(doc: Doc, op: Op) -> bool:
    """Whether ``op`` changed ``doc`` (a ``set`` on an entity that is not there does not)."""
    if op["op"] == "set":
        return _apply_set(doc, op)
    if op["op"] == "put":
        return _apply_put(doc, op)
    if op["op"] == "drop":
        return _apply_drop(doc, op)
    return _apply_order(doc, op)


def apply(doc: Mapping[str, object], ops: Iterable[Op], shape: Shape) -> tuple[Doc, list[Op]]:
    """The document with ``ops`` applied (checked ones: :func:`validate`), and those ignored. The
    document given is not changed; :attr:`Shape.clean` is not run."""
    out: Doc = copy.deepcopy(dict(doc))
    for coll in shape.collections:
        listed = out.get(coll)
        rows = cast("list[object]", listed) if isinstance(listed, list) else []
        out[coll] = [
            row for row in map(_object, rows) if row is not None and isinstance(row.get("id"), str)
        ]
    ignored = [op for op in ops if not _applied(out, op)]
    return out, ignored


# ---- comparing --------------------------------------------------------------


def _field_ops(before: Doc, after: Doc, skip: set[str]) -> tuple[dict[str, object], list[str]]:
    fields = {
        k: v for k, v in after.items() if k not in skip and (k not in before or before[k] != v)
    }
    unset = [k for k in before if k not in skip and k not in after]
    return fields, unset


def _id_of(row: Entity) -> str:
    """An entity's id: :func:`apply` keeps only those with a string one."""
    return str(row["id"])


def _collection_ops(coll: str, before: list[Entity], after: list[Entity]) -> list[Op]:
    was = {_id_of(row): row for row in before}
    now = {_id_of(row) for row in after}
    ops: list[Op] = [{"op": "drop", "coll": coll, "id": i} for i in was if i not in now]
    previous: str | None = None
    for row in after:
        row_id = _id_of(row)
        old = was.get(row_id)
        if old is None:
            put: PutOp = {
                "op": "put",
                "coll": coll,
                "id": row_id,
                "entity": copy.deepcopy(row),
                "after": previous,
            }
            ops.append(put)
        elif old != row:
            fields, unset = _field_ops(old, row, {"id"})
            changed: SetOp = {
                "op": "set",
                "coll": coll,
                "id": row_id,
                "fields": copy.deepcopy(fields),
                "unset": unset,
            }
            ops.append(changed)
        previous = row_id
    return ops


def diff(before: Mapping[str, object], after: Mapping[str, object], shape: Shape) -> list[Op]:
    """The operations that turn ``before`` into ``after``: ``apply(before, diff(before, after))``
    equals ``after``. Each entity changed is one operation, so what two writers changed apart
    merges."""
    was, _ = apply(before, [], shape)
    now, _ = apply(after, [], shape)
    ops: list[Op] = []
    fields, unset = _field_ops(was, now, set(shape.collections))
    if fields or unset:
        ops.append({"op": "set", "fields": copy.deepcopy(fields), "unset": unset})
    for coll in shape.collections:
        ops += _collection_ops(coll, _rows(was, coll), _rows(now, coll))
    landed, _ = apply(was, ops, shape)
    for coll in shape.collections:
        ids = [_id_of(row) for row in _rows(now, coll)]
        if [_id_of(row) for row in _rows(landed, coll)] != ids:
            ops.append({"op": "order", "coll": coll, "ids": ids})
    return ops


def touched(ops: Iterable[Op]) -> dict[str, set[str]]:
    """The ids each collection's operations name (an ``order`` names none)."""
    out: dict[str, set[str]] = {}
    for op in ops:
        if op["op"] == "order":
            continue
        coll, entity_id = op.get("coll"), op.get("id")
        if coll is not None and entity_id is not None:
            out.setdefault(coll, set()).add(entity_id)
    return out
