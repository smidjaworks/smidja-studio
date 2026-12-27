"""What the catalog's routes accept: one body per kind of thing, and the links between them.

A field left out of a body stays as it is on an update, so the fields are all optional (see
``CatalogService``, which is handed only what the page sent).
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..web.wire import Upload


class Link(BaseModel):
    kind: str
    # A library entry's id, or a frame set's name (with its project); a frame set named by its
    # id needs none.
    ref: str = ""
    # The folder of the project a frame set lives in; a library link has none.
    project: str | None = None
    # A frame set of the game's by its id (ADR 0007), and the version meant, when one is.
    set_id: str | None = None
    version: int | None = Field(default=None, ge=1)


class RefLink(Link):
    # What a picture of a character's gallery is (reference, promotional, concept, other) and the
    # line under it; left out, a picture it has keeps its own and a new one is a reference.
    role: str | None = None
    caption: str | None = Field(default=None, max_length=240)


class BoardLink(BaseModel):
    # A board of a game (its folder; null is the game open now) and the things on it a character
    # was made of; none names the whole board.
    project: str | None = None
    board_id: str = Field(min_length=1, max_length=16)
    item_ids: list[str] = Field(default=[], max_length=200)


class AnimTypeBody(BaseModel):
    id: str | None = None
    name: str | None = None
    category: str | None = None
    loops: bool | None = None
    frames: int | None = None
    fps: int | None = None


class TemplateBody(BaseModel):
    id: str | None = None
    name: str | None = None
    notes: str | None = None
    anim_type_ids: list[str] | None = None


class GameBody(BaseModel):
    # side, top_down or isometric; null forgets it.
    view: str | None = None


class CharacterSoundBody(BaseModel):
    # An animation's (its type) or a voice line's (its name): one of the two.
    anim_type_id: str | None = None
    voice: str | None = None
    track_ref: str
    frame: int | None = None
    gain_db: float = 0.0


class SoundTabBody(BaseModel):
    # The character, and the action the sound is for: an animation's type or a voice line's name.
    character_id: str
    anim_type_id: str | None = None
    voice: str | None = Field(default=None, max_length=48)


class CharacterRelationBody(BaseModel):
    """A tie to make (``from_id``, ``to_id``, ``kind``) or to change by its ``id``; the kind is
    checked by the repository, so a wrong one is ``relation.kind_unknown``."""

    id: str | None = None
    from_id: str | None = None
    to_id: str | None = None
    kind: str | None = None
    label: str | None = None
    mutual: bool | None = None
    note: str | None = None


class CharacterBody(BaseModel):
    id: str | None = None
    name: str | None = None
    description: str | None = None
    role: str | None = None
    directions: int | None = None
    template_id: str | None = None
    variant_of: str | None = None
    # What a base is called among its variations ("court robe"); blank: "the base".
    variation_label: str | None = Field(default=None, max_length=64)
    standing_height: int | None = None
    portrait: Link | None = None
    # The character's gallery, in order (the pictures it is drawn from are its references);
    # null leaves it as it is.
    references: list[RefLink] | None = None
    # The boards it came from, in order; null leaves them as they are.
    boards: list[BoardLink] | None = None
    # Its sounds, in order; null leaves them as they are.
    sounds: list[CharacterSoundBody] | None = Field(default=None, max_length=400)
    artist: str | None = None
    license: str | None = None
    notes: str | None = None
    tags: list[str] | None = None


class PicturesBody(BaseModel):
    # The pictures a thing is made from: renders of this project (saved to the library on the
    # way), then library entries, then pictures of the board's own (file names, kept in the
    # library on the way), in that order.
    render_ids: list[str] = []
    library_ids: list[str] = []
    board_pictures: list[str] = []
    # Which of them is the portrait (an asset's or a background's source), by position in that
    # order.
    portrait: int = 0
    tags: list[str] | None = None


class CharacterFromImagesBody(PicturesBody):
    name: str
    role: str | None = None
    description: str | None = None
    # The board it is made on, and the things it is made of there.
    board: BoardLink | None = None


class AssetFromImagesBody(PicturesBody):
    # Only the portrait is kept: an asset links one picture, its source.
    name: str
    type_id: str | None = None
    priority: str | None = None
    w: int | None = None
    h: int | None = None
    notes: str | None = None


class BackgroundFromImagesBody(PicturesBody):
    # Only the portrait is kept, as for an asset. The area is one there is, or a new one by name.
    name: str
    area_id: str | None = None
    area_name: str | None = None
    type: str | None = None
    tileable: bool | None = None
    priority: str | None = None
    w: int | None = None
    h: int | None = None
    notes: str | None = None


class CharacterReferencesBody(BaseModel):
    id: str
    # Renders of this project, saved to the library on the way, added after the references it
    # has (one it already has stays where it is).
    render_ids: list[str] = Field(default=[], max_length=16)
    # Pictures of any kind, in the order picked, after the renders: a render or a board picture
    # (kept in the library on the way), a library entry, a frame set (linked as it is).
    pictures: list[Link] = Field(default=[], max_length=32)
    # Which of `pictures` becomes the portrait; null keeps the one it has.
    portrait: int | None = None
    # What every picture added is; a reference unless said.
    role: str | None = None


class CharacterRefsBody(BaseModel):
    # Some pictures of one character's gallery, by their ids, and what to set on each: its role,
    # its caption, or both; one left out stays as it is.
    character_id: str
    ids: list[str] = Field(min_length=1, max_length=200)
    role: str | None = None
    caption: str | None = Field(default=None, max_length=240)


class RemoveRefsBody(BaseModel):
    # Some pictures of one character's gallery to take out, by their ids.
    character_id: str
    ids: list[str] = Field(min_length=1, max_length=2000)


class CharacterBoardBody(BaseModel):
    # One board to link to a character, or to unlink from it (its project and id say which).
    character_id: str
    board: BoardLink


class ApplyTemplateBody(BaseModel):
    character_id: str
    template_id: str | None = None
    clear_overrides: bool = False


class RequirementBody(BaseModel):
    character_id: str
    anim_type_id: str
    # add or remove against the template, or default to go back to what it says.
    mode: str


class AnimationBody(BaseModel):
    id: str | None = None
    character_id: str | None = None
    asset_id: str | None = None
    anim_type_id: str | None = None
    direction: str | None = None
    # Several directions at once: the same change for each (a whole cell).
    directions: list[str] | None = None
    status: str | None = None
    priority: str | None = None
    source: Link | None = None
    frames: int | None = None
    fps: int | None = None
    frame_w: int | None = None
    frame_h: int | None = None
    # The slot's files, library entry ids; blank takes the link away. `anim_name` is which of
    # the sheet's animations the slot is.
    sheet_ref: str | None = None
    anim_name: str | None = None
    anim_ref: str | None = None
    notes: str | None = None


class AssignBody(BaseModel):
    # A library entry: a sheet or an animation.
    entry_id: str
    character_id: str | None = None
    asset_id: str | None = None
    anim_type_id: str
    # Left out, the one slot of a single-direction owner.
    directions: list[str] | None = None
    # As the slot's sheet or its animation; left out, what the entry is.
    use: str | None = None
    # With a sheet: which of its animations the slot is.
    animation: str | None = None
    # A slot already pointing at another file is refused unless this is on.
    replace: bool = False


class SceneLayerBody(BaseModel):
    # A slot of the catalog, or only a label for a sprite that is no slot of its own.
    animation_id: str | None = None
    label: str | None = None


class SceneCueBody(BaseModel):
    # A library track, or only a label for a sound kept beside the composed file.
    track_ref: str | None = None
    label: str | None = None
    at_ms: int = 0
    frame: int | None = None
    gain_db: float = 0.0


class SceneBody(BaseModel):
    id: str | None = None
    character_id: str | None = None
    asset_id: str | None = None
    name: str | None = None
    status: str | None = None
    priority: str | None = None
    length_ms: int | None = None
    source: Link | None = None
    notes: str | None = None
    # Sent, the list is replaced; left out, it is kept.
    layers: list[SceneLayerBody] | None = None
    cues: list[SceneCueBody] | None = None


class AreaBody(BaseModel):
    id: str | None = None
    name: str | None = None
    kind: str | None = None
    notes: str | None = None


class LayerBody(BaseModel):
    name: str
    type: str = "parallax"


class LayerPresetBody(BaseModel):
    id: str | None = None
    name: str | None = None
    layers: list[LayerBody] | None = None


class TagRuleBody(BaseModel):
    id: str | None = None
    field: str
    value: str
    tag: str


class ApplyPresetBody(BaseModel):
    area_id: str
    preset_id: str


class BackgroundBody(BaseModel):
    id: str | None = None
    area_id: str | None = None
    name: str | None = None
    type: str | None = None
    depth: int | None = None
    w: int | None = None
    h: int | None = None
    tileable: bool | None = None
    scroll: float | None = None
    variant: str | None = None
    status: str | None = None
    priority: str | None = None
    source: Link | None = None
    artist: str | None = None
    license: str | None = None
    notes: str | None = None
    tags: list[str] | None = None


class AssetTypeBody(BaseModel):
    id: str | None = None
    name: str | None = None
    parent_id: str | None = None
    default_status: str | None = None


class Grip(BaseModel):
    # Fractions of the picture's width and height, from its top left.
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class AssetBody(BaseModel):
    id: str | None = None
    name: str | None = None
    type_id: str | None = None
    status: str | None = None
    priority: str | None = None
    w: int | None = None
    h: int | None = None
    source: Link | None = None
    artist: str | None = None
    license: str | None = None
    notes: str | None = None
    tags: list[str] | None = None
    # An item's: where a hand holds it on its picture (null takes it away), the slot it usually
    # goes in, attached or drawn_in, front or behind.
    grip: Grip | None = None
    slot_id: str | None = None
    usually: str | None = None
    layer: str | None = None


class ItemSlotBody(BaseModel):
    id: str | None = None
    name: str | None = None
    # The point of the base animations it rides (hand, head, ...); null: none.
    point: str | None = None
    layer: str | None = None
    # What goes in it is always drawn in (an outfit).
    drawn_only: bool | None = None
    type_id: str | None = None


class CharacterItemBody(BaseModel):
    character_id: str
    slot_id: str
    # The item (an asset); null or left out empties the slot.
    asset_id: str | None = None
    how: str | None = None
    layer: str | None = None
    # The item's own short loop, a library sheet or animation; blank takes it away.
    loop_ref: str | None = None


class VariationBody(BaseModel):
    # The base it is a variation of (a variation of a variation is refused).
    base_id: str
    # Its own short name ("Fire form"); out of its family it reads "<base> · <name>".
    name: str = Field(min_length=1, max_length=64)
    # The animation types it owns from the start: a planned row in every direction of each.
    own: list[str] = Field(default=[], max_length=64)
    portrait: Link | None = None


class DumpBody(BaseModel):
    format: str
    version: int
    tables: dict


class LevelSpriteBody(BaseModel):
    # A slot of the catalog (its sheet and animation are what is drawn); null keeps a sprite whose slot went.
    animation_id: str | None = None
    name: str = ""
    x: int = 0
    y: int = 0
    scale: float = 1.0
    flip: bool = False


class LevelPropBody(BaseModel):
    # A library picture placed as it is (a crate, a tree); null keeps a prop whose picture went.
    picture: str | None = None
    name: str = ""
    x: int = 0
    y: int = 0
    scale: float = 1.0
    flip: bool = False
    # Drawn over the characters rather than behind them.
    front: bool = False
    # Stood on in play and in the game (a StaticBody2D round it in Godot).
    solid: bool = False


class LevelMarkerBody(BaseModel):
    name: str
    x: int = 0
    y: int = 0


class LevelTileLayerBody(BaseModel):
    name: str
    tileset_id: str | None = None
    src: int | None = None
    collision: str = "none"
    cells: list[list[int]] = []
    solid: list[list[int]] = []


class LevelExportBody(BaseModel):
    # The game's folder (Godot's holds project.godot); `engine` writes it (left out, kept);
    # `live` writes the level there on every save.
    folder: str = ""
    engine: str | None = None
    live: bool = False


class LevelBody(BaseModel):
    area_id: str
    w: int | None = None
    h: int | None = None
    view_w: int | None = None
    view_h: int | None = None
    tile: int | None = None
    actor_h: int | None = None
    # Sent, the list is replaced; left out, it is kept.
    sprites: list[LevelSpriteBody] | None = None
    props: list[LevelPropBody] | None = None
    markers: list[LevelMarkerBody] | None = None
    tiles: list[LevelTileLayerBody] | None = None
    export: LevelExportBody | None = None
    budget_mb: int | None = None


class NewLevelBody(BaseModel):
    name: str
    kind: str = "level"
    preset_id: str | None = None
    w: int | None = None
    h: int | None = None
    tile: int | None = None


class LevelSplitBody(BaseModel):
    """One picture through a workflow that answers its layers: a library entry or a dropped file."""

    area_id: str
    workflow: str
    render_id: str | None = None
    library_id: str | None = None
    upload: Upload | None = None


class LevelPictureBody(BaseModel):
    """A picture to place in a level (a prop, a background layer): a render, a library entry or a dropped file."""

    area_id: str
    render_id: str | None = None
    library_id: str | None = None
    upload: Upload | None = None


class LevelMendBody(BaseModel):
    background_id: str
    # How many px at each edge are blended into the picture's middle.
    strip: int = Field(64, ge=4, le=1024)


class ActBody(BaseModel):
    id: str | None = None
    name: str | None = None
    notes: str | None = None


class ActOrderBody(BaseModel):
    ids: list[str]


class QuestBody(BaseModel):
    id: str | None = None
    act_id: str | None = None
    name: str | None = None
    kind: str | None = None
    summary: str | None = None
    # Where it sits on the map; null puts it back where tidy lays it.
    map_x: int | None = None
    map_y: int | None = None


class QuestOrderBody(BaseModel):
    act_id: str
    ids: list[str]


class QuestStepBody(BaseModel):
    id: str | None = None
    quest_id: str | None = None
    goal: str | None = None
    area_id: str | None = None
    # Sent, the list is replaced; left out, it is kept.
    who: list[str] | None = None
    staging: str | None = None
    state: str | None = None
    needs: list[str] | None = None
    gives: list[str] | None = None


class StepOrderBody(BaseModel):
    quest_id: str
    ids: list[str]


class QuestRelationBody(BaseModel):
    from_id: str
    to_id: str
    label: str | None = None


class StorySentenceBody(BaseModel):
    quest_id: str
    sentence: str


class DialogBody(BaseModel):
    id: str | None = None
    step_id: str | None = None
    name: str | None = None


class DialogLineBody(BaseModel):
    id: str | None = None
    dialog_id: str | None = None
    # The id of the line the new one goes right after; left out, it goes at the end.
    after: str | None = None
    # One row of the screenplay; read into the line's fields on the server.
    text: str | None = None
    # Where the block this line starts sits on the flow; null puts it back where tidy lays it.
    map_x: int | None = None
    map_y: int | None = None


class LineOrderBody(BaseModel):
    dialog_id: str
    ids: list[str]


class LevelWriteBody(BaseModel):
    area_id: str
    folder: str
    # The engine whose adapter writes the level (features/catalog/exports/level.py level_engines).
    engine: str = "godot"
    # What to do with a file changed in Godot since the workbench wrote it: write nothing (ask), leave it (keep), or replace it.
    conflicts: str = "ask"
