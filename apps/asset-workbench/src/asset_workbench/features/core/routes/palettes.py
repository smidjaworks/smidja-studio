"""Saved palettes, kept for every game: listed, saved, renamed, removed, imported.

Generate's palette fold picks one or saves the colours it shows, the colour box lists them, the
board's swatches save into them, and an extract-palette file is imported as one (checked as a
JSON file by ``uploads.PALETTE_FILES``, ADR 0002). The store is ``services/saved_palettes.py``.
"""

from __future__ import annotations

from typing import TypedDict

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from sprite_workbench.web.errors import Invalid, Refusal
from workbench_files import Reason, Refused

from .... import uploads
from ....services.saved_palettes import (
    MAX_COLOUR_NAME,
    MAX_COLOURS,
    MAX_MADE_FROM,
    MAX_NAME,
    ColourIn,
    SavedPalette,
    SavedPalettes,
)
from ....web.deps import get_saved_palettes
from ....web.wire import IdBody, Upload, base64_length

router = APIRouter()


class ColourBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hex: str = Field(max_length=16)
    name: str | None = Field(None, max_length=MAX_COLOUR_NAME * 2)


class SaveBody(BaseModel):
    """A new palette, or with ``id`` one written over."""

    model_config = ConfigDict(extra="forbid")

    id: str | None = Field(None, max_length=32)
    name: str = Field(max_length=MAX_NAME * 2)
    colours: list[ColourBody] = Field(max_length=MAX_COLOURS * 2)
    made_from: str | None = Field(None, max_length=MAX_MADE_FROM * 2)


class RenameBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(max_length=32)
    name: str = Field(max_length=MAX_NAME * 2)


class ImportBody(Upload):
    data: str = Field(max_length=base64_length(uploads.JSON.max_bytes or 0))


class PalettesAnswer(TypedDict):
    palettes: list[SavedPalette]


class RemovedAnswer(TypedDict):
    removed: str


@router.get("/palettes.json", response_model=None)
def listed(store: SavedPalettes = Depends(get_saved_palettes)) -> PalettesAnswer:
    """Every saved palette, by name."""
    return {"palettes": store.palettes()}


@router.post("/palettes/save", response_model=None)
def save(body: SaveBody, store: SavedPalettes = Depends(get_saved_palettes)) -> SavedPalette:
    colours: list[ColourIn] = [{"hex": c.hex, "name": c.name} for c in body.colours]
    return store.save(body.name, colours, palette_id=body.id, made_from=body.made_from)


@router.post("/palettes/rename", response_model=None)
def rename(body: RenameBody, store: SavedPalettes = Depends(get_saved_palettes)) -> SavedPalette:
    return store.rename(body.id, body.name)


@router.post("/palettes/remove", response_model=None)
def remove(body: IdBody, store: SavedPalettes = Depends(get_saved_palettes)) -> RemovedAnswer:
    store.remove(body.id)
    return {"removed": body.id}


def _not_a_palette_file(refused: Refused) -> Refusal:
    """Why a file is no palette file, in the API's codes."""
    if refused.reason is Reason.UNREADABLE:
        return Invalid("palettes.import_unreadable", "{name} could not be read", name=refused.name)
    if refused.reason is Reason.TOO_LARGE:
        return Invalid(
            "palettes.import_too_large",
            "{name} is larger than {mb} MB",
            name=refused.name,
            mb=uploads.megabytes(refused),
        )
    return Invalid(
        "palettes.import_not_json",
        "{name} is not a JSON file; import the .json extract-palette wrote",
        name=refused.name,
    )


@router.post("/palettes/import", response_model=None)
def import_file(
    body: ImportBody, store: SavedPalettes = Depends(get_saved_palettes)
) -> SavedPalette:
    """An extract-palette JSON (tools/palette-extractor) kept as a palette."""
    checked = uploads.read(uploads.PALETTE_FILES, body.name, body.data, _not_a_palette_file)
    return store.import_extracted(body.name, checked.data)
