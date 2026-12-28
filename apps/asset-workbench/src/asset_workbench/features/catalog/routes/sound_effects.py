"""The game's sounds nobody says, made by the voice server from what is heard in them (ADR 0015).

``GET /sound-effects.json`` is every sound with where it is and its takes, and the characters' actions
that have none; ``/ready`` whether one can be made now. ``/write`` adds, changes and
takes out sounds, ``/make`` puts a job on the render line and answers with its entry, as ``POST
/renders`` does, and ``/mark`` uses takes, which makes each a track among the assets, and one of the
sounds its character makes when the sound is a character's.
"""

from __future__ import annotations

from typing import TypedDict, cast

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlmodel import Session
from workbench_voice import LEAST_SECONDS, LONGEST_FADE, LOUDEST, MOST_SECONDS, QUIETEST

from sprite_workbench.web.errors import Gone, Invalid, Refusal

from ....catalog.repository import CatalogRepository
from ....catalog.repository.sounds import MAX_HEARD, MAX_SOUND_NAME, SoundSent, SoundTakeRow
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
from ..server_jobs import SEED_LIMIT
from ..sound_jobs import MOST_SOUNDS, MOST_TAKES, label_of_sounds
from ..sound_processing import ProcessingWas, SoundProcessing
from ..sound_refusals import check_makes_effects
from ..sound_service import Heard, SoundService, Use
from ..sound_states import SoundState

router = APIRouter()


class ProcessingBody(BaseModel):
    """What is done to a sound once it is made; what is left out or null is as the voice server
    does it."""

    trim: bool | None = None
    loop: bool | None = None
    fade_in: float | None = Field(None, ge=0, le=LONGEST_FADE)
    fade_out: float | None = Field(None, ge=0, le=LONGEST_FADE)
    level: float | None = Field(None, ge=QUIETEST, le=LOUDEST)


class SoundBody(BaseModel):
    id: str | None = Field(None, min_length=1, max_length=40)
    # Whose it is; null is nobody's. On an animation of its own, or called for by its name.
    character_id: str | None = Field(None, min_length=1, max_length=40)
    anim_type_id: str | None = Field(None, min_length=1, max_length=40)
    # Checked for length with the rest of the sound, so that a refusal says which one it was.
    name: str = Field("", max_length=MAX_SOUND_NAME * 4)
    description: str = Field("", max_length=MAX_HEARD * 4)
    seconds: float = Field(1.0, ge=LEAST_SECONDS, le=MOST_SECONDS)
    # Replaced whole; null is none of it chosen.
    processing: ProcessingBody | None = None

    def sent(self) -> SoundSent:
        """What was said of it, and nothing that was not."""
        said = self.model_dump(exclude_unset=True)
        if "processing" in said:
            chosen = self.processing
            said["processing"] = {} if chosen is None else chosen.model_dump(exclude_none=True)
        return cast("SoundSent", said)


class WriteBody(BaseModel):
    sounds: list[SoundBody] = Field(default_factory=list, max_length=100)
    remove: list[str] = Field(default_factory=list, max_length=100)


class MakeBody(BaseModel):
    """Sounds by their ids, or those in some states, a character's alone when it is named."""

    sounds: list[str] = Field(default_factory=list, max_length=MOST_SOUNDS)
    character_id: str | None = Field(None, min_length=1, max_length=40)
    states: list[SoundState] | None = Field(None, min_length=1)
    takes: int = Field(3, ge=1, le=MOST_TAKES)
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)
    # The page's own id for the job, so it can follow it before the answer arrives.
    id: str | None = Field(None, min_length=1, max_length=80)


class UseBody(BaseModel):
    take: str = Field(min_length=1, max_length=40)
    frame: int | None = Field(None, ge=0)


class MarkBody(BaseModel):
    use: list[UseBody] = Field(default_factory=list, max_length=200)
    unuse: list[str] = Field(default_factory=list, max_length=200)
    drop: list[str] = Field(default_factory=list, max_length=200)
    undrop: list[str] = Field(default_factory=list, max_length=200)


class Ready(TypedDict):
    ok: bool
    # Why not, as ``/make`` would refuse.
    error: dict[str, object] | None


