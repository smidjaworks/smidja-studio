"""The takes chosen for a picture's sides (``picture_sides``)."""

from __future__ import annotations

from sqlmodel import Session, col, select

from ..db import PictureSide


class PictureSideRepository:
    """Reads and writes the takes of one picture, over the request's session."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def of(self, entry_id: str) -> dict[str, str]:
        """``{side: take}`` of the picture ``entry_id``."""
        stmt = select(PictureSide).where(col(PictureSide.entry_id) == entry_id)
        return {row.side: row.take_id for row in self.session.exec(stmt).all()}

    def choose(self, entry_id: str, side: str, take_id: str | None) -> None:
        """``take_id`` is the side's take, whatever it was before; None leaves it with none."""
        row = self.session.get(PictureSide, (entry_id, side))
        if take_id is None:
            if row is not None:
                self.session.delete(row)
        elif row is None:
            self.session.add(PictureSide(entry_id=entry_id, side=side, take_id=take_id))
        else:
            row.take_id = take_id
            self.session.add(row)
        self.session.flush()
