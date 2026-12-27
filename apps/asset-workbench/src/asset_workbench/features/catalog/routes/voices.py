"""The voices place: who speaks with which voice, every line there is to say, and its takes.

``GET /voices.json`` is the whole place, worked out from the catalog as it stands. Making voices to
choose from and recording lines are jobs of the render line (``POST /voices/cast`` and
``/voices/record`` answer with the entry, as ``POST /renders`` does); choosing, writing and picking
answer at once.
"""

from __future__ import annotations

from typing import TypedDict

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlmodel import Session
from workbench_voice import VoiceFailed

from sprite_workbench.web.errors import Gone, Invalid

from ....catalog.repository import CatalogRepository
from ....catalog.repository.voices import MAX_LINE_NAME, MAX_SPOKEN, TakeRow
from ....jobs.voice_turn import CAST, RECORD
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
    get_write_session,
)
from ..voice_jobs import (
    MOST_LINES,
    MOST_TAKES,
    SEED_LIMIT,
    CastBody,
    label_of_cast,
    label_of_lines,
    refused,
)
from ..voice_lines import LANGUAGES, State
from ..voice_service import Chosen, LeftOut, LineSent, Place, VoiceService
from ..voice_speakers import SPEAKERS, Speaker

router = APIRouter()


class VoicesView(Place):
    """The place, with what a voice can be made of."""

    speakers: list[Speaker]
    languages: list[str]


class CastAsk(CastBody):
    # The page's own id for the job, so it can follow it before the answer arrives.
    id: str | None = Field(None, min_length=1, max_length=80)


class ChooseBody(BaseModel):
    character_id: str = Field(min_length=1, max_length=40)
    take: str | None = Field(None, min_length=1, max_length=40)
    speaker: str | None = Field(None, min_length=1, max_length=40)


class TakeBackBody(BaseModel):
    character_id: str = Field(min_length=1, max_length=40)


class LineBody(BaseModel):
    id: str | None = Field(None, min_length=1, max_length=40)
    character_id: str | None = Field(None, min_length=1, max_length=40)
    # Checked for length with the rest of the line, so that a refusal says which line it was.
    name: str | None = Field(None, max_length=MAX_LINE_NAME * 4)
    words: str | None = Field(None, max_length=MAX_SPOKEN * 4)
    emotion: str | None = Field(None, max_length=1000)
    intent: str | None = Field(None, max_length=1000)


class LinesBody(BaseModel):
    lines: list[LineBody] = Field(default_factory=list, max_length=100)
    remove: list[str] = Field(default_factory=list, max_length=100)


class RecordAsk(BaseModel):
    """Lines by their ids, or a character's in some states."""

    lines: list[str] = Field(default_factory=list, max_length=MOST_LINES)
    character_id: str | None = Field(None, min_length=1, max_length=40)
    states: list[State] = Field(default_factory=lambda: ["to_record", "stale"])
    takes: int = Field(2, ge=1, le=MOST_TAKES)
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)
    id: str | None = Field(None, min_length=1, max_length=80)


class MarkBody(BaseModel):
    pick: list[str] = Field(default_factory=list, max_length=200)
    unpick: list[str] = Field(default_factory=list, max_length=200)
    drop: list[str] = Field(default_factory=list, max_length=200)
    undrop: list[str] = Field(default_factory=list, max_length=200)


class Asked(TypedDict):
    """A job put on the render line."""

    render: dict[str, object]


class AskedToRecord(Asked):
    # The lines asked for that nobody can say yet, each with why.
    left_out: list[LeftOut]


def _voices(session: Session | None) -> VoiceService:
    return VoiceService(None if session is None else CatalogRepository(session))


def _check_answers(server: VoiceServer) -> None:
    """Refuse a job now when nothing would do it: said here, not when its turn comes. Asked before
    the job is put in line, since the line is held while it takes one."""
    health = server.health()
    if health.status == "down":
        raise refused(VoiceFailed("unreachable", health.detail or "it is not running"))
    if health.missing:
        raise refused(VoiceFailed("model.missing", health.detail))


@router.get("/voices.json", response_model=None)
def voices(session: Session | None = Depends(get_read_session, scope="function")) -> VoicesView:
    """Everyone with the voice they speak with, every line with where it is and its takes, and
    the voices made to choose from."""
    return {
        **_voices(session).place(),
        "speakers": list(SPEAKERS),
        "languages": list(LANGUAGES),
    }


