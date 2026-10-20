"""The project's render line: what is running and waiting, and the controls over it.

``POST /renders`` puts a render in line and answers at once; the page then watches
``GET /renders`` (the line) and ``GET /progress/{id}`` (the running render's images, under
the render's own id). The line can be paused and resumed, a render stopped after its image
or at once, and one prompt of the running render held, let go or stopped.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ...services.catalog_service import CatalogService
from ...services.character_use import resolved_body
from ...services.comfy_service import ComfyService
from ...services.gallery_service import GalleryService
from ...services.progress import ProgressBoard
from ...services.render_queue import KINDS
from ...studio import Studio
from ..deps import get_catalog, get_comfy, get_gallery, get_progress_board, get_studio

router = APIRouter()


class RenderBody(BaseModel):
    kind: Literal[KINDS]  # type: ignore[valid-type]
    body: dict
    label: str = Field("rendering", max_length=80)
    # The page's own id for it, so it can follow the render before the answer arrives.
    id: str | None = Field(None, min_length=1, max_length=80)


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
        raise HTTPException(status_code=404, detail=f"no render {id} in this project") from None


@router.get("/renders")
def renders(studio: Studio = Depends(get_studio), board: ProgressBoard = Depends(get_progress_board)) -> dict:
    """Every render running, waiting, interrupted or lately ended, oldest first."""
    return _line(studio, board)


@router.post("/renders")
def submit(body: RenderBody, studio: Studio = Depends(get_studio),
           comfy: ComfyService = Depends(get_comfy), catalog: CatalogService = Depends(get_catalog),
           gallery: GalleryService = Depends(get_gallery)) -> dict:
    """Put a render at the end of the line; refused now if it could not run (ComfyUI not answering
    among those reasons). A queue render for a catalog character (``use_character``) is turned into
    the plain words and pictures it keeps, here, so what waits in line does not depend on the catalog."""
    comfy.require_reachable()
    render = body.body
    if body.kind == "queue":
        render = resolved_body(render, studio=studio, comfy=comfy, catalog=catalog, gallery=gallery)
    return {"render": studio.renders.submit(body.kind, render, body.label, entry_id=body.id)}


@router.get("/renders/{id}")
def render(id: str, studio: Studio = Depends(get_studio)) -> dict:
    return {"render": _entry(studio, id)}


@router.delete("/renders/{id}")
def remove(id: str, studio: Studio = Depends(get_studio), board: ProgressBoard = Depends(get_progress_board)) -> dict:
    """Take a waiting render off the line, or forget an ended one."""
    _entry(studio, id)
    studio.renders.remove(id)
    return _line(studio, board)


@router.post("/renders/pause")
def pause(studio: Studio = Depends(get_studio), board: ProgressBoard = Depends(get_progress_board)) -> dict:
    """Hold the line: nothing new starts, and the running render holds after its image."""
    studio.renders.pause()
    return _line(studio, board)


@router.post("/renders/resume")
def resume(studio: Studio = Depends(get_studio), board: ProgressBoard = Depends(get_progress_board)) -> dict:
    """Let the line go on; a render a restart interrupted goes first, with what it had left."""
    studio.renders.resume()
    return _line(studio, board)


@router.post("/renders/stop")
def stop(body: StopBody, studio: Studio = Depends(get_studio),
         board: ProgressBoard = Depends(get_progress_board)) -> dict:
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
    act = {"hold": board.hold_prompt, "release": board.release_prompt, "stop": board.stop_prompt}[action]
    act(id, prompt_index)
    return board.get(id)
