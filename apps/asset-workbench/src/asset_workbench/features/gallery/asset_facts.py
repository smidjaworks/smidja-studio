"""What a search asks that the assets' own rows do not say (``library_search.OUTSIDE``): the
history's links, the catalog's, the boards, the look groups, the render line and the disk.

``AssetFacts.held`` answers a query's such terms as ids, before the search runs: only those the
query has are asked, and each reads no more rows than it names.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Collection
from typing import Literal, TypeAlias

from sqlalchemy import text

from ... import gallery, lineage
from ...catalog.library_query import Query, Value
from ...catalog.repository import LibraryRepository, library_uses
from ...catalog.repository.library_search import LibrarySearch
from ...studio import Studio
from . import looks
from .missing_files import MissingFiles

# An item of the history as ``lineage_items`` keys it: its kind, its game ("" for a library entry)
# and its id.
Ref: TypeAlias = tuple[str, str, str]
Way: TypeAlias = Literal["up", "down"]

_norm = gallery.norm_file
# A line of a song that is a section's name (``[verse]``), as the page's ``song.ts`` reads it.
_SECTION = re.compile(r"^\s*\[[^\]]+\]\s*$")


def is_sung(lyrics: str) -> bool:
    """Whether any line of ``lyrics`` is sung: neither empty nor a section's name."""
    return any(line.strip() and not _SECTION.match(line) for line in lyrics.split("\n"))


