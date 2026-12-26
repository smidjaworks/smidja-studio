"""The edit stage's endpoints: the folder's frames, the originals, keyed
previews, and a save that carries the page's hand work.

The keyed preview is a GET with the knobs in the query, so a picture is one
request. The save is the one body with real shape -- per frame, the knobs
its key was applied with and two PNG layers -- so it is declared here rather
than passed through as knobs; the stage still checks every value.
"""

from __future__ import annotations

import base64

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from ... import crop as cropping
from ... import strays
from ...chain import Workbench
from ...remove import FramesRemoved
from ...services.saves import SaveFlow
from ..deps import get_save_flow, get_workbench

router = APIRouter()


def _knobs(
    method: str = Query(default="smooth"),
    color: str = Query(default=""),
    tolerance: int = Query(default=12),
    soft: int = Query(default=0),
    despill: bool = Query(default=False),
    defringe: int = Query(default=2),
    everywhere: bool = Query(default=False),
    border: int = Query(default=1),
    grid: str = Query(default="off"),
    halo_width: int = Query(default=2),
    halo_tolerance: int = Query(default=128),
    outline_dark: int = Query(default=60),
    outline_gap: int = Query(default=1),
    sample_from: str = Query(default="all"),
) -> dict:
    """The page's key knobs off the query string; the stage checks their values."""
    return {
        "method": method,
        "color": color,
        "tolerance": tolerance,
        "soft": soft,
        "despill": despill,
        "defringe": defringe,
        "everywhere": everywhere,
        "border": border,
        "grid": grid,
        "halo_width": halo_width,
        "halo_tolerance": halo_tolerance,
        "outline_dark": outline_dark,
        "outline_gap": outline_gap,
        "sample_from": sample_from,
    }


class FrameEditsBody(BaseModel):
    """One frame's work: ``source`` and ``layers`` (a stack), or the first format's ``key``,
    ``mask`` and ``paint``. The stage reads either (``layers.upgrade``) and checks every value."""

    model_config = ConfigDict(extra="allow")

    key: dict | None = None
    mask: str | None = None
    paint: str | None = None

    def spec(self) -> dict:
        return self.model_dump(exclude_unset=True)


class HandWorkBody(BaseModel):
    frames: dict[int, FrameEditsBody] | None = None
    # The set's resize (`art` or `width`/`height`, `fit`, `anchor`, `resample`,
    # `trim`); none keeps every frame at its own size. The stage checks it.
    size: dict | None = None
    # The edit stage's revision the page opened with; a save on other frames is refused (409).
    revision: str | None = None

    def edits(self) -> dict[int, dict]:
        return {index: body.spec() for index, body in (self.frames or {}).items()}


class EditSaveBody(HandWorkBody):
    # The set's anchors: `points` (names) and `frames` (frame index -> pivot, hurtbox, hitbox,
    # points). None leaves the saved file alone; an empty set takes it away.
    anchors: dict | None = None
    # What the page laid on the frames for this save, `{op, knobs}` (the background tab's "save as
    # a version"): the version says it was made by it. None: the version says what the save did.
    made: dict[str, object] | None = None
    # Replace the current version: the save is still the next one, and the one current before it
    # is forgotten after, unless something keeps it (the answer's `replaced` says which way).
    replace: bool = False


class ResizePreviewBody(HandWorkBody):
    index: int = 0


class SizeSurveyBody(BaseModel):
    """The hand work, and normalise's knobs (target, anchor, flag, resample, grow, force, keep)."""

    frames: dict[int, FrameEditsBody] | None = None
    normalise: dict | None = None
    revision: str | None = None

    def edits(self) -> dict[int, dict]:
        return {index: body.spec() for index, body in (self.frames or {}).items()}


@router.get("/edit/frames.json")
def frames(workbench: Workbench = Depends(get_workbench)) -> dict:
    return workbench.edit.payload()


