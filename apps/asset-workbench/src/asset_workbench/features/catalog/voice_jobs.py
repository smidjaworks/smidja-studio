"""What the voice jobs of the render line do: make voices to choose from, and record lines.

A job reads the catalog as its turn comes, asks the voice server, and keeps each take the moment it
is made: the wav in the game's ``voices/``, the row in the catalog. So one that is stopped, or cut
off by a restart, loses nothing, and goes on with what is left. The server listens to the takes
once they are all made; what it found is written onto them then.

The server knows nothing of a pause: a paused job has it stop after the lines it is on, which
gives the graphics card back, and asks for the rest once it goes on. A job that ends any other way
than done stops the server's too, so it never records for nobody.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, Protocol, TypedDict, cast

from pydantic import BaseModel, Field, ValidationError
from workbench_voice import (
    Clip,
    DesignRequest,
    Line,
    SmidjaVoice,
    SpeakRequest,
    Voice,
    VoiceFailed,
)
from workbench_voice import Job as VoiceJob

from sprite_workbench.web.errors import Invalid
from workbench_audit import audited
from workbench_fs import write_atomic_bytes

from ... import model_prompts
from ...catalog.db.base import new_id
from ...catalog.repository import CatalogRepository
from ...catalog.repository.voices import MAX_DESCRIPTION, MAX_SPOKEN, SpokenRow
from ...jobs.voice_turn import CAST, LEFT_JOB, RECORD
from ...services.catalog_database import GameDatabase
from ...services.comfy_service import ComfyService
from ...services.progress import Job, ProgressBoard
from ...services.voice_server import VoiceServer
from ...stored_paths import from_stored, to_stored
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

log = logging.getLogger(__name__)
# How often a job of the server's is looked at.
LOOK_S = 0.4
# How long a job told to stop is waited for: it ends after the lines it is on.
STOP_S = 120.0
MOST_VOICES = 6
MOST_TAKES = 4
MOST_LINES = 400
SEED_LIMIT = 2**31
# What a voice to choose says when nothing else was asked for.
SAMPLE_WORDS = {
    ENGLISH: "voice.sample.english",
    JAPANESE: "voice.sample.japanese",
    CHINESE: "voice.sample.chinese",
}


class Made(BaseModel):
    """A take the job made before it was cut off (``jobs/voice_turn.py`` ``MadeTake``)."""

    line: str | None
    take: str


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


class Begun(BaseModel):
    """What the line writes into a job's body once it was cut off (``jobs/voice_turn.py``); never
    asked for in a request."""

    made_takes: list[Made] = Field(default_factory=list)
    # The server's own job, when a restart cut this one off: it may be recording still.
    left_job: str | None = None


class CastJob(CastBody, Begun):
    """Voices to make, and those made already."""


class RecordJob(Begun):
    """Lines to record, each so many times."""

    lines: list[str] = Field(min_length=1, max_length=MOST_LINES)
    takes: int = Field(2, ge=1, le=MOST_TAKES)
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)


# How a job, or the part of it the server was asked for, ended.
Ended = Literal["done", "stopped", "held"]


class _App(Protocol):
    """What of the app's state a voice job uses."""

    comfy: ComfyService
    progress: ProgressBoard
    voice_server: VoiceServer
    catalog_db: GameDatabase


class _Game(Protocol):
    folder: Path


class Item(TypedDict):
    """One take of a job, as its board and the line's file show it."""

    # A line's id, None for a voice to choose; who says it, and what.
    line: str | None
    who: str
    words: str
    status: str
    take: str | None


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


def _audited(answer: dict[str, object]) -> str:
    made = f"{len(cast('list[str]', answer.get('takes') or []))} takes"
    return f"stopped, {made}" if answer.get("stopped") else made


def refused(failed: VoiceFailed) -> Invalid:
    """What the voice server said no with, in the workbench's codes."""
    match failed.code:
        case "unreachable" | "timeout" | "unreadable":
            return Invalid(
                "voice.server_down", "the voice server does not answer: {why}", why=failed.why
            )
        case "gpu.full":
            return Invalid(
                "voice.gpu_full",
                "the voice model does not fit on the graphics card beside what is on it",
            )
        case "model.missing":
            return Invalid(
                "voice.model_missing",
                "the voice server has not downloaded its models: run smidja-voice fetch there",
            )
        case _:
            return Invalid(
                "voice.failed", "the voice server could not do it: {why}", why=failed.why
            )


