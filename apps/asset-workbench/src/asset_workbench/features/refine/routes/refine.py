"""The refine loops of the active project, which run on the server (``features/refine/refine_runner.py``).

The page watches them (``GET /refine``) and asks: run a round or several, stop, resume a round
a stopped server cut off, discard it, and ask the writer again. A loop keeps running when the
page reloads or another project is opened; it is the active project's loops that are listed.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ....services.comfy_service import SEED_LIMIT
from ....services.progress import ProgressBoard
from ....studio import Studio
from ....web.deps import get_progress_board, get_refine_steps, get_studio
from ....web.wire import Upload
from ...make.render_asks import dropped_picture
from ..refine_steps import RefineSteps

router = APIRouter()


class Form(BaseModel):
    """The refine panel's fields as they were when the round was asked for."""

    target: str = Field("", max_length=2000)
    keep: list[str] = Field(default_factory=list, max_length=20)
    per: int = Field(2, ge=1, le=4)
    same_seed: bool = True
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)
    workflow: str | None = None
    picture: dict | None = None


class Settings(BaseModel):
    """What one round is run with: the words to try, and how."""

    prompt: str = Field(min_length=1, max_length=4000)
    target: str = Field("", max_length=2000)
    keep: list[str] = Field(default_factory=list, max_length=20)
    per: int = Field(2, ge=1, le=4)
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)
    workflow: str | None = None
    rules: str = Field("", max_length=2000)
    # The picture to match: {kind: render|library|reference|upload, id, name, data (an upload's)}.
    # An upload is kept in the project as the round is asked (``_kept_picture``).
    picture: dict | None = None


class RunBody(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    slot: int = Field(ge=0)
    # What the row kept from earlier rounds (prompts_stage.clean_refine's shape), for a loop the
    # server does not have yet.
    record: dict | None = None
    form: Form
    settings: Settings
    rounds: int = Field(1, ge=1, le=5)


class IdBody(BaseModel):
    id: str


class ImproveBody(BaseModel):
    id: str
    n: int = Field(ge=1)
    target: str = Field("", max_length=2000)
    keep: list[str] = Field(default_factory=list, max_length=20)
    rules: str = Field("", max_length=2000)


def _kept_picture(
    project: Path, picture: dict[str, object] | None
) -> tuple[dict[str, object] | None, dict[str, object] | None]:
    """The picture to match as a round's settings and as the panel's form carry it. A dropped
    file is checked and copied into ``references/`` here, and named by its copy from then on: its
    bytes go into no loop, run or answer, and another file is another picture."""
    if picture is None or picture.get("kind") != "upload":
        return picture, picture
    upload = Upload(
        name=str(picture.get("name") or "picture.png")[:200], data=str(picture.get("data") or "")
    )
    file = dropped_picture(project, upload)
    return (
        {"kind": "reference", "id": Path(file).name, "name": upload.name},
        {"file": file, "name": upload.name},
    )


@router.get("/refine")
def loops(studio: Studio = Depends(get_studio)) -> dict:
    return {"sessions": studio.refine.list()}


@router.post("/refine/run")
def run(
    body: RunBody,
    studio: Studio = Depends(get_studio),
    steps: RefineSteps = Depends(get_refine_steps),
) -> dict:
    matched, _ = _kept_picture(studio.folder, body.settings.picture)
    _, shown = _kept_picture(studio.folder, body.form.picture)
    return studio.refine.run(
        steps,
        studio,
        label=body.label,
        slot=body.slot,
        record=body.record,
        form={**body.form.model_dump(), "picture": shown},
        settings={**body.settings.model_dump(), "picture": matched},
        rounds=body.rounds,
    )


@router.post("/refine/stop")
def stop(
    body: IdBody,
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
) -> dict:
    return studio.refine.stop(body.id, board)


@router.post("/refine/resume")
def resume(
    body: IdBody,
    studio: Studio = Depends(get_studio),
    steps: RefineSteps = Depends(get_refine_steps),
) -> dict:
    return studio.refine.resume(steps, studio, body.id)


@router.post("/refine/discard")
def discard(body: IdBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.refine.discard(body.id)


@router.post("/refine/improve-again")
def improve_again(
    body: ImproveBody,
    studio: Studio = Depends(get_studio),
    steps: RefineSteps = Depends(get_refine_steps),
) -> dict:
    return studio.refine.improve_again(
        steps, body.id, n=body.n, target=body.target, keep=body.keep, rules=body.rules
    )