class Written(TypedDict):
    sounds: list[str]
    # The takes made anew from their originals, since their sound's processing changed.
    processed: list[str]
    # How each sound whose processing changed was processed: sent as ``sounds``, that undoes it.
    before: list[ProcessingWas]


class Takes(TypedDict):
    takes: list[SoundTakeRow]


class Asked(TypedDict):
    """A job put on the render line, and the sounds it makes."""

    render: dict[str, object]
    sounds: list[str]


def _sounds(session: Session | None) -> SoundService:
    return SoundService(None if session is None else CatalogRepository(session))


@router.get("/sound-effects.json", response_model=None)
def sounds(
    session: Session | None = Depends(get_read_session, scope="function"),
    gallery: GalleryService = Depends(get_gallery),
) -> Heard:
    """Every sound nobody says, with where it is and its takes, and what characters do that has
    none."""

    def names(ids: list[str]) -> dict[str, str]:
        rows = gallery.rows(ids) if ids else []
        return {str(r["id"]): str(r.get("label") or r.get("prompt") or r["id"]) for r in rows}

    return _sounds(session).heard(names)


@router.get("/sound-effects/ready", response_model=None)
def ready(server: VoiceServer = Depends(get_voice_server)) -> Ready:
    """Whether the voice server would make a sound now. Apart from the sounds, since one that does
    not run takes a while to be sure of."""
    try:
        check_makes_effects(server.health())
    except Refusal as refused:
        return {"ok": False, "error": refused.body()}
    return {"ok": True, "error": None}


@router.get("/sound-effects/takes/{take_id}.wav")
def take_sound(
    take_id: str,
    studio: Studio = Depends(get_studio),
    session: Session | None = Depends(get_read_session, scope="function"),
) -> FileResponse:
    """A take's sound."""
    file = from_stored(_sounds(session).take(take_id)["file"], studio.folder)
    if not file.is_file():
        raise _gone()
    # Asked again each time it is played: another processing replaces the file under the same name.
    return FileResponse(file, media_type="audio/wav", headers={"Cache-Control": "no-cache"})


@router.post("/sound-effects/write", response_model=None)
def write_sounds(
    body: WriteBody,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    server: VoiceServer = Depends(get_voice_server),
    save_flow: SaveFlow = Depends(get_save_flow),
) -> Written:
    """Add, change and take out sounds, all of them or none; the takes of one whose processing
    changed are made anew."""
    processing = SoundProcessing(studio.folder, db, server, save_flow)
    sent = [each.sent() for each in body.sounds]
    wrote = processing.write(sent, body.remove)
    return {"sounds": wrote.sounds, "processed": wrote.processed, "before": wrote.before}


@router.post("/sound-effects/make", response_model=None)
def make(
    body: MakeBody,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    server: VoiceServer = Depends(get_voice_server),
) -> Asked:
    """Make some takes of sounds, on the render line."""
    with db.reading() as session:
        service = _sounds(session)
        ids = body.sounds
        if not ids and (body.character_id or body.states):
            ids = service.in_states(body.character_id, body.states or ["to_make", "stale"])
        # A character may owe more than one job takes; the rest waits for the next.
        ids = ids[:MOST_SOUNDS]
        if not ids:
            raise Invalid("sound.nothing_named", "there is no sound to make in what was named")
        service.check_sounds(ids)
        label = label_of_sounds(service.to_make(ids))
    # Before the job is put in line, since the line is held while it takes one.
    check_makes_effects(server.health())
    asked: dict[str, object] = {"sounds": ids, "takes": body.takes}
    if body.seed is not None:
        asked["seed"] = body.seed
    return {
        "render": studio.renders.submit(EFFECT, asked, label, entry_id=body.id),
        "sounds": ids,
    }


@router.post("/sound-effects/mark", response_model=None)
def mark(
    body: MarkBody,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    save_flow: SaveFlow = Depends(get_save_flow),
    gallery: GalleryService = Depends(get_gallery),
) -> Takes:
    """Use some takes, put some aside, or take either back."""
    use = [cast("Use", each.model_dump(exclude_unset=True)) for each in body.use]
    with db.reading() as session:
        service = _sounds(session)
        # Each looked up before a track is written for any of them.
        found = {each["take"]: service.take(each["take"]) for each in use}
        for take_id in (*body.unuse, *body.drop, *body.undrop):
            service.take(take_id)
        new = [
            take
            for take in found.values()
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
