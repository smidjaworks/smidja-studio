"""The open game's vector drawings (``vectors.py``): stored by their content, read by their ref.

The page stores a drawing's strokes here before it saves the board that names them, and loads
them by ref when it opens one. A vector never changes, so a read may be cached for good.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ....studio import Studio
from ....web.deps import get_studio

router = APIRouter(prefix="/vectors")


class VectorBody(BaseModel):
    """A drawing: the box its points are in and its strokes. What cannot be kept is left out."""

    vw: float
    vh: float
    strokes: list[dict] = Field(max_length=500)


@router.post("")
def store_vector(body: VectorBody, studio: Studio = Depends(get_studio)) -> dict:
    """{ref}: the same drawing answers the same ref and is written once."""
    return {"ref": studio.vectors.put(body.model_dump())}


@router.get("/{ref}")
def read_vector(ref: str, studio: Studio = Depends(get_studio)) -> JSONResponse:
    return JSONResponse(
        studio.vectors.get(ref), headers={"Cache-Control": "private, max-age=31536000, immutable"}
    )