class AssetFacts:
    """The facts of one session's catalog, for the game of ``studio`` (None: no game)."""

    def __init__(
        self, repo: LibraryRepository, studio: Studio | None, missing: MissingFiles
    ) -> None:
        self._repo = repo
        self._studio = studio
        self._missing = missing

    def held(self, q: Query, *, counts_missing: bool = False) -> dict[tuple[str, Value], set[str]]:
        """What ``q``'s terms on these facts stand for; the missing files too when they are to be
        counted, as they were last found."""
        found: dict[tuple[str, Value], set[str]] = {}
        for term in q.terms:
            for value in term.values:
                if term.key == "used":
                    found.update({("used", use): ids for use, ids in self.uses(str(value)).items()})
                elif term.key == "sung":
                    found["sung", True] = {
                        i for i, said in self._search().lyrics() if is_sung(said)
                    }
                elif term.key in ("from", "like", "job", "character"):
                    found[term.key, value] = self._named(term.key, str(value))
        if counts_missing or q.of("missing"):
            found["missing", True] = self.missing(now=bool(q.of("missing")))
        return found

    def _named(self, key: str, value: str) -> set[str]:
        ask = {
            "from": lambda: self.kin([value], "down"),
            "like": lambda: self._look_alikes(value),
            "job": lambda: self._of_job(value),
            "character": lambda: self._of_character(value),
        }
        return ask[key]()

    def _search(self) -> LibrarySearch:
        return LibrarySearch(self._repo)

    def missing(self, *, now: bool) -> set[str]:
        key = str(self._repo.root or "")
        everything = Query()
        return set(self._missing.of(key, lambda: self._search().files(everything), now=now))

    # ---- where they are used ---------------------------------------------------------------

    def uses(self, asked: str = "none") -> dict[str, set[str]]:
        """The assets in use, by where: ``asked`` alone, or everywhere (``none``)."""
        ask = {
            "catalog": lambda: library_uses.catalog_links(self._repo.session),
            "board": lambda: set(self._studio.boards.library_refs()) if self._studio else set(),
            "frameset": self._in_frame_sets,
        }
        return {use: find() for use, find in ask.items() if asked in (use, "none")}

    def _in_frame_sets(self) -> set[str]:
        """The assets a frame set was made from."""
        rows = self._repo.session.execute(
            text(
                "SELECT DISTINCT p.kind, p.project, p.item_id FROM lineage_links l"
                " JOIN lineage_items p ON p.id = l.parent_id"
                " JOIN lineage_items c ON c.id = l.child_id WHERE c.kind = 'frameset'"
            )
        )
        return self._assets_of({(kind, project or "", item) for kind, project, item in rows})

    # ---- the history -----------------------------------------------------------------------

    def kin(self, asset_ids: Collection[str], way: Way) -> set[str]:
        """The assets one step of the history away from any of ``asset_ids``: ``down`` what was
        made from them, ``up`` what they were made from."""
        return self._assets_of({to for _, to in self._links(self._refs(asset_ids), way)})

    def _links(self, own: Collection[Ref], way: Way) -> list[tuple[Ref, Ref]]:
        """Each step of the history from one of ``own``, ``way``: where from, where to."""
        if not own:
            return []
        here, there = ("parent_id", "child_id") if way == "down" else ("child_id", "parent_id")
        walked = self._repo.session.execute(
            text(
                "SELECT DISTINCT i.kind, i.project, i.item_id, o.kind, o.project, o.item_id"
                " FROM json_each(:own) r"
                " JOIN lineage_items i ON i.kind = json_extract(r.value, '$[0]')"
                " AND i.project = json_extract(r.value, '$[1]')"
                " AND i.item_id = json_extract(r.value, '$[2]')"
                f" JOIN lineage_links l ON l.{here} = i.id"
                f" JOIN lineage_items o ON o.id = l.{there}"
            ),
            {"own": json.dumps(sorted(own))},
        )
        return [((k, p or "", i), (kind, game or "", item)) for k, p, i, kind, game, item in walked]

    def _refs(self, asset_ids: Collection[str]) -> set[Ref]:
        """What the history calls ``asset_ids``: each a library entry, and the render it is of."""
        return {ref for refs in self._refs_by_asset(asset_ids).values() for ref in refs}

    def _refs_by_asset(self, asset_ids: Collection[str]) -> dict[str, set[Ref]]:
        rows = self._repo.render_rows_among(list(asset_ids))
        wanted = set(asset_ids)
        found: dict[str, set[Ref]] = defaultdict(set)
        for entry_id, render_id, folder, _state, _file in rows:
            if entry_id not in wanted:
                continue
            found[entry_id].add(("library", "", entry_id))
            if render_id and folder:
                found[entry_id].add(("render", lineage.game_of(folder) or "", render_id))
        return found

    def _assets_of(self, refs: Collection[Ref]) -> set[str]:
        """The assets the history's ``refs`` name."""
        return {asset for assets in self._assets_by_ref(refs).values() for asset in assets}

    def _assets_by_ref(self, refs: Collection[Ref]) -> dict[Ref, set[str]]:
        rows = self._repo.render_rows_among({item for _kind, _project, item in refs})
        games: dict[str, str] = {}
        found: dict[Ref, set[str]] = defaultdict(set)
        for entry_id, render_id, folder, _state, _file in rows:
            if ("library", "", entry_id) in refs:
                found["library", "", entry_id].add(entry_id)
            if render_id and folder:
                if folder not in games:
                    games[folder] = lineage.game_of(folder) or ""
                if (ref := ("render", games[folder], render_id)) in refs:
                    found[ref].add(entry_id)
        return found

    def drawn_from(self, pictures: Collection[str]) -> set[str]:
        """The pictures ``pictures`` and what was made from them."""
        return {*pictures, *self.kin(pictures, "down")}

    def _of_character(self, name: str) -> set[str]:
        """The pictures the catalog character ``name`` (or an id) is drawn from, its portrait and
        references, and what was made from them."""
        characters, pictures = library_uses.character_pictures(self._repo.session)
        wanted = {c[0] for c in characters if name in (c[0].casefold(), c[1].casefold())}
        return self.drawn_from([ref for owner, ref in pictures if owner in wanted])

    def characters(self) -> dict[str, set[str]]:
        """What ``character:`` finds for each of the catalog's characters, by name: ``_of_character``
        of them all, the history read once."""
        characters, pictures = library_uses.character_pictures(self._repo.session)
        names = {c[0]: c[1] for c in characters}
        own = self._refs_by_asset({ref for _owner, ref in pictures})
        links = self._links({ref for refs in own.values() for ref in refs}, "down")
        made = self._assets_by_ref({to for _, to in links})
        drawn: dict[Ref, set[str]] = defaultdict(set)
        for start, to in links:
            drawn[start] |= made.get(to, set())
        found: dict[str, set[str]] = defaultdict(set)
        for owner, picture in pictures:
            found[names[owner]].add(picture)
            found[names[owner]].update(*(drawn[ref] for ref in own.get(picture, ())))
        return dict(found)

    # ---- this game's renders ---------------------------------------------------------------

    def _of_renders(self, render_ids: Collection[str]) -> set[str]:
        """The assets of this game's renders ``render_ids``."""
        if self._studio is None or not render_ids:
            return set()
        wanted, here = set(render_ids), _norm(self._studio.folder)
        return {
            entry_id
            for entry_id, render_id, folder, _state, _file in self._repo.render_rows_among(wanted)
            if render_id in wanted and folder and _norm(folder) == here
        }

    def _of_job(self, job: str) -> set[str]:
        """What the render line's job made, as the line's own file keeps it (so after a restart
        too): a job's renders can sit in several run folders, so the job, not a folder, is the
        run."""
        return self._of_renders(self._studio.renders.images_of([job])) if self._studio else set()

    def _look_alikes(self, asset_id: str) -> set[str]:
        """The assets in the same *by look* group as ``asset_id`` (``looks.py``), it among them."""
        rows = self._repo.rows([asset_id])
        render_id = rows[0].get("render_id") if rows else None
        if self._studio is None or not render_id:
            return set()
        groups = looks.members(self._studio.folder, self._studio.generate.held_ids())
        group = next((ids for ids in groups if render_id in ids), [])
        return self._of_renders(group)
