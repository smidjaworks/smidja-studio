"""The catalog's fixed vocabulary: statuses, roles, direction names and the seeded lists.

Status is an ordered enum shared by everything that can be finished. A required
slot with no row reads as ``missing``, so "missing" is derived and never needs a row.
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

# Lowest first: a cell shows the lowest status among its directions.
STATUSES = ("missing", "planned", "in_progress", "needs_review", "approved")
DONE = "approved"
PRIORITIES = ("must", "nice")
ROLES = ("player", "npc", "enemy", "boss", "other")
ANIM_CATEGORIES = ("movement", "combat", "reaction", "interaction", "emote")
BACKGROUND_TYPES = ("parallax", "scene", "tileset", "skybox", "overlay")
AREA_KINDS = ("level", "biome", "screen")
LINK_KINDS = ("library", "frameset")
# What a picture in a character's gallery is: only a reference is sent to a render.
REF_ROLES = ("reference", "promotional", "concept", "other")
DRAWN_FROM = "reference"
CAPTION_MAX = 120
DIRECTION_COUNTS = (1, 2, 4, 8)
# How the game is seen: side (a platformer's camera, left and right), top-down or isometric.
VIEWS = ("side", "top_down", "isometric")

# The names a direction count means everywhere; 1 direction is the empty string. They are in compass
# order, clockwise from up, which is the order a person reads them in.
DIRECTIONS = {
    1: [""],
    2: ["left", "right"],
    4: ["up", "right", "down", "left"],
    8: [
        "up",
        "up_right",
        "right",
        "down_right",
        "down",
        "down_left",
        "left",
        "up_left",
    ],
}
ALL_DIRECTIONS = {name for names in DIRECTIONS.values() for name in names}
# One order for every list that shows directions, whatever the character's count.
COMPASS = ["", "up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"]

# (name, category, loops, frames, fps): the master list a new catalog starts with.
DEFAULT_ANIM_TYPES = (
    ("idle", "movement", True, 6, 8),
    ("walk", "movement", True, 8, 10),
    ("run", "movement", True, 8, 12),
    ("jump", "movement", False, 6, 12),
    ("attack", "combat", False, 6, 14),
    ("hurt", "reaction", False, 3, 12),
    ("death", "reaction", False, 8, 10),
)

# The categories assets are filed under: children of one "Sprite" root, editable.
DEFAULT_ASSET_TYPES = (
    "Prop",
    "Item",
    "Pickup",
    "Projectile",
    "UI element",
    "Icon",
    "VFX",
    "Destructible",
    "Interactable",
)

# The kinds of item filed under "Item" (seeded by revision 0025 under it, as children).
ITEM_PARENT = "Item"
DEFAULT_ITEM_TYPES = ("Weapon", "Accessory", "Outfit")

# How an item sits in a look's slot: drawn over every animation at the point the slot rides (no new
# frames), or drawn into her own frames (the look's animations are made again). And on which side
# of her body it is drawn.
ITEM_HOWS = ("attached", "drawn_in")
ITEM_LAYERS = ("front", "behind")

# The game's slots a new catalog starts with: (name, the point it rides, its layer, the item type
# its items are usually filed under, always drawn in). An outfit rides no point: it is her clothes.
DEFAULT_ITEM_SLOTS = (
    ("main hand", "hand", "front", "Weapon", False),
    ("off hand", "hand_off", "front", "Weapon", False),
    ("head", "head", "front", "Accessory", False),
    ("shoulders", "shoulders", "behind", "Accessory", False),
    ("back", "back", "behind", "Accessory", False),
    ("waist", "waist", "front", "Accessory", False),
    ("outfit", None, "front", "Outfit", True),
)

# Layer presets are applied to an area; each layer becomes a real background row.
DEFAULT_LAYER_PRESETS = {
    "Parallax forest": [
        ("sky", "skybox"),
        ("far hills", "parallax"),
        ("mid trees", "parallax"),
        ("near trees", "parallax"),
        ("foreground", "overlay"),
    ],
}


def status_rank(status: str) -> int:
    return STATUSES.index(status) if status in STATUSES else 0


def compass_rank(direction: str) -> int:
    return COMPASS.index(direction) if direction in COMPASS else len(COMPASS)


def directions_of(count: int) -> list[str]:
    if count not in DIRECTIONS:
        raise Invalid(
            "catalog.directions_unknown",
            "directions must be one of {allowed}",
            allowed=", ".join(map(str, DIRECTION_COUNTS)),
        )
    return list(DIRECTIONS[count])


def lowest(statuses) -> str:
    """The lowest status of a group; ``missing`` for none."""
    found = list(statuses)
    return min(found, key=status_rank) if found else "missing"