class VoiceJobs:
    """The voice jobs of the game ``studio``, for the render line to run."""

    def __init__(self, state: _App, studio: _Game) -> None:
        self._app = state
        self._folder = Path(studio.folder)

    # ---- asking ----------------------------------------------------------------------

    def validate(self, kind: str, body: dict[str, object]) -> None:
        """Refuse now what could not be done when its turn came."""
        asked = _parsed(kind, body)
        self._groups(asked)

    # ---- running -----------------------------------------------------------------------

    @audited(
        "job",
        "voice",
        target=lambda self, entry_id, kind, body, keep: f"{kind} · {entry_id}",
        scope=lambda self, entry_id, *_: {"job_id": entry_id, "project": str(self._folder)},
        outcome=_audited,
        announce=True,
    )
    def run(
        self, entry_id: str, kind: str, body: dict[str, object], keep: object
    ) -> dict[str, object]:
        asked = _parsed(kind, body)
        groups = self._groups(asked)
        items = [
            Item(
                line=said.line["id"] if said.line else None,
                who=said.who,
                words=said.words,
                status="queued",
                take=None,
            )
            for group in groups
            for said in group.said
            for _ in range(group.takes)
        ]
        label = "making voices" if kind == CAST else "recording lines"
        with self._app.progress.job(entry_id, label, total=len(items)) as watch:
            watch.set_items([dict(item) for item in items])
            told = _Told(watch, cast("Callable[..., None]", keep), asked.made_takes)
            told.keep()
            if asked.left_job is not None:
                _stop_quietly(self._app.voice_server.service(), asked.left_job)
            ended: Ended = "held"
            while ended == "held" and told.may_go_on():
                ended = self._did_all(groups, asked.seed, told)
                if ended == "held":
                    # What is left of it, as the catalog stands once it goes on.
                    left = asked.model_copy(update={"made_takes": told.made})
                    if told.may_go_on():
                        groups = self._groups(left)
            told.leave_the_rest()
        return {"takes": [one.take for one in told.made], "stopped": ended != "done"}

    def _did_all(self, groups: Sequence[_Group], seed: int | None, told: _Told) -> Ended:
        if groups:
            self._app.comfy.let_go_of_memory()
        for group in groups:
            # A seed gives the same take again, so what is made after another gets the next one.
            own = None if seed is None else (seed + len(told.made)) % SEED_LIMIT
            ended = self._did(group, own, told)
            if ended != "done":
                return ended
        return "done"

    def _did(self, group: _Group, seed: int | None, told: _Told) -> Ended:
        """Have the server say ``group`` and keep its takes."""
        if (asked_to := told.asked_to_end()) is not None:
            return asked_to
        service = self._app.voice_server.service()
        try:
            job = self._ask(service, group, seed)
            told.server_job(job.id)
            try:
                return self._follow(service, job, group, told)
            except Exception:
                _stop_quietly(service, job.id)
                raise
        except VoiceFailed as failed:
            raise refused(failed) from None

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

    def _follow(self, service: SmidjaVoice, job: VoiceJob, group: _Group, told: _Told) -> Ended:
        kept: dict[str, str | None] = {}
        ended: Ended | None = None
        until = 0.0
        while True:
            for clip in job.clips:
                if clip.url not in kept:
                    kept[clip.url] = self._keep(service, clip, group, job.seed)
                    told.made_one(kept[clip.url], _line_of(clip, group))
            if job.over:
                break
            told.phase(job.state)
            if ended is None and (ended := told.asked_to_end()) is not None:
                until = time.monotonic() + STOP_S
                job = service.stop(job.id)
                continue
            if ended is not None and time.monotonic() > until:
                log.warning("the voice server is still at %s, which was stopped", job.id)
                break
            time.sleep(LOOK_S)
            job = service.job(job.id)
        self._measure(job.clips, kept)
        if job.failed is not None:
            raise job.failed
        return ended or ("stopped" if job.state == "stopped" else "done")

    def _keep(self, service: SmidjaVoice, clip: Clip, group: _Group, seed: int) -> str | None:
        """One clip as a take of the game's: its file, then its row. None, with neither, when
        its line was taken out meanwhile."""
        said = _said_in(clip, group)
        take_id = new_id()
        file = self._folder / FOLDER / f"{said.character_id}-{take_id}.wav"
        sound = service.sound(clip)
        file.parent.mkdir(parents=True, exist_ok=True)
        write_atomic_bytes(file, sound)
        line = said.line
        is_kept = False
        try:
            with self._app.catalog_db.for_folder(self._folder).writing() as session:
                is_kept = CatalogRepository(session).add_take(
                    {
                        "id": take_id,
                        "character_id": said.character_id,
                        "line_id": line["id"] if line and line["dialog_id"] is None else None,
                        "script_id": line["id"] if line and line["dialog_id"] is not None else None,
                        "language": group.language,
                        "file": to_stored(file, self._folder),
                        "words": said.words,
                        "emotion": line["emotion"] if line else "",
                        "intent": line["intent"] if line else "",
                        "description": said.description,
                        "spoken_by": group.spoken_by,
                        "voice_id": said.voice_id,
                        "seed": seed,
                        "seconds": clip.checks.seconds,
                        "checks": _measured(clip),
                    }
                )
        finally:
            if not is_kept:
                file.unlink(missing_ok=True)
        return take_id if is_kept else None

    def _measure(self, clips: Iterable[Clip], kept: dict[str, str | None]) -> None:
        with self._app.catalog_db.for_folder(self._folder).writing() as session:
            repo = CatalogRepository(session)
            for clip in clips:
                if (take_id := kept.get(clip.url)) is not None:
                    repo.measured(take_id, _measured(clip))

    # ---- what is asked for ----------------------------------------------------------------

    def _groups(self, asked: CastJob | RecordJob) -> list[_Group]:
        with self._app.catalog_db.for_folder(self._folder).reading() as session:
            service = VoiceService(None if session is None else CatalogRepository(session))
            if isinstance(asked, CastJob):
                return _voices_asked(service, asked)
            return _lines_asked(service, asked)


