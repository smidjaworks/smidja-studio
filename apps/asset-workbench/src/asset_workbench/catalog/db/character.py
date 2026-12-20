"""Characters, what they require on top of their template, and the animation rows."""

from __future__ import annotations

from sqlalchemy import (
    VARCHAR,
    Boolean,
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
)
from sqlmodel import Field, SQLModel, UniqueConstraint

from .base import new_id, now

# How long a variation's name, and a base's label among its variations, may be.
VARIATION_NAME_MAX = 64


class Character(SQLModel, table=True):
    __tablename__ = "characters"
    __table_args__ = (
        CheckConstraint("directions IN (1, 2, 4, 8)", name="directions"),
        Index("ix_characters_template_id", "template_id"),
        Index("ix_characters_variant_of", "variant_of"),
        Index("ix_characters_portrait_set", "portrait_set"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    name: str = Field(sa_column=Column(VARCHAR(64), nullable=False))
    description: str = Field(default="", sa_column=Column(VARCHAR(2048), nullable=False))
    role: str = Field(default="other", sa_column=Column(VARCHAR(16), nullable=False))
    directions: int = Field(default=1, sa_column=Column(Integer, nullable=False))
    template_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("templates.id", ondelete="SET NULL"), nullable=True
        ),
    )
    # A variation (a fire form, a winter coat, a recolour) points at its base: it shares the base's
    # name, role, directions, template, ties and story, and owns, follows or does not need each of
    # the base's animations (catalog/coverage.py). A variation of a variation is refused.
    variant_of: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="SET NULL"), nullable=True
        ),
    )
    # What a base is called among its variations ("court robe"); empty: "the base".
    variation_label: str | None = Field(
        default=None, sa_column=Column(VARCHAR(VARIATION_NAME_MAX), nullable=True)
    )
    # How tall the character stands in the game's own pixels; pick, edit and the normalise dialog
    # offer it as the height frames are brought to. A variation without its own takes its base's.
    standing_height: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    portrait_kind: str | None = Field(default=None, sa_column=Column(VARCHAR(16), nullable=True))
    portrait_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    # The project a frame-set link's set lives in (its folder's path); null for a library link.
    portrait_project: str | None = Field(
        default=None, sa_column=Column(VARCHAR(1024), nullable=True)
    )
    # A frame-set portrait by id (``frame_sets.id``) and optionally its version; see
    # ``Animation.source_set``.
    portrait_set: str | None = Field(default=None, sa_column=Column(VARCHAR(8), nullable=True))
    portrait_version: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    artist: str = Field(default="", sa_column=Column(VARCHAR(128), nullable=False))
    license: str = Field(default="", sa_column=Column(VARCHAR(128), nullable=False))
    notes: str = Field(default="", sa_column=Column(VARCHAR(2048), nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class CharacterRef(SQLModel, table=True):
    """One picture of a character's gallery: shown in the catalog, offered as a generate source
    while its ``role`` is ``reference``.

    A link like a portrait is: a library entry (``project`` null) or a frame set in a project.
    ``role`` says what the picture is (``catalog.vocab.REF_ROLES``): only a reference is drawn
    from; promotional art, concept art and the rest are kept with the character, never sent to a
    render. ``caption`` is a line under it.
    """

    __tablename__ = "character_refs"
    __table_args__ = (
        Index("ix_character_refs_character_id", "character_id"),
        Index("ix_character_refs_set_id", "set_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    kind: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    ref: str = Field(sa_column=Column(VARCHAR(1024), nullable=False))
    project: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    # A frame set of this game's by id, and optionally its version (``Animation.source_set``).
    set_id: str | None = Field(default=None, sa_column=Column(VARCHAR(8), nullable=True))
    version: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    role: str = Field(
        default="reference",
        sa_column=Column(VARCHAR(16), nullable=False, server_default="reference"),
    )
    caption: str = Field(
        default="", sa_column=Column(VARCHAR(120), nullable=False, server_default="")
    )


class CharacterBoard(SQLModel, table=True):
    """A board a character came from: one of a game's boards, and the things on it (a group,
    the pictures and notes) it was made of; none names the whole board.

    The board lives in the game (``project``, its folder), as a JSON file of its own, so this is
    only where to look: a board removed or a thing gone shows as such, never fails a read.
    """

    __tablename__ = "character_boards"
    __table_args__ = (Index("ix_character_boards_character_id", "character_id"),)

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    project: str = Field(sa_column=Column(VARCHAR(1024), nullable=False))
    board_id: str = Field(sa_column=Column(VARCHAR(16), nullable=False))
    # The things' ids, as a JSON list.
    item_ids: str = Field(default="[]", sa_column=Column(Text, nullable=False))


class CharacterSound(SQLModel, table=True):
    """One sound a character makes: on one of its animations (from a frame of it, or as it
    starts), or a voice line of its own, named (``greet``). Several on one action and frame are
    takes the game picks between. The sound is a library entry of kind track.
    """

    __tablename__ = "character_sounds"
    __table_args__ = (
        CheckConstraint("(anim_type_id IS NULL) != (voice IS NULL)", name="one_action"),
        Index("ix_character_sounds_character_id", "character_id"),
        Index("ix_character_sounds_anim_type_id", "anim_type_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    position: int = Field(default=0, sa_column=Column(Integer, nullable=False))
    anim_type_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("anim_types.id", ondelete="CASCADE"), nullable=True
        ),
    )
    voice: str | None = Field(default=None, sa_column=Column(VARCHAR(48), nullable=True))
    track_ref: str = Field(sa_column=Column(VARCHAR(40), nullable=False))
    # The animation's frame it starts on (0 is the first); null: as the animation starts.
    frame: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    gain_db: float = Field(default=0.0, sa_column=Column(Float, nullable=False))


RELATION_KINDS = ("family", "friend", "ally", "rival", "enemy", "mentor", "serves", "other")


class CharacterRelation(SQLModel, table=True):
    """A tie between two characters, read "from is to's label" (Ember Matron is Fire Mage's
    ``mother``): a kind, free words, whether it holds both ways, and a note for the writer.

    One per ordered pair; a tie both ways is also the only one of its reverse pair (the repository
    holds that, a constraint cannot). It goes with either character. The board shows these
    between characters' cards; it never keeps them.
    """

    # SQLModel types __tablename__ as a declared_attr; a plain name is what it takes at run time.
    __tablename__ = "character_relations"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        UniqueConstraint("from_id", "to_id", name="uq_character_relations_from_id_to_id"),
        CheckConstraint("from_id != to_id", name="two_ends"),
        CheckConstraint(
            "kind IN ('family', 'friend', 'ally', 'rival', 'enemy', 'mentor', 'serves', 'other')",
            name="kind",
        ),
        Index("ix_character_relations_to_id", "to_id"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    from_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    to_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=False
        )
    )
    kind: str = Field(default="other", sa_column=Column(VARCHAR(8), nullable=False))
    label: str = Field(default="", sa_column=Column(VARCHAR(80), nullable=False))
    mutual: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    # Markdown, sent to the writer with both characters.
    note: str = Field(default="", sa_column=Column(Text, nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))


class CharacterReq(SQLModel, table=True):
    """One animation a character adds to, or removes from, what its template requires."""

    __tablename__ = "character_req"
    __table_args__ = (
        CheckConstraint("mode IN ('add', 'remove')", name="mode"),
        Index("ix_character_req_anim_type_id", "anim_type_id"),
    )

    character_id: str = Field(
        sa_column=Column(
            VARCHAR(8),
            ForeignKey("characters.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
    anim_type_id: str = Field(
        sa_column=Column(
            VARCHAR(8),
            ForeignKey("anim_types.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
    mode: str = Field(sa_column=Column(VARCHAR(8), nullable=False))


class Animation(SQLModel, table=True):
    """One slot: an animation type for one direction of a character or an asset.

    A required slot with no row is ``missing``; a row exists once someone sets it. A variation's
    rows are its own: a type it has any row of is its own, the rest it follows from its base.
    """

    __tablename__ = "animations"
    __table_args__ = (
        UniqueConstraint(
            "character_id",
            "anim_type_id",
            "direction",
            name="uq_animations_character_slot",
        ),
        UniqueConstraint("asset_id", "anim_type_id", "direction", name="uq_animations_asset_slot"),
        CheckConstraint("(character_id IS NULL) != (asset_id IS NULL)", name="one_owner"),
        # An owner's slots are found by the unique constraints above, which lead with it.
        Index("ix_animations_anim_type_id", "anim_type_id"),
        Index("ix_animations_source_set", "source_set"),
    )

    id: str = Field(default_factory=new_id, sa_column=Column(VARCHAR(8), primary_key=True))
    character_id: str | None = Field(
        default=None,
        sa_column=Column(
            VARCHAR(8), ForeignKey("characters.id", ondelete="CASCADE"), nullable=True
        ),
    )
    asset_id: str | None = Field(
        default=None,
        sa_column=Column(VARCHAR(8), ForeignKey("assets.id", ondelete="CASCADE"), nullable=True),
    )
    anim_type_id: str = Field(
        sa_column=Column(
            VARCHAR(8), ForeignKey("anim_types.id", ondelete="CASCADE"), nullable=False
        )
    )
    direction: str = Field(default="", sa_column=Column(VARCHAR(16), nullable=False))
    status: str = Field(default="planned", sa_column=Column(VARCHAR(16), nullable=False))
    priority: str = Field(default="must", sa_column=Column(VARCHAR(8), nullable=False))
    source_kind: str | None = Field(default=None, sa_column=Column(VARCHAR(16), nullable=True))
    source_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    # The project a frame-set link's set lives in (its folder's path); null for a library link
    # and for a link by id (a set of this game's, ``source_set``).
    source_project: str | None = Field(default=None, sa_column=Column(VARCHAR(1024), nullable=True))
    # The frame set (``frame_sets.id``) and, optionally, its version a frame-set link names. No
    # foreign key: a removed set's row stays, and a dump restored elsewhere reads as missing.
    source_set: str | None = Field(default=None, sa_column=Column(VARCHAR(8), nullable=True))
    source_version: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    frames: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    fps: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    frame_w: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    frame_h: int | None = Field(default=None, sa_column=Column(Integer, nullable=True))
    # The files the slot is made of: library entry ids (a sheet, an animation). No foreign key:
    # the library is not part of a catalog dump, and a removed entry shows as a broken link.
    sheet_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    # Which of the sheet's animations the slot is: the sheet and this name are its one link. The
    # animation file (`anim_ref`) is that animation's preview, or a slot's from before names.
    anim_name: str | None = Field(default=None, sa_column=Column(VARCHAR(64), nullable=True))
    anim_ref: str | None = Field(default=None, sa_column=Column(VARCHAR(40), nullable=True))
    notes: str = Field(default="", sa_column=Column(VARCHAR(2048), nullable=False))
    created: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
    updated: str = Field(default_factory=now, sa_column=Column(VARCHAR(20), nullable=False))
