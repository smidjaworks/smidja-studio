"""The game itself: what holds for all of its catalog at once."""

from __future__ import annotations

from sqlalchemy import VARCHAR, CheckConstraint, Column, Integer
from sqlmodel import Field, SQLModel


class GameInfo(SQLModel, table=True):
    """One row, or none while nothing is set: how the game is seen."""

    __tablename__ = "game_info"
    __table_args__ = (
        CheckConstraint("id = 1", name="one_row"),
        CheckConstraint("view IN ('side', 'top_down', 'isometric')", name="view"),
    )

    id: int = Field(default=1, sa_column=Column(Integer, primary_key=True, autoincrement=False))
    # side (a platformer's camera), top_down or isometric; null while not set.
    view: str | None = Field(default=None, sa_column=Column(VARCHAR(16), nullable=True))
