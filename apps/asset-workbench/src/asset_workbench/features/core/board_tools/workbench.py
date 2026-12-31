"""What the board tools act on: the open game's boards (:class:`Live`), or a copy of them a chat
turn proposes its changes to (:class:`Scratch`, the chat's *ask first*).

Both answer the same calls, so a tool never knows which it changes: the model reads its own
proposed changes back as if they were made. A caller carries one of them as its :data:`PART`
(``workbench_agent.Caller.parts``), the part of the workbench every board tool needs.
"""

from __future__ import annotations

import itertools
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, NotRequired, TypedDict

from sprite_workbench.web.errors import Conflict, Invalid
from workbench_sync import Batch, Op, OpError, Shape, apply, validate

from ....agent_tools import FILES, Caller
from ....board import as_board, clean, sync_refusal, synced
from ....board_shapes import BoardDoc, Source
from ....services.asset_search import AssetSearch
from ....services.catalog_database import for_project
from ....services.gallery_service import GalleryService
from ....services.registry import Registry
from ....services.tag_service import Done, OwnerKind
from ....studio import Studio
from .. import board_animations, board_catalog, board_characters, board_pictures
from ..board_animations import Assigned, AssignSent, Unassigned
from ..board_catalog import (
    Carrier,
    CharacterSent,
    Made,
    OwnerSaid,
    TagChange,
    TagCount,
    Tagged,
    TidySent,
    VariationMade,
)
from ..board_characters import Related

if TYPE_CHECKING:
    from .outside import Keeper
    from .renders import RenderAsker
    from .routed import Routes
    from .sprites import SpriteMaker

# Each client's batches are numbered in the order sent: the store takes a (client, seq) it has
# seen as a resend and answers it without applying it again.
_SEQS: dict[str, itertools.count] = {}
_SEQ_GUARD = threading.Lock()


def _next_seq(client: str) -> int:
    with _SEQ_GUARD:
        return next(_SEQS.setdefault(client, itertools.count(1)))


# The part of the workbench the board tools act on, as a caller carries it.
PART = "board"
# The recipe tools' part: given only while the recipes feature is on.
RECIPES = "recipes"
# The part that puts renders on the render line (``renders.RenderAsker``, the make area's, handed
# in by the routes from ``web/deps``): a caller without it is not offered ``queue_render``.
RENDERS = "renders"
# The part that makes sprites from frame sets (``sprites.SpriteMaker``, the frames area's, handed
# in by the routes from ``web/deps``): a caller without it is not offered the sprite tools.
SPRITES = "sprites"
# The parts only an agent from outside carries (``/agent/tools``), never the board's chat: what a
# tool marked ``mcp_only`` needs, and what keeps renders in the library (``outside.Keeper``).
AGENT = "agent"
KEEPS = "keeps"
# Whether the caller still waits (``web/leaving.Leaving``): a command on files stops once not.
LEAVING = "leaving"
# The game's own routes, asked from inside (``web/inside.Inside``): the tools of ``routed.py``.
ROUTES = "routes"
# The voice tools' part: given only while the voices feature is on.
VOICES = "voices"
# The sound effect tools' part, while that one is.
SOUNDS = "sounds"


def caller_on(
    boards: Live | Scratch,
    *,
    files: bool = False,
    recipes: bool = False,
    renders: RenderAsker | None = None,
    sprites: SpriteMaker | None = None,
    keeps: Keeper | None = None,
    routes: Routes | None = None,
    voices: bool = False,
    sounds: bool = False,
    outside: bool = False,
) -> Caller:
    """A caller that reaches ``boards`` (and nothing else), named as their client; ``files`` is
    whether it may name a file on this computer, ``recipes`` whether it reaches the game's
    recipes (the recipes feature is on), ``renders`` what puts a render on the line, ``sprites``
    what makes sprites of frame sets, ``keeps`` what keeps renders in the library, ``routes`` the
    game's own routes, ``voices`` and ``sounds`` whether it reaches the voices and the sound
    effects (those features are on), ``outside`` whether it is an agent from outside, offered the ``mcp_only`` tools."""
    parts: dict[str, object] = {PART: boards}
    if recipes:
        parts[RECIPES] = boards
    if renders is not None:
        parts[RENDERS] = renders
    if sprites is not None:
        parts[SPRITES] = sprites
    if keeps is not None:
        parts[KEEPS] = keeps
    if routes is not None:
        parts[ROUTES] = routes
    if voices:
        parts[VOICES] = None
    if sounds:
        parts[SOUNDS] = None
    if outside:
        parts[AGENT] = None
    return Caller(boards.client, parts, frozenset({FILES}) if files else frozenset())


def boards_of(caller: Caller) -> Live | Scratch:
    return caller.part(PART)


class Game(TypedDict):
    """The game the tools act on, as ``list_boards`` says it: its id in the games list (none for
    a folder opened that is not listed) and its name."""

    id: NotRequired[str]
    name: str