@router.post("/voices/cast", response_model=None)
def cast_voices(
    body: CastAsk,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    server: VoiceServer = Depends(get_voice_server),
) -> Asked:
    """Make voices to choose from for a character, on the render line."""
    with db.reading() as session:
        who = _voices(session).who_is(body.character_id)
    _check_answers(server)
    asked = body.model_dump(exclude={"id"}, exclude_none=True)
    return {"render": studio.renders.submit(CAST, asked, label_of_cast(who), entry_id=body.id)}


@router.post("/voices/choose", response_model=None)
def choose_voice(
    body: ChooseBody, session: Session = Depends(get_write_session, scope="function")
) -> Chosen:
    """Have a character speak with one of the voices made for it, or as a built-in speaker."""
    return _voices(session).choose(body.character_id, take_id=body.take, speaker=body.speaker)


@router.post("/voices/take-back", response_model=None)
def take_back(
    body: TakeBackBody, session: Session = Depends(get_write_session, scope="function")
) -> Chosen:
    """Give a character the voice it had before this one."""
    return _voices(session).take_back(body.character_id)


@router.get("/voices/takes/{take_id}.wav")
def take_sound(
    take_id: str,
    studio: Studio = Depends(get_studio),
    session: Session | None = Depends(get_read_session, scope="function"),
) -> FileResponse:
    """A take's sound."""
    file = from_stored(_voices(session).take(take_id)["file"], studio.folder)
    if not file.is_file():
        raise Gone("voice.take_gone", "that recording is gone from the disk")
    return FileResponse(file, media_type="audio/wav")


@router.post("/voices/lines")
def write_lines(
    body: LinesBody, session: Session = Depends(get_write_session, scope="function")
) -> dict[str, list[str]]:
    """Add, change and take out lines, all of them or none. Of a script line only how it is said
    can be changed here."""
    lines: list[LineSent] = [LineSent(**line.model_dump(exclude_none=True)) for line in body.lines]
    return {"lines": _voices(session).write(lines, body.remove)}


@router.post("/voices/record", response_model=None)
def record_lines(
    body: RecordAsk,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    server: VoiceServer = Depends(get_voice_server),
) -> AskedToRecord:
    """Record lines, on the render line."""
    with db.reading() as session:
        service = _voices(session)
        ids = body.lines or (
            service.lines_in(body.character_id, body.states) if body.character_id else []
        )
        if not ids:
            raise Invalid("voice.nothing_named", "there is no line to record in what was named")
        split = service.recordable(ids)
        who = [ready["who"] for ready in service.to_say(split["lines"])]
    _check_answers(server)
    asked: dict[str, object] = {"lines": split["lines"], "takes": body.takes}
    if body.seed is not None:
        asked["seed"] = body.seed
    entry = studio.renders.submit(RECORD, asked, label_of_lines(who, len(who)), entry_id=body.id)
    return {"render": entry, "left_out": split["left_out"]}


@router.post("/voices/mark", response_model=None)
def mark_takes(
    body: MarkBody,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    save_flow: SaveFlow = Depends(get_save_flow),
    gallery: GalleryService = Depends(get_gallery),
) -> dict[str, list[TakeRow]]:
    """Use some takes, put some aside, or take either back. A take picked for the first time is
    kept among the assets, as a track, so the game's export finds it there."""
    with db.reading() as session:
        service = _voices(session)
        # Before a track is written for any of them.
        service.check_takes([*body.unpick, *body.drop, *body.undrop])
        new = [
            take
            for take in service.lines_takes(body.pick)
            if take["library_id"] is None or gallery.entry(take["library_id"]) is None
        ]
        named = [(service.label_of(take), from_stored(take["file"], studio.folder)) for take in new]
    sounds: list[tuple[str, bytes]] = []
    for label, file in named:
        if not file.is_file():
            raise Gone("voice.take_gone", "that recording is gone from the disk")
        sounds.append((f"{label}.wav", file.read_bytes()))
    entries = save_flow.library_sounds(studio, sounds) if sounds else []
    with db.writing() as session:
        service = _voices(session)
        for take, entry in zip(new, entries, strict=True):
            service.keep_as(take["id"], str(entry["id"]))
        takes = service.mark(pick=body.pick, unpick=body.unpick, drop=body.drop, undrop=body.undrop)
    return {"takes": takes}