class _Told:
    """What a job tells its board and the line's file as it goes."""

    def __init__(self, watch: Job, keep: Callable[..., None], made: Sequence[Made]) -> None:
        self._watch = watch
        self._keep = keep
        # Every take of the job, those from before it was cut off first.
        self.made: list[Made] = list(made)
        self._before = len(made)

    def keep(self) -> None:
        self._keep(items=self._watch.items())

    def phase(self, state: str) -> None:
        self._watch.phase(state)

    def server_job(self, job_id: str) -> None:
        """Set down which job of the server's this is now, for a resume to find."""
        self._keep(plan={LEFT_JOB: job_id})

    def asked_to_end(self) -> Ended | None:
        word = self._watch.gate(-1)
        return "stopped" if word == "stop" else "held" if word == "hold" else None

    def may_go_on(self) -> bool:
        """Wait while the line is paused; False once the job is stopped."""
        while (word := self._watch.gate(-1)) == "hold":
            time.sleep(LOOK_S)
        return word == "go"

    def made_one(self, take_id: str | None, line: str | None) -> None:
        """Set a take down as the next one of its line; None for a line that is gone."""
        items = self._watch.items()
        at = next(
            (n for n, i in enumerate(items) if i["line"] == line and i["status"] == "queued"), None
        )
        if at is not None:
            status = "skipped" if take_id is None else "done"
            self._watch.update_item(at, status=status, take=take_id)
        if take_id is not None:
            self.made.append(Made(line=line, take=take_id))
        self._watch.counts(len(self.made) - self._before, len(items) or None)
        self.keep()

    def leave_the_rest(self) -> None:
        """What was not made is not waited for any more."""
        for at, item in enumerate(self._watch.items()):
            if item["status"] == "queued":
                self._watch.update_item(at, status="skipped")
        self.keep()


def _parsed(kind: str, body: dict[str, object]) -> CastJob | RecordJob:
    model = CastJob if kind == CAST else RecordJob
    assert kind in (CAST, RECORD), kind
    try:
        return model.model_validate(body)
    except ValidationError as failed:
        first = failed.errors()[0]
        field = ".".join(str(part) for part in first["loc"])
        raise Invalid(
            "render.field_invalid", "{field}: {reason}", field=field, reason=first["msg"]
        ) from None


def _stop_quietly(service: SmidjaVoice, job_id: str) -> None:
    """Stop a job of the server's nobody waits for; one it no longer has is stopped already."""
    try:
        service.stop(job_id)
    except VoiceFailed as failed:
        log.info("the voice server's job %s was not stopped: %s", job_id, failed)


def _said_in(clip: Clip, group: _Group) -> _Said:
    # A line was sent under its place in the group; a voice to choose is the only one there.
    return group.said[int(clip.line) if clip.line is not None else 0]


def _line_of(clip: Clip, group: _Group) -> str | None:
    line = _said_in(clip, group).line
    return line["id"] if line else None


def _direction(line: SpokenRow | None) -> str:
    if line is None:
        return ""
    return direction_of(model_prompts.render, line["emotion"], line["intent"])


def _measured(clip: Clip) -> dict[str, object]:
    return {name: value for name, value in asdict(clip.checks).items() if value is not None}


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