@router.get("/edit/source/{index}")
def source(
    index: int,
    w: int | None = Query(default=None),
    v: str | None = Query(default=None),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    # ``v`` is the edit stage's revision the page shows: its frame ``index`` is not this one
    # once another set is open. A refusal is not kept by the browser; the originals may as well
    # be, as they never change under one revision; the keyed frame below depends on the knobs.
    workbench.require_revision("edit", v)
    return Response(
        workbench.edit.source_png(index, w),
        media_type="image/png",
        headers={"Cache-Control": "max-age=3600"},
    )


@router.get("/edit/frame/{index}")
def frame(
    index: int,
    knobs: dict = Depends(_knobs),
    v: str | None = Query(default=None),
    workbench: Workbench = Depends(get_workbench),
) -> Response:
    workbench.require_revision("edit", v)
    return Response(workbench.edit.frame_png(index, knobs), media_type="image/png")


@router.get("/edit/methods/{index}")
def methods(
    index: int,
    color: str = Query(default=""),
    border: int = Query(default=1),
    workbench: Workbench = Depends(get_workbench),
) -> dict[str, object]:
    """The methods that cannot key the frame, and why: the page greys their tiles. An answer,
    not a refusal, so asking about a frame already cut is no error."""
    return {"refused": workbench.edit.methods_refused(index, color, border)}


@router.post("/edit/resize")
def resize_preview(body: ResizePreviewBody, workbench: Workbench = Depends(get_workbench)) -> dict:
    # A POST, since the set's hand work rides along: the trim box is the set's.
    workbench.require_revision("edit", body.revision)
    png, info = workbench.edit.resized_preview(body.index, body.edits(), body.size)
    return {**info, "image": "data:image/png;base64," + base64.b64encode(png).decode("ascii")}


@router.post("/edit/size")
def size_survey(body: SizeSurveyBody, workbench: Workbench = Depends(get_workbench)) -> dict:
    """How tall the character is in each frame, which are off the set's height, and the scale
    a normalise with these knobs would give each. The hand work rides along, as resize's does."""
    workbench.require_revision("edit", body.revision)
    return workbench.edit.size_survey(body.edits(), body.normalise)


class CropFindBody(BaseModel):
    """The hand work, and how the crop's box is found: ``find`` (character or everything) and
    the ``room`` kept around it."""

    frames: dict[int, FrameEditsBody] | None = None
    find: str = "character"
    room: int = cropping.DEFAULT_ROOM
    revision: str | None = None

    def edits(self) -> dict[int | str, object]:
        return {index: body.spec() for index, body in (self.frames or {}).items()}


@router.post("/edit/crop/find")
def crop_find(
    body: CropFindBody, workbench: Workbench = Depends(get_workbench)
) -> dict[str, object]:
    """Each frame's box (the character's, or everything that shows), grown by the room, and
    their union: what the crop dialog draws. The hand work rides along, as the size survey's."""
    workbench.require_revision("edit", body.revision)
    found = cropping.find(workbench.edit, body.edits(), {"find": body.find, "room": body.room})
    return dict(found)


class StraysBody(BaseModel):
    """The hand work, what to look for (``knobs``), the frames to look at (every one when left
    out) and the finds kept, by frame. ``preview`` asks for one frame as the clean leaves it."""

    frames: dict[int, FrameEditsBody] | None = None
    knobs: dict[str, object] = {}
    indices: list[int] | None = None
    keep: dict[int, list[str]] = {}
    preview: int | None = None
    revision: str | None = None

    def edits(self) -> dict[int | str, object]:
        return {index: body.spec() for index, body in (self.frames or {}).items()}


@router.post("/edit/strays")
def find_strays(
    body: StraysBody, workbench: Workbench = Depends(get_workbench)
) -> dict[str, object]:
    """What the clean would take out of each frame, for the strays tab to mark, and the previewed
    frame cleaned. The hand work rides along, as the size survey's."""
    workbench.require_revision("edit", body.revision)
    stage, edits = workbench.edit, body.edits()
    found = strays.find(stage, edits, body.knobs, body.indices, body.keep)
    image = None
    if body.preview is not None:
        png = strays.cleaned_png(stage, edits, body.knobs, body.preview, body.keep)
        image = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
    return {**found, "image": image}


class KeepWorkBody(BaseModel):
    """The hand work on the frames that changed since it was last kept; null takes a frame's away."""

    frames: dict[int, FrameEditsBody | None] = {}
    # The set's layer layout ({layers: [{id, kind, name, visible, opacity}], active}), kept when sent.
    layout: dict | None = None
    revision: str | None = None


@router.get("/edit/work.json")
def work(
    v: str | None = Query(default=None), workbench: Workbench = Depends(get_workbench)
) -> dict[str, object]:
    """The hand work kept for the set, for the page to pick up where it left off."""
    workbench.require_revision("edit", v)
    return workbench.edit.work()


@router.post("/edit/work")
def keep_work(body: KeepWorkBody, workbench: Workbench = Depends(get_workbench)) -> dict:
    # Sent a moment after every change, so a reload or a restart loses none of it.
    workbench.require_revision("edit", body.revision)
    return workbench.edit.keep_work(
        {index: None if spec is None else spec.spec() for index, spec in body.frames.items()},
        body.layout,
    )


@router.post("/edit/save")
def save(
    body: EditSaveBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    workbench.require_revision("edit", body.revision)
    return flow.edit(
        workbench, body.edits(), body.size, body.anchors, made=body.made, replace=body.replace
    )


class RemoveFramesBody(BaseModel):
    """Edit's frames to take out of the set, by index; the page's anchors (by index, as a save
    sends them; none for what an earlier save left), its revision, and whether the version made
    replaces the current."""

    indices: list[int] = Field(min_length=1)
    anchors: dict[str, object] | None = None
    revision: str | None = None
    replace: bool = False


@router.post("/edit/remove", response_model=None)
def remove_frames(
    body: RemoveFramesBody,
    workbench: Workbench = Depends(get_workbench),
    flow: SaveFlow = Depends(get_save_flow),
) -> FramesRemoved:
    """The set's next version without those frames; the hand work and anchors of the rest go
    along, by name. Refused for a frame the set has not and for every frame."""
    workbench.require_revision("edit", body.revision)
    return flow.remove_frames(workbench, body.indices, body.anchors, replace=body.replace)
