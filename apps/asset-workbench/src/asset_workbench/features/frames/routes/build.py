"""The build half: frame sets made from renders, and the stages that read them.

``/build/frames/*`` is asset-workbench's own (listing, building and opening a
set). Everything else under ``/build`` -- ``/build/pick/*``, ``/build/edit/*``,
``/build/pack/*`` and ``/build/animate/*`` -- is sprite-workbench's own router,
mounted here whole under the prefix, answering for the active project's active
frame set (see ``app.create_app`` for how its dependencies are pointed here).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, TypedDict

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator, model_validator

from sprite_workbench.compose import ComposeStage
from sprite_workbench.web.errors import Conflict, Invalid
from sprite_workbench.web.routes.compose import get_composing
from workbench_events import Likeness
from workbench_fs import current

from .... import model_prompts
from ....services.comfy_service import ComfyService
from ....services.describe_service import DescribeService, describe_pipeline
from ....services.gallery_service import GalleryService
from ....services.llm_service import LlmService
from ....services.progress import ProgressBoard
from ....services.registry import Registry
from ....services.settings_service import SettingsService
from ....studio import Stopped, Studio
from ....web.deps import (
    get_comfy,
    get_describe,
    get_gallery,
    get_llm,
    get_progress_board,
    get_registry,
    get_settings,
    get_studio,
    progress_id,
)
from ....web.wire import RenameSetBody
from ...catalog.catalog_links import game_set_users, known_project
from ...gallery.likeness_service import (
    MAX_FRAMES,
    MIN_FRAMES,
    compare,
    describe_each,
    describer,
)
from .. import recipe_steps as _recipe_steps  # noqa: F401 -- registers the build steps
from .. import set_fold, set_rename

router = APIRouter(prefix="/build")

# The frames one edit render takes (``render_jobs.EditBody.frames``).
MAX_REDRAWN = 64


class BuildBody(BaseModel):
    render_ids: list[str]
    name: str
    order: str = "given"
    mode: str = "new"
    # The set these renders are edits of (this set ▾ › edit with a pipeline…), named as the new set's source.
    from_set: str | None = Field(None, min_length=1, max_length=200)

    @field_validator("render_ids")
    @classmethod
    def _something_must_be_chosen(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("pick at least one image to build from")
        return value


class ImportBody(BaseModel):
    source: str
    path: str = ""
    name: str
    mode: str = "new"
    start: float | None = None
    end: float | None = None
    max_frames: int | None = None
    # A rendered clip to decode, in place of a path (video only).
    render_id: str | None = None

    @field_validator("source")
    @classmethod
    def _a_known_source(cls, value: str) -> str:
        if value not in ("folder", "video"):
            raise ValueError("source must be 'folder' or 'video'")
        return value

    @model_validator(mode="after")
    def _a_path_or_a_clip(self) -> ImportBody:
        if self.render_id and self.source != "video":
            raise ValueError("render_id names a clip; use it with source 'video'")
        if not self.path and not self.render_id:
            raise ValueError("path is required")
        return self


class OpenBody(BaseModel):
    name: str


class MirrorBody(BaseModel):
    name: str
    flip: str = "horizontal"
    mode: str = "new"
    # The set to mirror; absent mirrors the open one.
    source: str | None = None


class DuplicateBody(BaseModel):
    name: str
    # The set to copy; absent copies the open one.
    source: str | None = None
    # "new", "add" or "replace", for a name already taken; the studio checks it.
    mode: str = "new"
    # The frames of the set's current version (its picks, its cutouts); false, those it was first
    # made with.
    current: bool = True


class DeriveBody(BaseModel):
    # "edit" (the hand work alone), "remove-background", "resize", "normalise", "crop", "clean",
    # "recolour", "redraw", "place", "warp" or "sequence"; the studio checks it.
    op: str
    # The edit page's hand work per frame, as /build/edit/save takes it.
    frames: dict[int, dict] | None = None
    # remove-background: the key's knobs, and the frames it keys, a crop cuts or a clean
    # looks at (all when absent).
    knobs: dict | None = None
    indices: list[int] | None = None
    # resize: the size, as /build/edit/save takes it.
    size: dict | None = None
    # normalise: the character height and how to place it (target, anchor, flag, resample,
    # grow, force, keep), as /build/edit/size takes it.
    normalise: dict | None = None
    # crop: the box and what the frames become (box, after, resample, find, room).
    crop: dict[str, object] | None = None
    # clean: what to look for and the finds kept, by frame, as /build/edit/strays takes them.
    clean: dict[str, object] | None = None
    # recolour: a look, as {name, groups, table} (see /build/recolour/looks).
    recolour: dict | None = None
    # redraw: the render that takes each frame's place, by frame.
    redraw: dict[int, str] | None = Field(None, max_length=MAX_REDRAWN)
    # place: the box's size and where it is in each frame, as {size: [w, h], at: [[x, y], ...]}.
    place: dict[str, object] | None = None
    # warp: where the frames go, as {floor: [3, 2], tile: [120, 60]}, {wall, wide, tile}, {corners}
    # or {from, to}.
    warp: dict[str, object] | None = None
    # sequence: the frames in the order they play, as {frames: "8,10,13,10"}.
    sequence: dict[str, object] | None = None
    # The edit stage's revision the page opened with; other frames are refused (409).
    revision: str | None = None
    # Where the frames go: "version", the set's next (the default; A1), or "set", a new set made
    # from it. A recolour is always a new set.
    into: str | None = None
    # A new set's name; <set>-<suffix> when absent.
    name: str | None = None
    # A version that replaces the current: the one current before it is forgotten after, unless
    # something keeps it (the answer's `replaced`).
    replace: bool = False


class ShownBody(BaseModel):
    # Which frames, from 0, in the order the answer gives them.
    indices: list[int] = Field(min_length=1, max_length=MAX_REDRAWN)
    # The edit stage's revision the page opened with; other frames are refused (409).
    revision: str | None = None


class FoldBody(BaseModel):
    # "fold": into the set it was made from as its next version; "keep": a set of its own.
    answer: str


class LikenessBody(BaseModel):
    # Frames of the open set by their number on the pick page; absent checks them all.
    indices: list[int] | None = None
    # A describe pipeline's ref to use instead of the saved one.
    workflow: str | None = None


@router.get("/state.json")
def state(
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """What the build stages' pages are mounted with.

    ``stages`` is sprite-workbench's own workbench state for the open frame
    set (each stage's input folder and count, which is what its page takes as
    ``stage``) and the set's versions; without an open set they are null, and the page shows
    the way in.
    """
    held = {"sets": studio.sets(), "active": studio.active_set, "sheet": studio.active_sheet}
    if studio.active_set is None:
        return {**held, "stages": None, "input": None, "versions": None}
    # The first look at a set measures every frame, which is the long wait on a
    # big one; later looks find the bench held and report nothing.
    total = studio.unmeasured_frames()
    with board.job(watch, "measuring frames", total=total) as job:
        workbench = studio.bench(
            on_progress=lambda scanned, _runs: job.counts(scanned, total)
        ).state()
    return {
        **held,
        "stages": workbench["stages"],
        "input": workbench["input"],
        "versions": workbench["versions"],
    }


@router.get("/frames/sets")
def sets(studio: Studio = Depends(get_studio)) -> dict:
    return {"sets": studio.sets(), "active": studio.active_set}


@router.get("/frames/newer")
def newer(
    studio: Studio = Depends(get_studio), library: GalleryService = Depends(get_gallery)
) -> dict:
    """The kept renders the open set does not have, for the set bar's "add them" chip."""
    ids = studio.renders_not_in_set(library.kept_renders(studio.folder))
    return {"set": studio.active_set, "ids": ids, "count": len(ids)}


