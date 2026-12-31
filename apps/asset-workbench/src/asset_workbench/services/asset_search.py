"""The assets' search, as the areas beside the gallery ask it (the board's tools, the ctrl+K
palette, the saved searches): the gallery's ``AssetsService`` answers it, ``get_assets`` hands it."""

from __future__ import annotations

from typing import Protocol

from ..catalog.repository.library_search import Found, Sort, States
from ..studio import Studio


class AssetSearch(Protocol):
    def search(
        self,
        text: str = "",
        *,
        studio: Studio | None = None,
        sort: Sort = "newest",
        limit: int | None = None,
        states: States = None,
    ) -> Found: ...

    def count(self, text: str, *, studio: Studio | None = None, states: States = None) -> int: ...
