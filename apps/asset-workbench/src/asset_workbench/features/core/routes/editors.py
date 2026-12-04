"""Other programs an image can be opened in: what was found, and starting one on a copy.

An image is named by what the page already knows it by (a render's id, a library entry's
id, a pick frame's position), never by path, so there is no route from a request to an
arbitrary file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, model_validator

from sprite_workbench.web.errors import Missing

from ....services.gallery_service import GalleryService
from ....web.deps import get_bench, get_editors, get_gallery, get_studio
from ..editors import EditorService

router = APIRouter()


class PathBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A null goes back to the program found at startup.
    path: str | None


class ShownBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shown: bool


class ImageBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["render", "library", "pick"]
    # A render's or library entry's id; a pick frame is addressed by its position.
    id: str | None = None
    index: int | None = None

    @model_validator(mode="after")
    def _says_which_image(self) -> ImageBody:
        if self.kind == "pick":
            if self.index is None:
                raise ValueError("a pick frame needs its index")
        elif not self.id:
            raise ValueError(f"a {self.kind} needs its id")
        return self


class OpenBody(ImageBody):
    editor: str


def _payload(editors: EditorService) -> dict:
    return {"editors": editors.listing(), **editors.settings()}


@router.get("/editors.json")
def read(editors: EditorService = Depends(get_editors)) -> dict:
    return _payload(editors)


@router.post("/editors/{editor_id}/scan")
def scan_one(editor_id: str, editors: EditorService = Depends(get_editors)) -> dict:
    editors.scan_one(editor_id)
    return _payload(editors)


@router.post("/editors/{editor_id}/path")
def set_path(editor_id: str, body: PathBody, editors: EditorService = Depends(get_editors)) -> dict:
    editors.set_path(editor_id, body.path)
    return _payload(editors)


@router.post("/editors/{editor_id}/shown")
def set_shown(
    editor_id: str, body: ShownBody, editors: EditorService = Depends(get_editors)
) -> dict:
    editors.set_shown(editor_id, body.shown)
    return _payload(editors)


@router.post("/editors/open")
def open_in(
    body: OpenBody,
    request: Request,
    editors: EditorService = Depends(get_editors),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    return editors.open(body.editor, _file(body, request, gallery))


@router.post("/editors/reveal")
def reveal(
    body: ImageBody,
    request: Request,
    editors: EditorService = Depends(get_editors),
    gallery: GalleryService = Depends(get_gallery),
) -> dict[str, str]:
    """Shows the image's own file in the file manager (the desktop window's *show in Explorer*)."""
    shown = editors.reveal(_file(body, request, gallery))
    return {"file": shown["file"], "folder": shown["folder"]}


def _file(body: ImageBody, request: Request, gallery: GalleryService) -> Path:
    """The file the page means. A missing one is a 404, as it is for the image routes.

    The project and frame set are asked for only when the image lives in one, so a library
    image opens with no project open.
    """
    if body.kind == "library":
        entry = gallery.require(body.id or "")
        return Path(entry["file"])
    if body.kind == "render":
        return Path(get_studio(request).generate.image(body.id or "")["file"])
    stats = get_bench(request).pick.stats
    index = body.index or 0
    if not 0 <= index < len(stats):
        raise Missing("frame.missing", "no frame {index}", index=index)
    return Path(stats[index].path)
