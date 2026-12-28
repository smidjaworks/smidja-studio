"""Sound effects for a character's actions, made by the voice server (ADR 0015).

``POST /sound-effects/draft`` says what each action's sound would be described as; ``/make`` puts a
job on the render line and answers with its entry, as ``POST /renders`` does; ``/mark`` uses the
takes, which makes each a track among the assets and one of the sounds the character makes.
"""

from __future__ import annotations

from typing import TypedDict

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlmodel import Session

from sprite_workbench.web.errors import Gone

from ....catalog.repository import CatalogRepository
from ....catalog.repository.sound_takes import SoundTakeRow
from ....jobs.voice_turn import EFFECT
from ....services.catalog_database import CatalogDatabase
from ....services.gallery_service import GalleryService
from ....services.saves import SaveFlow
from ....services.voice_server import VoiceServer
from ....stored_paths import from_stored
from ....studio import Studio
from ....web.deps import (
    get_catalog_db,
    get_gallery,
    get_read_session,
    get_save_flow,
    get_studio,
    get_voice_server,
)
from ..sound_jobs import (
    MOST_SOUNDS,
    ActionBody,
    EffectBody,
    check_makes_effects,
    label_of_sounds,
)
from ..sound_service import Draft, SoundService

router = APIRouter(prefix="/sound-effects")


class DraftBody(BaseModel):
    character_id: str = Field(min_length=1, max_length=40)
    actions: list[ActionBody] = Field(min_length=1, max_length=MOST_SOUNDS)


class MakeAsk(EffectBody):
    # The page's own id for the job, so it can follow it before the answer arrives.
    id: str | None = Field(None, min_length=1, max_length=80)


class UseBody(BaseModel):
    take: str = Field(min_length=1, max_length=40)
    # The animation's frame it starts on; None: as the animation starts.
    frame: int | None = Field(None, ge=0)


class MarkBody(BaseModel):
    use: list[UseBody] = Field(default_factory=list, max_length=200)
    unuse: list[str] = Field(default_factory=list, max_length=200)
    drop: list[str] = Field(default_factory=list, max_length=200)
    undrop: list[str] = Field(default_factory=list, max_length=200)


class Drafts(TypedDict):
    sounds: list[Draft]


class Takes(TypedDict):
    takes: list[SoundTakeRow]


class Asked(TypedDict):
    """A job put on the render line."""

    render: dict[str, object]


def _sounds(session: Session | None) -> SoundService:
    return SoundService(None if session is None else CatalogRepository(session))


@router.get("/takes.json", response_model=None)
def takes(
    character_id: str | None = None,
    session: Session | None = Depends(get_read_session, scope="function"),
) -> Takes:
    """The effects made, a character's alone when it is named, oldest first."""
    return {"takes": _sounds(session).takes(character_id)}


@router.get("/takes/{take_id}.wav")
def take_sound(
    take_id: str,
    studio: Studio = Depends(get_studio),
    session: Session | None = Depends(get_read_session, scope="function"),
) -> FileResponse:
    """A take's sound."""
    file = from_stored(_sounds(session).take(take_id)["file"], studio.folder)
    if not file.is_file():
        raise _gone()
    return FileResponse(file, media_type="audio/wav")


@router.post("/draft", response_model=None)
def draft(
    body: DraftBody, session: Session | None = Depends(get_read_session, scope="function")
) -> Drafts:
    """What the sound of each action would be described as, and how long it would be."""
    actions = [each.action() for each in body.actions]
    return {"sounds": _sounds(session).drafts(body.character_id, actions)}


@router.post("/make", response_model=None)
def make(
    body: MakeAsk,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    server: VoiceServer = Depends(get_voice_server),
) -> Asked:
    """Make sounds for a character's actions, on the render line."""
    with db.reading() as session:
        service = _sounds(session)
        who = service.who_is(body.character_id)
        service.named(sound.action() for sound in body.sounds)
    # Before the job is put in line, since the line is held while it takes one.
    check_makes_effects(server.health())
    asked = body.model_dump(exclude={"id"}, exclude_none=True)
    label = label_of_sounds(who, len(body.sounds))
    return {"render": studio.renders.submit(EFFECT, asked, label, entry_id=body.id)}


@router.post("/mark", response_model=None)
def mark(
    body: MarkBody,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    save_flow: SaveFlow = Depends(get_save_flow),
    gallery: GalleryService = Depends(get_gallery),
) -> Takes:
    """Use some takes, put some aside, or take either back."""
    use = {each.take: each.frame for each in body.use}
    with db.reading() as session:
        service = _sounds(session)
        # Each looked up before a track is written for any of them.
        found = [service.take(take_id) for take_id in use]
        for take_id in (*body.unuse, *body.drop, *body.undrop):
            service.take(take_id)
        new = [
            take
            for take in found
            if take["library_id"] is None or gallery.entry(take["library_id"]) is None
        ]
        named = [(service.label_of(take), from_stored(take["file"], studio.folder)) for take in new]
    sounds: list[tuple[str, bytes]] = []
    for label, file in named:
        if not file.is_file():
            raise _gone()
        sounds.append((f"{label}.wav", file.read_bytes()))
    entries = save_flow.library_sounds(studio, sounds) if sounds else []
    with db.writing() as session:
        service = _sounds(session)
        for take, entry in zip(new, entries, strict=True):
            service.keep_as(take["id"], str(entry["id"]))
        marked = service.mark(use=use, unuse=body.unuse, drop=body.drop, undrop=body.undrop)
    return {"takes": marked}


def _gone() -> Gone:
    return Gone("sound.take_gone", "that sound is gone from the disk")
