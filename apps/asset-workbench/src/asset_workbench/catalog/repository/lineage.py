"""Reading and writing item history: which item was made from which.

Same contract as the other repositories: one class over one ``Session``, the service owns
the transaction. Items go in and come out as the dicts ``asset_workbench.lineage`` builds
(``ref``/``node``), and a walk answers in the shape of ``Lineage.graph()``, so the history
reads the same from either.
"""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy import delete, or_, text
from sqlmodel import Session, col, select

from ... import lineage
from ..db import LineageItem, LineageLink

SUMMARY = lineage.SUMMARY


def _summary(item: dict) -> dict:
    return {k: item[k] for k in SUMMARY if item.get(k) not in (None, "")}


def _ref_part(item: Mapping[str, object]) -> dict[str, object]:
    return {"kind": item["kind"], "project": item.get("project"), "id": item["id"]}


def _seed(value) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _as_node(row: LineageItem) -> dict:
    node = {"kind": row.kind, "project": row.project or None, "id": row.item_id}
    for name in SUMMARY:
        value = getattr(row, name)
        if value is not None:
            node[name] = value
    return node


def _key(row: LineageItem) -> str:
    return lineage.key_of({"kind": row.kind, "project": row.project, "id": row.item_id})


def _as_edge(link: LineageLink, keys: dict[int, str]) -> dict:
    return {
        "child": keys[link.child_id],
        "parent": keys[link.parent_id],
        "role": link.role,
        "op": link.op,
        "at": link.at,
        **({"count": link.count} if link.count else {}),
        **({"detail": link.detail} if link.detail else {}),
    }


class LineageRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _row(self, ref: Mapping[str, object]) -> LineageItem | None:
        return self.session.exec(
            select(LineageItem).where(
                LineageItem.kind == ref["kind"],
                LineageItem.project == (ref.get("project") or ""),
                LineageItem.item_id == str(ref["id"]),
            )
        ).first()

    def _put(self, item: dict, at: str) -> LineageItem:
        """Add the item, or bring its description up to date: a newer field wins, a field the
        new description lacks keeps its old value, and ``at`` stays when it was first seen."""
        row = self._row(item)
        if row is None:
            row = LineageItem(
                kind=item["kind"], project=item.get("project") or "", item_id=str(item["id"]), at=at
            )
        for name, value in _summary(item).items():
            setattr(row, name, _seed(value) if name == "seed" else value)
        self.session.add(row)
        self.session.flush()
        return row

    def _rows(self, ids: set[int]) -> dict[int, LineageItem]:
        if not ids:
            return {}
        return {
            row.id: row
            for row in self.session.exec(select(LineageItem).where(col(LineageItem.id).in_(ids)))
        }

    # ---- writing -----------------------------------------------------------------------

    def record(
        self, child: dict, parents: list[dict], *, op: str, at: str, detail: str | None = None
    ) -> dict:
        """Link ``child`` to each of ``parents`` and return the origin it should carry, as
        ``Lineage.record`` does. Snapshots are the caller's: make them before the session."""
        inputs = [
            {
                "ref": _ref_part(parent),
                "role": parent.get("role", ""),
                **({"count": parent["count"]} if parent.get("count") else {}),
                "snapshot": _summary(parent),
            }
            for parent in parents
        ]
        child_row = self._put(child, at)
        for parent in parents:
            parent_row = self._put(parent, at)
            role = parent.get("role", "")
            # The same link made again (a set added to) replaces the old one.
            self.session.exec(
                delete(LineageLink).where(
                    LineageLink.child_id == child_row.id,
                    LineageLink.parent_id == parent_row.id,
                    LineageLink.role == role,
                )
            )
            self.session.add(
                LineageLink(
                    child_id=child_row.id,
                    parent_id=parent_row.id,
                    role=role,
                    op=op,
                    at=at,
                    count=parent.get("count") or None,
                    detail=detail or None,
                )
            )
        self.session.flush()
        return {"op": op, "at": at, **({"detail": detail} if detail else {}), "inputs": inputs}

    def rename(self, ref: Mapping[str, object], to: str, file: str | None = None) -> bool:
        """The item ``ref`` known by the id ``to`` from now on (a frame set renamed), its links
        kept, so its history follows it; its label says ``to`` when it said the old id. An item
        already known as ``to`` (a set of that name removed earlier) keeps its history apart under
        ``<to>~<row>``. ``file`` is where its picture is now. False when no link names the item."""
        row = self._row(ref)
        if row is None:
            return False
        stale = self._row({**ref, "id": to})
        if stale is not None and stale.id != row.id:
            stale.item_id = f"{to}~{stale.id}"
            self.session.add(stale)
            self.session.flush()
        if row.label in (None, row.item_id):
            row.label = to
        row.item_id = to
        if file is not None:
            row.file = file
        self.session.add(row)
        self.session.flush()
        return True

    def relabel(self, ref: Mapping[str, object], label: str, file: str | None = None) -> bool:
        """The item ``ref`` (a frame set keyed by its id) shows as ``label`` from now on, its
        picture at ``file`` when given. False when no link names it."""
        row = self._row(ref)
        if row is None:
            return False
        row.label = label
        if file is not None:
            row.file = file
        self.session.add(row)
        self.session.flush()
        return True

    def adopt(self, folder: str, game_id: str) -> None:
        """Name by ``game_id`` every item named by the game's ``folder`` (a link recorded before
        games had ids). An item already named both ways is one: the old row's links move onto the
        new one (a link both have is kept once) and the old row goes."""
        rows = self.session.exec(select(LineageItem).where(LineageItem.project == folder)).all()
        for row in rows:
            twin = self._row({"kind": row.kind, "project": game_id, "id": row.item_id})
            if twin is None:
                row.project = game_id
                self.session.add(row)
            else:
                self._merge(row, twin)
        self.session.flush()

    def _merge(self, old: LineageItem, into: LineageItem) -> None:
        """``old``'s links onto ``into``, then ``old`` gone with any link ``into`` had already."""
        for end in ("child_id", "parent_id"):
            self.session.execute(
                text(f"UPDATE OR IGNORE lineage_links SET {end} = :into WHERE {end} = :old"),
                {"into": into.id, "old": old.id},
            )
        self.session.delete(old)
        self.session.flush()

    # ---- reading -----------------------------------------------------------------------

    def folders(self) -> list[str]:
        """The folders items are still named by (links recorded before games had ids)."""
        stored = select(LineageItem.project).where(
            or_(col(LineageItem.project).contains("/"), col(LineageItem.project).contains("\\"))
        )
        return sorted(set(self.session.exec(stored.distinct()).all()))

    def held(self) -> bool:
        """Is there any history at all?"""
        return self.session.exec(select(LineageItem.id).limit(1)).first() is not None

    def node(self, ref: Mapping[str, object]) -> dict[str, object] | None:
        row = self._row(ref)
        return None if row is None else _as_node(row)

    def origin(self, ref: Mapping[str, object]) -> dict[str, object] | None:
        """Where the item came from, as ``record`` last gave it: the links it made then (the
        newest), without the parents' snapshots. None for an item made from nothing recorded."""
        row = self._row(ref)
        if row is None:
            return None
        links = self.session.exec(
            select(LineageLink).where(LineageLink.child_id == row.id).order_by(col(LineageLink.id))
        ).all()
        if not links:
            return None
        newest = max(links, key=lambda link: (link.at, link.id))
        made = [
            link
            for link in links
            if (link.at, link.op, link.detail) == (newest.at, newest.op, newest.detail)
        ]
        parents = self._rows({link.parent_id for link in made})
        return {
            "op": newest.op,
            "at": newest.at,
            **({"detail": newest.detail} if newest.detail else {}),
            "inputs": [
                {
                    "ref": _ref_part(_as_node(parents[link.parent_id])),
                    "role": link.role,
                    **({"count": link.count} if link.count else {}),
                }
                for link in made
            ],
        }

    def walk(self, ref: Mapping[str, object], way: str, depth: int) -> lineage.Walked:
        """The items and links within ``depth`` steps of the item, up to what it was made from
        (``"up"``) or down to what was made from it (``"down"``): ``{"nodes", "edges"}`` as
        ``Lineage.graph()`` has them, so the history walks it the same way. One query a step."""
        row = self._row(ref)
        if row is None:
            return {"nodes": {}, "edges": []}
        near, far = (
            (LineageLink.child_id, LineageLink.parent_id)
            if way == "up"
            else (LineageLink.parent_id, LineageLink.child_id)
        )
        seen, frontier, links = {row.id}, {row.id}, []
        for _ in range(depth):
            if not frontier:
                break
            found = self.session.exec(
                select(LineageLink).where(col(near).in_(frontier)).order_by(col(LineageLink.id))
            ).all()
            links += found
            frontier = {getattr(link, far.key) for link in found} - seen
            seen |= frontier
        rows = self._rows(seen)
        keys = {item_id: _key(item) for item_id, item in rows.items()}
        return {
            "nodes": {keys[item_id]: _as_node(item) for item_id, item in rows.items()},
            "edges": [_as_edge(link, keys) for link in links],
        }
