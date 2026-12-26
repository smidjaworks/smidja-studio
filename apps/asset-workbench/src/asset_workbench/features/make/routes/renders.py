"""The project's render line: what is running and waiting, and the controls over it.

``POST /renders`` puts a render in line and answers at once; the page then watches
``GET /renders`` (the line) and ``GET /progress/{id}`` (the running render's images, under
the render's own id). The line can be paused and resumed, a render stopped after its image
or at once, and one prompt of the running render held, let go or stopped.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from sprite_workbench.web.errors import Invalid, Missing

from .... import model_prompts
from ....services.comfy_service import ComfyService
from ....services.gallery_service import GalleryService
from ....services.progress import ProgressBoard
from ....studio import Studio
from ....web.deps import get_catalog, get_comfy, get_gallery, get_progress_board, get_studio
from ...catalog.catalog_service import CatalogService
from ..character_use import resolved_body
from ..flows import render_host
from ..render_queue import KINDS, MAX_WAITING
from ..sweep import SweepAxis, cells

router = APIRouter()


class RenderBody(BaseModel):
    kind: Literal[KINDS]  # type: ignore[valid-type]
    body: dict
    label: str = Field("rendering", max_length=80)
    # The page's own id for it, so it can follow the render before the answer arrives.
    id: str | None = Field(None, min_length=1, max_length=80)
    # A saved ComfyUI host (its id) to render on instead of the one its pipeline runs on.
    host: str | None = Field(None, min_length=1, max_length=80)


class SweepBody(BaseModel):
    # A queue body, as POST /renders takes it, to run once per combination of the axes' values.
    body: dict
    axes: list[SweepAxis] = Field(min_length=1, max_length=2)
    # As a render's: a saved ComfyUI host for every one of them.
    host: str | None = Field(None, min_length=1, max_length=80)


class StopBody(BaseModel):
    # At once (ComfyUI interrupted) or once the image it is on is done.
    now: bool = True
    # The whole line too, not only the render running.
    clear: bool = True


class StopOneBody(BaseModel):
    now: bool = True


def _line(studio: Studio, board: ProgressBoard) -> dict:
    """The line, with the running render's own progress beside it."""
    line = studio.renders.state()
    line["progress"] = board.get(line["running"]) if line["running"] else None
    return line


def _entry(studio: Studio, id: str) -> dict:
    try:
        return studio.renders.get(id)
    except KeyError:
        raise Missing("render.missing", "no render {id} in this project", id=id) from None


@router.get("/renders")
def renders(
    studio: Studio = Depends(get_studio), board: ProgressBoard = Depends(get_progress_board)
) -> dict:
    """Every render running, waiting, interrupted or lately ended, oldest first."""
    return _line(studio, board)


@router.post("/renders")
def submit(
    body: RenderBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    catalog: CatalogService = Depends(get_catalog),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Put a render at the end of the line; refused now if it could not run (ComfyUI not answering
    among those reasons). A queue render for a catalog character (``use_character``) is turned into
    the plain words and pictures it keeps, here, so what waits in line does not depend on the catalog."""
    filed = render_host(studio, comfy, body.kind, body.body, body.host)
    render = body.body
    if body.kind == "queue":
        render = resolved_body(
            render,
            studio=studio,
            comfy=comfy,
            catalog=catalog,
            gallery=gallery,
            prompts=model_prompts.render,
        )
    entry = studio.renders.submit(body.kind, render, body.label, entry_id=body.id, filed=filed)
    return {"render": entry}


@router.post("/renders/sweep")
def submit_sweep(
    body: SweepBody,
    studio: Studio = Depends(get_studio),
    comfy: ComfyService = Depends(get_comfy),
    catalog: CatalogService = Depends(get_catalog),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Put one render per combination of the axes' values in line (see features/make/sweep.py); answers
    at once with the entries, which the page follows as it follows any render."""
    filed = render_host(studio, comfy, "queue", body.body, body.host)
    queue = resolved_body(
        body.body,
        studio=studio,
        comfy=comfy,
        catalog=catalog,
        gallery=gallery,
        prompts=model_prompts.render,
    )
    made = cells(queue, body.axes)
    waiting = sum(e["state"] == "waiting" for e in studio.renders.state()["entries"])
    if waiting + len(made) > MAX_WAITING:
        raise Invalid(
            "line.sweep_too_big",
            "at most {max} renders can wait; this sweep would make {count}",
            max=MAX_WAITING,
            count=len(made),
        )
    # The first one that cannot run is refused before any is in line, since they differ only in values.
    entries = [studio.renders.submit("queue", one, label, filed=filed) for one, label in made]
    return {"renders": entries, "sweep": made[0][0]["sweep"]["id"]}


@router.get("/renders/{id}")
def render(id: str, studio: Studio = Depends(get_studio)) -> dict:
    return {"render": _entry(studio, id)}


@router.delete("/renders/{id}")
def remove(
    id: str,
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
) -> dict:
    """Take a waiting render off the line, or forget an ended one."""
    _entry(studio, id)
    studio.renders.remove(id)
    return _line(studio, board)


@router.post("/renders/pause")
def pause(
    studio: Studio = Depends(get_studio), board: ProgressBoard = Depends(get_progress_board)
) -> dict:
    """Hold the line: nothing new starts, and the running render holds after its image."""
    studio.renders.pause()
    return _line(studio, board)


@router.post("/renders/resume")
def resume(
    studio: Studio = Depends(get_studio), board: ProgressBoard = Depends(get_progress_board)
) -> dict:
    """Let the line go on; a render a restart interrupted goes first, with what it had left."""
    studio.renders.resume()
    return _line(studio, board)


@router.post("/renders/stop")
def stop(
    body: StopBody,
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
) -> dict:
    """Stop the running render and, with ``clear``, everything waiting behind it."""
    studio.renders.stop(now=body.now, clear=body.clear)
    return _line(studio, board)


@router.post("/renders/{id}/stop")
def stop_one(id: str, body: StopOneBody, studio: Studio = Depends(get_studio)) -> dict:
    _entry(studio, id)
    return {"render": studio.renders.stop_entry(id, now=body.now)}


@router.post("/renders/{id}/prompts/{prompt_index}/{action}")
def prompt_control(
    id: str,
    prompt_index: int,
    action: Literal["hold", "release", "stop"],
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
) -> dict:
    """Hold one prompt of the running render (the others go on), let it go again, or stop it."""
    _entry(studio, id)
    studio.renders.running_entry(id)
    act = {"hold": board.hold_prompt, "release": board.release_prompt, "stop": board.stop_prompt}[
        action
    ]
    act(id, prompt_index)
    return board.get(id)