def game_of(registry: Registry, studio: Studio) -> Game:
    """``studio``'s game as the games list names it; a folder not listed by its own name."""
    listed_id, name = registry.identity_of(studio.folder, _folder_name(studio))
    return {"id": listed_id, "name": name} if listed_id else {"name": name}


def _folder_name(studio: Studio) -> str:
    return studio.game_folder.name or str(studio.game_folder)


@dataclass(frozen=True)
class Kept:
    """A board after a change: as kept, its rev, and how many operations named something no
    longer there."""

    doc: BoardDoc
    rev: int
    ignored: int = 0


class Live:
    """The open game's boards, changed in batches sent as ``client``. ``board`` is the one a tool
    acts on when it names none (the chat's own); else the one the workbench shows."""

    def __init__(
        self,
        studio: Studio,
        gallery: GalleryService,
        assets: AssetSearch,
        client: str,
        board: str | None = None,
        game: Game | None = None,
    ) -> None:
        self.studio = studio
        self.gallery = gallery
        self.assets = assets
        self.client = client
        self.pinned = board
        # The game's id and name as the games list has them; its folder's name when not listed.
        self.opened_game = game
        # Set once the turn it serves was given up (its page left): a call still running in its
        # worker thread then sends nothing.
        self.left = False

    def default_board(self) -> str:
        return self.pinned or self.studio.boards.active_id

    def boards(self) -> dict:
        return self.studio.boards.payload()

    def new_board(self, name: str) -> dict:
        return self.studio.boards.create(name)

    def read(self, board_id: str) -> tuple[BoardDoc, int]:
        return self.studio.boards.board(board_id).snapshot()

    def change(self, board_id: str, ops: list[dict]) -> Kept:
        if self.left:
            raise Conflict("board.chat.left", "the turn was given up; nothing more is changed")
        board = self.studio.boards.board(board_id)
        try:
            written = board.change(Batch(ops, self.client, _next_seq(self.client)))
        except OpError as refused:
            raise sync_refusal(refused) from None
        return Kept(as_board(written.doc), written.rev, len(written.ignored))

    def picture_from_file(self, name: str, data: bytes) -> dict:
        return board_pictures.uploaded(self.studio, name, data)

    def picture_from_render(self, render_id: str) -> dict:
        return board_pictures.rendered(self.studio, render_id)

    def picture_from_library(self, library_id: str) -> dict:
        return board_pictures.from_library(self.gallery, library_id)

    def picture_file(self, source: Source) -> Path:
        return board_pictures.file_of(self.studio, self.gallery, source)

    def render_file(self, render_id: str) -> tuple[Path, str]:
        """A render's picture file and its name, to look at without putting it on a board."""
        return board_pictures.render_file(self.studio, render_id)

    def library_file(self, library_id: str) -> tuple[Path, str]:
        """A library entry's picture file and its name, to look at without putting it on a board."""
        return board_pictures.library_file(self.gallery, library_id)

    def pictures(self, text: str = "") -> list[board_pictures.Listed]:
        return board_pictures.listed(self.studio, self.gallery, self.assets, text)

    def game(self) -> Game:
        """The game the tools act on: its id and name."""
        return self.opened_game or {"name": _folder_name(self.studio)}

    def characters(self, whole: bool = False) -> list[board_characters.Character]:
        """The game's characters; each description cut to its start unless ``whole``."""
        return board_characters.listed(self.studio, self.gallery, whole)

    def relate_characters(self, data: Mapping[str, object]) -> Related:
        """A tie between two of the game's characters, kept in its catalog at once."""
        with for_project(self.studio.folder).writing() as session:
            return board_characters.related(session, data)

    def create_character(self, sent: CharacterSent) -> Made:
        """A new character, kept in the game's catalog at once."""
        with for_project(self.studio.folder).writing() as session:
            return board_catalog.made_character(session, sent)

    def add_variation(self, base_id: str, name: str, own: Sequence[str]) -> VariationMade:
        """A new variation of a character, kept in the game's catalog at once."""
        with for_project(self.studio.folder).writing() as session:
            return board_catalog.made_variation(session, base_id, name, own)

    def tag(self, owners: Sequence[OwnerSaid], change: TagChange) -> list[Tagged]:
        """Tags put on things of the game and taken off, kept at once."""
        with for_project(self.studio.folder).writing() as session:
            return board_catalog.tagged(session, owners, change)

    def tags(self) -> list[TagCount]:
        """The game's tags, the most used first."""
        with for_project(self.studio.folder).reading() as session:
            return board_catalog.tag_counts(session, self.studio.folder)

    def tagged(self, tags: Sequence[str], kinds: Sequence[OwnerKind], every: bool) -> list[Carrier]:
        """The things of the game carrying ``tags`` (every one, or any)."""
        with for_project(self.studio.folder).reading() as session:
            return (
                []
                if session is None
                else board_catalog.found_tagged(session, tags, kinds, every=every)
            )

    def tidy_tags(self, sent: TidySent) -> Done:
        """The game's tags renamed, merged or removed in every store, kept at once."""
        with for_project(self.studio.folder).writing() as session:
            return board_catalog.tidied(session, self.studio.folder, sent)

    def assign_animation(self, sent: AssignSent) -> Assigned:
        """A library sheet's animation as a character's animation slot, kept at once."""
        with for_project(self.studio.folder).writing() as session:
            return board_animations.assigned(session, self.gallery, sent)

    def unassign_animation(
        self, character_id: str, anim_type: str, directions: Sequence[str]
    ) -> Unassigned:
        """A character's animation slots of one type taken out, kept at once."""
        with for_project(self.studio.folder).writing() as session:
            return board_animations.unassigned(session, character_id, anim_type, directions)


