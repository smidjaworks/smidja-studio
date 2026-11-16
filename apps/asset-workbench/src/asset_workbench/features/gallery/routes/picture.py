"""One picture of the assets changed by hand: the viewer's quick turn (``POST /assets/picture/turn``)
and the edit page of one picture (``POST /assets/picture/edit``, ``edit/keep``, ``edit/close``).

The page shows the turns as they are made and sends them only to keep them, as a new asset or
in the picture's place (see ``picture_turn``); the edit page works on a set of one frame made
from the picture (see ``picture_edit``).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ....services.gallery_service import GalleryService
from ....services.saves import SaveFlow
from ....studio import Studio
from ....web.deps import get_gallery, get_save_flow, get_studio
from .. import picture_edit, picture_turn

router = APIRouter(prefix="/assets/picture")

MAX_ID = 200
# A crop's box is in pixels of a picture no larger than this on a side.
MAX_SIDE = 65536


class StepBody(BaseModel):
    op: picture_turn.Step
    # A crop's box, in the picture as the steps before it left it.
    x: int = Field(default=0, ge=0, le=MAX_SIDE)
    y: int = Field(default=0, ge=0, le=MAX_SIDE)
    w: int = Field(default=0, ge=0, le=MAX_SIDE)
    h: int = Field(default=0, ge=0, le=MAX_SIDE)


class TurnBody(BaseModel):
    library_id: str = Field(max_length=MAX_ID)
    steps: list[StepBody] = Field(min_length=1, max_length=picture_turn.MAX_STEPS)
    # "new": a new asset beside it; "replace": in its place, the old picture kept dropped.
    keep: picture_turn.Keep = "new"


@router.post("/turn")
def turn(
    body: TurnBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """Lay the steps on the picture, in order, and keep the result as a new asset or in its
    place (the answer is a ``picture_turn.Kept``)."""
    entry = picture_turn.picture_entry(gallery, body.library_id)
    picture_turn.check_keep(entry, body.keep)
    steps: list[picture_turn.TurnStep] = [
        {"op": s.op, "x": s.x, "y": s.y, "w": s.w, "h": s.h} for s in body.steps
    ]
    data = picture_turn.turned_png(entry, steps)
    kept = picture_turn.keep_picture(
        studio, flow, entry, data, body.keep, picture_turn.words_of(steps)
    )
    return dict(kept)


# ---- the edit page of one picture ----


class PictureBody(BaseModel):
    library_id: str = Field(max_length=MAX_ID)


class EditKeepBody(BaseModel):
    library_id: str = Field(max_length=MAX_ID)
    set: str = Field(max_length=MAX_ID)
    keep: picture_turn.Keep = "new"
    # A crop the page drew over the saved frame, laid on last; none keeps the frame whole.
    crop: StepBody | None = None


class EditCloseBody(BaseModel):
    set: str = Field(max_length=MAX_ID)
    back: str | None = Field(default=None, max_length=MAX_ID)


@router.post("/edit")
def open_editor(
    body: PictureBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """The picture as a working set of one frame, opened for the editor (a
    ``picture_edit.Opened``: the set, the set open before, the picture's name)."""
    entry = picture_turn.picture_entry(gallery, body.library_id)
    picture_turn.opened(entry)  # a file that is gone is said now, not in the editor
    return dict(picture_edit.open_picture(studio, entry))


@router.post("/edit/keep")
def keep_edit(
    body: EditKeepBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """What the editor saved for the working set, kept as a new asset or in the picture's place
    (a ``picture_turn.Kept``). The working set stays until the page closes it."""
    entry = picture_turn.picture_entry(gallery, body.library_id)
    picture_turn.check_keep(entry, body.keep)
    crop: picture_turn.TurnStep | None = None
    if body.crop is not None:
        box = body.crop
        crop = {"op": "crop", "x": box.x, "y": box.y, "w": box.w, "h": box.h}
    data = picture_edit.edited_png(studio, entry, body.set, crop)
    kept = picture_turn.keep_picture(
        studio, flow, entry, data, body.keep, picture_edit.detail_of(crop)
    )
    return dict(kept)


@router.post("/edit/close")
def close_editor(body: EditCloseBody, studio: Studio = Depends(get_studio)) -> dict:
    """Drop the working set and open the set that was open before it."""
    return {"active": picture_edit.close(studio, body.set, body.back)}
