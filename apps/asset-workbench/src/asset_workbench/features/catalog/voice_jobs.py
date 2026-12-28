"""What the voice jobs of the render line do: make voices to choose from, and record lines.

How a job goes, is stopped, held and gone on with is ``server_jobs.py``'s. The server listens to
the takes once they are all made, so what it heard in them is written onto them last.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, Field
from workbench_voice import Clip, DesignRequest, Line, SmidjaVoice, SpeakRequest, Voice
from workbench_voice import Job as VoiceJob

from sprite_workbench.web.errors import Invalid

from ... import model_prompts
from ...catalog.repository import CatalogRepository
from ...catalog.repository.voices import MAX_DESCRIPTION, MAX_SPOKEN, SpokenRow
from ...jobs.voice_turn import CAST, RECORD
from ...stored_paths import from_stored
from .server_jobs import SEED_LIMIT, Begun, Item, ServerJobs, TakeKept, measured, parsed_as
from .voice_files import FOLDER
from .voice_lines import (
    CHINESE,
    ENGLISH,
    JAPANESE,
    LANGUAGES,
    SAMPLE,
    SPEAKER,
    direction_of,
)
from .voice_service import VoiceService, checked_description
from .voice_speakers import known_speaker

MOST_VOICES = 6
MOST_TAKES = 4
MOST_LINES = 400
# What a voice to choose says when nothing else was asked for.
SAMPLE_WORDS = {
    ENGLISH: "voice.sample.english",
    JAPANESE: "voice.sample.japanese",
    CHINESE: "voice.sample.chinese",
}


class CastBody(BaseModel):
    """Voices to choose from for a character: made from a ``description``, a built-in ``speaker``,
    or with neither the voice it has, heard in another language."""

    character_id: str = Field(min_length=1, max_length=40)
    description: str = Field("", max_length=MAX_DESCRIPTION)
    speaker: str | None = Field(None, min_length=1, max_length=40)
    # What it says; the sample words of the language when left out.
    words: str = Field("", max_length=MAX_SPOKEN)
    language: str = ENGLISH
    count: int = Field(3, ge=1, le=MOST_VOICES)
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)


class CastJob(CastBody, Begun):
    """Voices to make, and those made already."""


class RecordJob(Begun):
    """Lines to record, each so many times."""

    lines: list[str] = Field(min_length=1, max_length=MOST_LINES)
    takes: int = Field(2, ge=1, le=MOST_TAKES)


@dataclass(frozen=True)
class _Said:
    """One thing asked of the server: a line, or the words of a voice to choose."""

    character_id: str
    who: str
    words: str
    line: SpokenRow | None = None
    description: str = ""
    # The voice it is heard in, for one to choose in a voice the character has.
    voice_id: str | None = None


@dataclass(frozen=True)
class _Group:
    """What one request to the server says: one voice, one language, so many takes of each."""

    spoken_by: str
    language: str
    takes: int
    said: tuple[_Said, ...]


class VoiceJobs(ServerJobs[CastJob | RecordJob, _Group]):
    """The voice jobs of the game ``studio``: voices to choose from, and lines."""

    DOING: ClassVar[Mapping[str, str]] = {CAST: "making voices", RECORD: "recording lines"}

    def _parsed(self, kind: str, body: dict[str, object]) -> CastJob | RecordJob:
        assert kind in (CAST, RECORD), kind
        return parsed_as(CastJob if kind == CAST else RecordJob, body)

    def _items(self, group: _Group) -> list[Item]:
        return [
            Item(
                line=said.line["id"] if said.line else None,
                who=said.who,
                words=said.words,
                status="queued",
                take=None,
            )
            for said in group.said
            for _ in range(group.takes)
        ]

    def _ask(self, service: SmidjaVoice, group: _Group, seed: int | None) -> VoiceJob:
        first = group.said[0]
        if not group.spoken_by:
            return service.design(
                DesignRequest(
                    description=first.description,
                    words=first.words,
                    language=group.language,
                    count=group.takes,
                    seed=seed,
                )
            )
        lines = tuple(
            Line(id=str(at), words=said.words, direction=_direction(said.line))
            for at, said in enumerate(group.said)
        )
        return service.speak(
            SpeakRequest(
                voice=self._voice(group.spoken_by),
                lines=lines,
                language=group.language,
                takes=group.takes,
                seed=seed,
            )
        )

    def _voice(self, spoken_by: str) -> Voice:
        if spoken_by.startswith(SPEAKER):
            return Voice(speaker=spoken_by.removeprefix(SPEAKER))
        with self._app.catalog_db.for_folder(self._folder).reading() as session:
            assert session is not None, "a take is in a catalog"
            take = CatalogRepository(session).take(spoken_by.removeprefix(SAMPLE))
        try:
            return Voice(sample=from_stored(take["file"], self._folder).read_bytes())
        except OSError:
            raise Invalid(
                "voice.sample_gone", "the recording this voice speaks from is gone from the disk"
            ) from None

    def _line_of(self, clip: Clip, group: _Group) -> str | None:
        line = _said_in(clip, group).line
        return line["id"] if line else None

    def _file_of(self, clip: Clip, group: _Group, take_id: str) -> Path:
        return self._folder / FOLDER / f"{_said_in(clip, group).character_id}-{take_id}.wav"

    def _set_down(self, repo: CatalogRepository, clip: Clip, group: _Group, take: TakeKept) -> bool:
        said = _said_in(clip, group)
        line = said.line
        return repo.add_take(
            {
                "id": take.id,
                "character_id": said.character_id,
                "line_id": line["id"] if line and line["dialog_id"] is None else None,
                "script_id": line["id"] if line and line["dialog_id"] is not None else None,
                "language": group.language,
                "file": take.file,
                "words": said.words,
                "emotion": line["emotion"] if line else "",
                "intent": line["intent"] if line else "",
                "description": said.description,
                "spoken_by": group.spoken_by,
                "voice_id": said.voice_id,
                "seed": take.seed,
                "seconds": clip.checks.seconds,
                "checks": measured(clip),
            }
        )

    def _measured(self, repo: CatalogRepository, take_id: str, checks: dict[str, object]) -> None:
        repo.measured(take_id, checks)

    # ---- what is asked for ----------------------------------------------------------------

    def _groups(self, asked: CastJob | RecordJob) -> list[_Group]:
        with self._app.catalog_db.for_folder(self._folder).reading() as session:
            service = VoiceService(None if session is None else CatalogRepository(session))
            if isinstance(asked, CastJob):
                return _voices_asked(service, asked)
            return _lines_asked(service, asked)


def _said_in(clip: Clip, group: _Group) -> _Said:
    # A line was sent under its place in the group; a voice to choose is the only one there.
    return group.said[int(clip.line) if clip.line is not None else 0]


def _direction(line: SpokenRow | None) -> str:
    if line is None:
        return ""
    return direction_of(model_prompts.render, line["emotion"], line["intent"])


def _voices_asked(service: VoiceService, asked: CastJob) -> list[_Group]:
    if asked.language not in LANGUAGES:
        raise Invalid(
            "voice.language",
            "a voice speaks {known}, not {language}",
            language=asked.language,
            known=", ".join(LANGUAGES),
        )
    description = checked_description(asked.description)
    if description and asked.speaker:
        raise Invalid("voice.choose_one", "choose a voice made for it or a built-in speaker")
    who = service.who_is(asked.character_id)
    spoken_by, voice_id = "", None
    if asked.speaker:
        spoken_by = SPEAKER + known_speaker(asked.speaker)
    elif not description:
        spoken_by, voice_id = service.heard_as(asked.character_id, asked.language)
    left = asked.count - len(asked.made_takes)
    if left < 1:
        return []
    words = " ".join(asked.words.split()) or model_prompts.render(SAMPLE_WORDS[asked.language])
    said = _Said(asked.character_id, who, words, description=description, voice_id=voice_id)
    return [_Group(spoken_by, asked.language, left, (said,))]


def _lines_asked(service: VoiceService, asked: RecordJob) -> list[_Group]:
    made = [one.line for one in asked.made_takes]
    groups: dict[tuple[str, str, int], list[_Said]] = {}
    for ready in service.to_say(asked.lines):
        line = ready["line"]
        left = asked.takes - made.count(line["id"])
        if left > 0:
            said = _Said(line["character_id"], ready["who"], " ".join(line["words"].split()), line)
            groups.setdefault((ready["spoken_by"], ready["language"], left), []).append(said)
    return [_Group(*key, tuple(said)) for key, said in groups.items()]


def label_of_cast(who: str) -> str:
    return f"voices for {who}"


def label_of_lines(who: Sequence[str], lines: int) -> str:
    """How the line lists a recording: whose lines, and how many."""
    names = list(dict.fromkeys(who))
    whose = names[0] if len(names) == 1 else f"{len(names)} characters"
    return f"{whose} · {lines} {'line' if lines == 1 else 'lines'}"