_SHAPE = Shape(("items", "edges"), synced)


@dataclass
class Proposed:
    """One batch a turn proposed: the board it is for and its operations, as checked."""

    board: str
    ops: list[Op]


@dataclass
class Scratch:
    """The boards as a turn proposes to change them: each batch applied to a copy (workbench_sync's
    apply, then the board's clean), kept in ``proposed`` and never written. Pictures are still
    kept as board files, since a proposal names them; one never applied is unused and pruned."""

    live: Live
    proposed: list[Proposed] = field(default_factory=list)
    _copies: dict[str, tuple[BoardDoc, int]] = field(default_factory=dict)

    @property
    def client(self) -> str:
        return self.live.client

    def default_board(self) -> str:
        return self.live.default_board()

    def boards(self) -> dict:
        return self.live.boards()

    def new_board(self, name: str) -> dict:
        raise Invalid(
            "agent.not_proposed",
            "a new board cannot be proposed; ask for it with ask first off",
        )

    def read(self, board_id: str) -> tuple[BoardDoc, int]:
        if board_id not in self._copies:
            self._copies[board_id] = self.live.read(board_id)
        return self._copies[board_id]

    def change(self, board_id: str, ops: list[dict]) -> Kept:
        doc, rev = self.read(board_id)
        try:
            checked = validate(ops, _SHAPE)
        except OpError as refused:
            raise sync_refusal(refused) from None
        changed, ignored = apply(dict(doc), checked, _SHAPE)
        kept = clean(changed)
        self._copies[board_id] = (kept, rev + 1)
        self.proposed.append(Proposed(board_id, checked))
        return Kept(kept, rev + 1, len(ignored))

    def picture_from_file(self, name: str, data: bytes) -> dict:
        return self.live.picture_from_file(name, data)

    def picture_from_render(self, render_id: str) -> dict:
        return self.live.picture_from_render(render_id)

    def picture_from_library(self, library_id: str) -> dict:
        return self.live.picture_from_library(library_id)

    def picture_file(self, source: Source) -> Path:
        return self.live.picture_file(source)

    def render_file(self, render_id: str) -> tuple[Path, str]:
        return self.live.render_file(render_id)

    def library_file(self, library_id: str) -> tuple[Path, str]:
        return self.live.library_file(library_id)

    def pictures(self, text: str = "") -> list[board_pictures.Listed]:
        return self.live.pictures(text)

    def game(self) -> Game:
        return self.live.game()

    def characters(self, whole: bool = False) -> list[board_characters.Character]:
        return self.live.characters(whole)

    def relate_characters(self, data: Mapping[str, object]) -> Related:
        raise Invalid(
            "relation.ask_first",
            "a tie is kept in the catalog at once, and this turn only proposes; "
            "ask for it in a line without the web, with ask first off",
        )

    def create_character(self, sent: CharacterSent) -> Made:
        raise Invalid(
            "character.ask_first",
            "a character is kept in the catalog at once, and this turn only proposes; "
            "ask for it in a line without the web, with ask first off",
        )

    def add_variation(self, base_id: str, name: str, own: Sequence[str]) -> VariationMade:
        raise Invalid(
            "variation.ask_first",
            "a variation is kept in the catalog at once, and this turn only proposes; "
            "ask for it in a line without the web, with ask first off",
        )

    def tag(self, owners: Sequence[OwnerSaid], change: TagChange) -> list[Tagged]:
        raise _tags_ask_first()

    def tags(self) -> list[TagCount]:
        return self.live.tags()

    def tagged(self, tags: Sequence[str], kinds: Sequence[OwnerKind], every: bool) -> list[Carrier]:
        return self.live.tagged(tags, kinds, every)

    def tidy_tags(self, sent: TidySent) -> Done:
        raise _tags_ask_first()

    def assign_animation(self, sent: AssignSent) -> Assigned:
        raise _animation_ask_first()

    def unassign_animation(
        self, character_id: str, anim_type: str, directions: Sequence[str]
    ) -> Unassigned:
        raise _animation_ask_first()


def _tags_ask_first() -> Invalid:
    return Invalid(
        "tags.ask_first",
        "tags are kept at once, and this turn only proposes; "
        "ask for them in a line without the web, with ask first off",
    )


def _animation_ask_first() -> Invalid:
    return Invalid(
        "sprites.ask_first",
        "sprite work is kept at once, and this turn only proposes; "
        "ask for it in a line without the web, with ask first off",
    )