@router.post("/frames/build")
def build(body: BuildBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.build(
        body.render_ids, body.name, order=body.order, mode=body.mode, from_set=body.from_set
    )


@router.post("/frames/import")
def import_frames(
    body: ImportBody,
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """A frame set from a folder of images or a video, no renders needed.

    A video is watchable (``X-Progress-Id``) and can be stopped; a stop answers
    ``{"cancelled": true}`` and adds nothing. ``render_id`` decodes a rendered clip
    of this project instead of a file on disk.
    """
    if body.source == "folder":
        return studio.import_folder(str(current().typed(body.path)), body.name, mode=body.mode)
    with board.job(watch, "decoding video", total=body.max_frames) as job:
        # Keyword args of import_video, each of its own type.
        decode: dict[str, Any] = dict(  # pyright: ignore[reportExplicitAny] -- see above
            mode=body.mode,
            start=body.start,
            end=body.end,
            max_frames=body.max_frames,
            on_progress=lambda kept: job.counts(kept, body.max_frames),
            should_stop=job.should_stop,
        )
        try:
            if body.render_id:
                return studio.import_render(body.render_id, body.name, **decode)
            return studio.import_video(str(current().typed(body.path)), body.name, **decode)
        except Stopped:
            return {"cancelled": True}


@router.post("/frames/mirror")
def mirror(body: MirrorBody, studio: Studio = Depends(get_studio)) -> dict:
    """A flipped copy of a frame set's current version, made and opened."""
    return studio.mirror(body.name, flip=body.flip, mode=body.mode, source=body.source)


class LayeredSetBody(BaseModel):
    name: str
    # The compose stage's revision the page shows; another set's layers are refused (409).
    revision: str | None = None


@router.post("/layers/make-set")
def layered_set(
    body: LayeredSetBody,
    studio: Studio = Depends(get_studio),
    stage: ComposeStage = Depends(get_composing),
) -> dict:
    """The open set with its layers drawn on, as a new set, made and opened."""
    source = stage.name
    studio.bench(source).require_revision("compose", body.revision)
    return studio.layered_set(body.name, stage.drawn_frames(), source)


@router.post("/frames/duplicate")
def duplicate(body: DuplicateBody, studio: Studio = Depends(get_studio)) -> dict:
    """An unchanged copy of a frame set's current version, made and opened."""
    return studio.duplicate(body.name, source=body.source, mode=body.mode, current=body.current)


@router.get("/frames/footprint")
def footprint(
    name: str, studio: Studio = Depends(get_studio), registry: Registry = Depends(get_registry)
) -> dict:
    """What removing the set would delete: its frames and what the stages built from them, and
    the catalog entries that link to it."""
    return {**studio.footprint(name), "used_by": game_set_users(registry, name)}


@router.delete("/frames/sets/{name}")
def remove_set(name: str, studio: Studio = Depends(get_studio)) -> dict:
    """Delete a frame set and its picks, cutouts, sheet and animation; the newest set left opens."""
    result = studio.remove_set(name)
    return {**result, "sets": studio.sets()}


@router.post("/frames/sets/{name}/rename")
def rename_set(
    name: str,
    body: RenameSetBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
) -> dict:
    """Give a frame set of the open game a new name; its picks, cutouts, sheet, animations,
    catalog links and history follow it, and so does the open set."""
    result = set_rename.rename_in(
        registry, known_project(registry, str(studio.folder)), name, body.to
    )
    return {**result, "sets": studio.sets(), "active": studio.active_set}


@router.post("/frames/derive")
def derive(body: DeriveBody, studio: Studio = Depends(get_studio)) -> dict:
    """The open set with its background removed, resized, normalised, cropped, cleaned, redrawn, each
    frame placed, laid in a room or its frames put in an order, its next version (or a new set made from it, opened)."""
    return studio.derive(
        body.op,
        frames=body.frames,
        key=body.knobs,
        indices=body.indices,
        size=body.size,
        normalise=body.normalise,
        crop=body.crop,
        clean=body.clean,
        recolour=body.recolour,
        redraw=body.redraw,
        place=body.place,
        warp=body.warp,
        sequence=body.sequence,
        revision=body.revision,
        into=body.into,
        name=body.name,
        replace=body.replace,
    )


@router.post("/frames/shown")
def shown(body: ShownBody, studio: Studio = Depends(get_studio)) -> dict[str, object]:
    """The open set's frames as edit shows them, kept as source pictures for a redraw to send."""
    return studio.shown_frames(body.indices, body.revision)


@router.get("/frames/sets/{name}/fold", response_model=None)
def left_by_fold(name: str, studio: Studio = Depends(get_studio)) -> set_fold.LeftBehind:
    """What folding the set would remove with it because it cannot come along: hand work not
    saved, a scene when the set it folds into has one. All 0: nothing is lost."""
    return set_fold.left_behind(studio, name)


@router.post("/frames/sets/{name}/fold")
def fold_set(name: str, body: FoldBody, studio: Studio = Depends(get_studio)) -> dict[str, object]:
    """A set made the old way (a background removed, a resize, a normalise as a set of its own)
    folded into the set it was made from as its next versions, or kept as it is and not offered
    again (A1). The answer is what the fold did (null when kept), the sets and the open one."""
    done = set_fold.answered(studio, name, body.answer)
    return {"folded": done, "sets": studio.sets(), "active": studio.active_set}


@router.post("/frames/open")
def open_set(body: OpenBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.open_set(body.name)
    return {"sets": studio.sets(), "active": studio.active_set}


@router.post("/frames/close")
def close_set(studio: Studio = Depends(get_studio)) -> dict[str, object]:
    """No set open: the frame places' last tab was closed. Nothing on disk changes."""
    studio.close_set()
    return {"sets": studio.sets(), "active": studio.active_set}


class NewSheetBody(BaseModel):
    name: str
    set: str


def _sheets_answer(studio: Studio) -> dict:
    return {"sheets": studio.sheets(), "sheet": studio.active_sheet, "active": studio.active_set}


@router.get("/sheets")
def list_sheets(studio: Studio = Depends(get_studio)) -> dict:
    """The game's sheets by name, each with the set it is packed from, and the one open."""
    return _sheets_answer(studio)


@router.post("/sheets/open")
def open_sheet(body: OpenBody, studio: Studio = Depends(get_studio)) -> dict:
    """Open a sheet: its set, packing under the sheet's name."""
    studio.open_sheet(body.name)
    return _sheets_answer(studio)


@router.post("/sheets/new")
def new_sheet(body: NewSheetBody, studio: Studio = Depends(get_studio)) -> dict:
    """Start a sheet of its own name packed from a set, and open it."""
    studio.new_sheet(body.name, body.set)
    return _sheets_answer(studio)


@router.post("/likeness")
def likeness(
    body: LikenessBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    describe: DescribeService = Depends(get_describe),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Which frames of the open set do not look like the same character as the rest.

    Each frame is described by the describe pipeline, then the writer's model compares the
    descriptions. Watchable and stoppable between frames; a stop answers ``{"cancelled": true}``.
    """
    # The check takes minutes, and another set may be opened meanwhile: this one is checked and
    # named in the log to the end.
    name = studio.active_set
    if name is None:
        raise Conflict("frameset.none_open", "no frame set is open")
    pick = studio.bench(name).pick
    listed = pick.payload()["frames"]
    indices = frames_to_check(body.indices, len(listed))
    chosen, graph = describe_pipeline(comfy, settings, studio, body.workflow)
    completer = llm.completer(use="frames.likeness")

    with board.job(watch, "checking likeness", total=len(indices)) as job:
        # A frame's file changes as it is edited, so frames are described afresh each time.
        pictures = [(None, lambda i=index: pick.frame_bytes(i)) for index in indices]
        described = describe_each(
            describe,
            describer(studio, comfy, board, watch, job, pipeline=chosen["ref"]),
            graph,
            pictures,
            job,
            "frame",
            prompts=model_prompts.render,
        )
        if described is None:
            return {"cancelled": True}
        job.phase("comparing the frames")
        with llm.explaining():
            verdict = compare(completer, described, prompts=model_prompts.render)
    odd = odd_frames(verdict, indices, listed)
    studio.events.record(
        Likeness(set=name, checked=len(indices), odd=len(odd), workflow=chosen["ref"])
    )
    return {"checked": indices, "odd": odd, "agree": verdict["agree"], "workflow": chosen["ref"]}


def frames_to_check(asked: list[int] | None, count: int) -> list[int]:
    """The frames a likeness check reads: those asked for, or all; refused when one is not in
    the set or there are too few or too many to compare."""
    indices = sorted(set(asked)) if asked else list(range(count))
    if any(not 0 <= i < count for i in indices):
        raise Invalid("frameset.frame_outside", "a frame asked for is not in the set")
    if not MIN_FRAMES <= len(indices) <= MAX_FRAMES:
        raise Invalid(
            "likeness.frame_count",
            "check between {low} and {high} frames at a time; pick the ones to check first",
            low=MIN_FRAMES,
            high=MAX_FRAMES,
        )
    return indices


class OddFrame(TypedDict):
    """One frame the model's verdict names as odd: its place among those checked, and why."""

    frame: int
    reason: str


def odd_frames(
    verdict: Mapping[str, list[OddFrame]],
    indices: list[int],
    listed: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """The verdict's odd ones out, named by their frame on the pick page rather than their
    place among the frames checked."""
    return [
        {
            "index": indices[o["frame"]],
            "name": listed[indices[o["frame"]]]["name"],
            "reason": o["reason"],
        }
        for o in verdict["odd"]
    ]
