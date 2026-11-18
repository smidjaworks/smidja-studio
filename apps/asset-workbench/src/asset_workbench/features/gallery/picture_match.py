"""One picture's character matched to another's size (TODO canvas 2026-11-18-b, S).

A video that zoomed in leaves frames whose character is bigger than in the rest. *match size
to…* measures the character in a picture (``sprite_workbench.size.measure``: its silhouette's
box, the picture's own cut, else what a default cut would keep) and scales the picture so the
character is as tall as a reference's, on the canvas the picture had (``size.match_height``):
the feet (or centre, or top) stay on their row, room that opens is see-through and what passes
the edge is cut. The target is a height in pixels: the page reads it from the reference picture
(measured here too) or the catalog character's standing height.

The edit page of one picture lays it on as the picture is kept, before the crop
(``picture_edit``); the assets' selection matches several pictures to one target at once, each
kept as the quick turn keeps (``picture_turn.keep_picture``), a picture already that tall left
as it is.
"""

from __future__ import annotations

from typing import Literal, TypedDict

from PIL import Image

from sprite_workbench.size import Measure, match_height, measure
from sprite_workbench.web.errors import Invalid

from ...services.gallery_service import GalleryService
from ...services.saves import SaveFlow
from ...studio import Studio
from . import picture_turn

# Pictures are measured on a copy this long on its longest side; the box is answered in the
# picture's own pixels.
SIDE = 1024
# The most pictures one measure or one match takes.
MAX_PICTURES = 200

Anchor = Literal["feet", "centre", "top"]
Resample = Literal["nearest", "smooth"]


class MatchKnobs(TypedDict):
    """What a match brings the character to: ``target`` pixels tall, standing on ``anchor``."""

    target: int
    anchor: Anchor
    resample: Resample


class PictureHeight(TypedDict):
    """One picture's character, measured: its box in the picture's pixels (``height`` 0 and the
    rest naught when nothing stands out of it) and the picture's size."""

    id: str
    label: str
    height: int
    width: int
    top: int
    left: int
    canvas_width: int
    canvas_height: int


class Matched(TypedDict):
    """What a match of several made, and the pictures already at the height, left as they are."""

    made: list[picture_turn.Kept]
    same: list[str]


def measured_box(image: Image.Image) -> Measure:
    return measure(image, max_side=SIDE)


def height_of(entry: dict[str, object]) -> PictureHeight:
    """``entry``'s character, measured."""
    image = picture_turn.opened(entry)
    found = measured_box(image)
    box = found.box or (0, 0, 0, 0)
    return {
        "id": str(entry["id"]),
        "label": picture_turn.label_of(entry),
        "height": found.height,
        "width": found.width,
        "top": box[1],
        "left": box[0],
        "canvas_width": image.width,
        "canvas_height": image.height,
    }


def matched(image: Image.Image, knobs: MatchKnobs, name: str) -> tuple[Image.Image, float]:
    """``image`` with its character ``knobs["target"]`` tall on its own canvas, and the scale; a
    picture with nothing standing out of it is refused, naming it."""
    found = measured_box(image)
    if found.box is None:
        raise Invalid(
            "picture.no_character",
            "nothing stands out of {name}'s background to measure",
            name=name,
        )
    return match_height(
        image, knobs["target"], anchor=knobs["anchor"], resample=knobs["resample"], found=found
    )


def words_of(knobs: MatchKnobs, scale: float) -> str:
    """The match as the item history's detail says it: ``matched to 168 px tall (×0.79)``."""
    return f"matched to {knobs['target']} px tall (×{scale:.2f})"


def _check(
    gallery: GalleryService, ids: list[str], keep: picture_turn.Keep
) -> list[dict[str, object]]:
    """The entries, every one a still that may be kept so, before any pixel is worked on."""
    entries = [picture_turn.picture_entry(gallery, library_id) for library_id in ids]
    for entry in entries:
        picture_turn.check_keep(entry, keep)
    return entries


def match_pictures(
    studio: Studio,
    flow: SaveFlow,
    gallery: GalleryService,
    ids: list[str],
    knobs: MatchKnobs,
    keep: picture_turn.Keep,
) -> Matched:
    """Each picture of ``ids`` with its character ``knobs["target"]`` tall, kept as a new asset or
    in its place; one already that tall is left as it is. Every picture is measured before any
    is kept, so one with nothing in it refuses the lot."""
    entries = _check(gallery, list(dict.fromkeys(ids)), keep)
    worked = []
    for entry in entries:
        name = picture_turn.label_of(entry)
        worked.append((entry, *matched(picture_turn.opened(entry), knobs, name)))
    made: list[picture_turn.Kept] = []
    same: list[str] = []
    for entry, image, scale in worked:
        if scale == 1.0:
            same.append(str(entry["id"]))
            continue
        data = picture_turn.png_of(image)
        made.append(
            picture_turn.keep_picture(studio, flow, entry, data, keep, words_of(knobs, scale))
        )
    return {"made": made, "same": same}
