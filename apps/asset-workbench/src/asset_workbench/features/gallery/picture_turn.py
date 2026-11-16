"""Turn, flip or crop one picture of the assets, and keep the result (the viewer's quick turn).

The page previews the turns on its own; only keeping them comes here, as the list of steps
taken in order (``left``, ``right``, ``flip_x``, ``flip_y``, ``crop`` with its box in the
picture as the steps before it left it), laid on the picture's own pixels with Pillow. A quarter
turn and a flip move whole pixels, so nothing is resampled.

What is made is kept one of two ways (``keep_picture``): **as a new asset** beside the old one,
labelled ``<label> · edited``, tagged ``edited`` with the source's tags and linked to it in the
item history (op ``edit``); or **in its place** (``replace``): the entry keeps its id, its marks
and whatever uses it (the catalog, a board, a level) and shows the new picture, while the
picture it showed is kept as an entry of its own, dropped (restorable from *dropped*), labelled
``<label> · before``, and linked as what the entry was made from. A replace never loses a
picture. The edit page of one picture keeps what it drew the same two ways.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Literal, TypedDict

from PIL import Image

from sprite_workbench.web.errors import Invalid, Missing

from ...marks import clean_tags
from ...services.gallery_service import GalleryService
from ...services.library_keeper import library_node
from ...services.saves import Made, SaveFlow
from ...studio import Studio

# What every picture kept as a new asset is tagged, and what its label says after the source's.
TAG = "edited"
MAX_LABEL = 120
ROLE = "edited from"
# The most steps one keep lays on.
MAX_STEPS = 64

Step = Literal["left", "right", "flip_x", "flip_y", "crop"]
Keep = Literal["new", "replace"]


class TurnStep(TypedDict):
    """One step of a turn: what it does, and a crop's box (in the picture as the steps before
    it left it; naught for the others)."""

    op: Step
    x: int
    y: int
    w: int
    h: int


class Kept(TypedDict):
    """What a keep made: the picture now showing the result, and, for a replace, the entry that
    keeps the picture it showed."""

    id: str
    label: str
    replaced: bool
    before: str | None


def picture_entry(gallery: GalleryService, library_id: str) -> dict:
    """The library entry ``library_id``, which must be a still picture."""
    entry = gallery.entry(library_id)
    if entry is None:
        raise Missing("library.image_missing", "no such image in the library: {id}", id=library_id)
    kind = entry.get("kind") or "still"
    if kind != "still":
        raise Invalid(
            "picture.not_a_picture", "a {kind} is not turned or edited, only a picture", kind=kind
        )
    return entry


def label_of(entry: dict) -> str:
    return str(entry.get("label") or Path(entry["file"]).stem)


def opened(entry: dict) -> Image.Image:
    """The entry's pixels; a file that is gone or is no picture is refused."""
    try:
        with Image.open(entry["file"]) as held:
            held.load()
            return held.copy()
    except (OSError, ValueError):
        raise Missing(
            "picture.unreadable", "{name} could not be read as a picture", name=label_of(entry)
        ) from None


def _cropped(image: Image.Image, step: TurnStep) -> Image.Image:
    x, y, w, h = (int(step.get(k, 0)) for k in ("x", "y", "w", "h"))
    width, height = image.size
    if w < 1 or h < 1 or x < 0 or y < 0 or x + w > width or y + h > height:
        raise Invalid("picture.crop_outside", "the crop is not inside the picture")
    return image.crop((x, y, x + w, y + h))


_TURNS = {
    "left": Image.Transpose.ROTATE_90,
    "right": Image.Transpose.ROTATE_270,
    "flip_x": Image.Transpose.FLIP_LEFT_RIGHT,
    "flip_y": Image.Transpose.FLIP_TOP_BOTTOM,
}


def turned(image: Image.Image, steps: list[TurnStep]) -> Image.Image:
    """``image`` with each step laid on in order."""
    for step in steps:
        op = step["op"]
        image = _cropped(image, step) if op == "crop" else image.transpose(_TURNS[op])
    return image


def png_of(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def same_picture(before: Image.Image, after: Image.Image) -> bool:
    return (
        before.size == after.size
        and before.convert("RGBA").tobytes() == after.convert("RGBA").tobytes()
    )


def turned_png(entry: dict, steps: list[TurnStep]) -> bytes:
    """The entry's picture with the steps laid on, as a PNG; steps that leave it as it was (two
    flips, four turns) are refused, since keeping them would keep a copy."""
    before = opened(entry)
    after = turned(before, steps)
    if same_picture(before, after):
        raise Invalid("picture.nothing_changes", "the picture is the same after these steps")
    return png_of(after)


_WORDS = {"left": "turned left", "right": "turned right", "flip_x": "flipped across"}


def words_of(steps: list[TurnStep]) -> str:
    """The steps as the item history's detail says them: ``turned left, cropped to 120 × 80``."""
    said = []
    for step in steps:
        op = step["op"]
        if op == "crop":
            said.append(f"cropped to {step.get('w')} × {step.get('h')}")
        else:
            said.append(_WORDS.get(op, "flipped down"))
    return ", ".join(said)


def check_keep(entry: dict, keep: Keep) -> None:
    """Refuse a replace of what is not kept, before any pixel is worked on."""
    if keep == "replace" and entry.get("state") != "kept":
        raise Invalid(
            "picture.replace_kept_only",
            "only a kept asset is replaced; keep it first, or save as a new asset",
        )


def keep_picture(
    studio: Studio, flow: SaveFlow, entry: dict, data: bytes, keep: Keep, detail: str
) -> Kept:
    """``data`` (a PNG made from ``entry``'s picture) kept as a new asset or in its place."""
    check_keep(entry, keep)
    if keep == "replace":
        now, before = flow.replaced_picture(studio, entry, data, detail=detail)
        return {"id": now["id"], "label": label_of(now), "replaced": True, "before": before["id"]}
    made: Made = {
        "parents": [{**library_node(entry), "role": ROLE}],
        "op": "edit",
        "detail": detail,
    }
    tags = clean_tags([*(entry.get("tags") or []), TAG], strict=False)
    label = f"{label_of(entry)} · {TAG}"[:MAX_LABEL]
    new = flow.made_picture(studio, data, label=label, tags=tags, made=made)
    return {"id": new["id"], "label": label_of(new), "replaced": False, "before": None}
