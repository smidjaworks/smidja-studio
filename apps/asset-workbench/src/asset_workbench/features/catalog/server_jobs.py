"""What a job of the render line does when the voice server makes the sounds: voices and lines
(``voice_jobs.py``), effects (``sound_jobs.py``).

A job reads the catalog as its turn comes, asks the server, and keeps each take the moment it is
made: the wav in the game's folder, the row in the catalog. So one that is stopped, or cut off by a
restart, loses nothing, and goes on with what is left. What the server finds in the takes once they
are all made is written onto them then.

The server knows nothing of a pause: a paused job has it stop after what it is on, which gives the
graphics card back, and asks for the rest once it goes on. A job that ends any other way than done
stops the server's too, so it never works for nobody.
"""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import ClassVar, Generic, Literal, Protocol, TypedDict, TypeVar, cast

from pydantic import BaseModel, Field, ValidationError
from workbench_voice import Checks, Clip, SmidjaVoice, VoiceFailed
from workbench_voice import Job as VoiceJob

from sprite_workbench.web.errors import Invalid
from workbench_audit import audited
from workbench_fs import write_atomic_bytes

from ...catalog.db.base import new_id
from ...catalog.repository import CatalogRepository
from ...jobs.voice_turn import LEFT_JOB
from ...services.catalog_database import GameDatabase
from ...services.comfy_service import ComfyService
from ...services.progress import Job, ProgressBoard
from ...services.saves import SaveFlow
from ...services.voice_server import VoiceServer
from ...stored_paths import to_stored

log = logging.getLogger(__name__)
# How often a job of the server's is looked at.
LOOK_S = 0.4
# How long a job told to stop is waited for: it ends after what it is on.
STOP_S = 120.0
SEED_LIMIT = 2**31


class Made(BaseModel):
    """A take the job made before it was cut off (``jobs/voice_turn.py`` ``MadeTake``)."""

    line: str | None
    take: str


class Begun(BaseModel):
    """What the line writes into a job's body once it was cut off (``jobs/voice_turn.py``); never
    asked for in a request."""

    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)
    made_takes: list[Made] = Field(default_factory=list)
    # The server's own job, when a restart cut this one off: it may be recording still.
    left_job: str | None = None


# How a job, or the part of it the server was asked for, ended.
Ended = Literal["done", "stopped", "held"]


class _App(Protocol):
    """What of the app's state a voice job uses."""

    comfy: ComfyService
    progress: ProgressBoard
    voice_server: VoiceServer
    catalog_db: GameDatabase
    save_flow: SaveFlow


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


# What a job was asked for, and what one request to the server makes of it.
AskedT = TypeVar("AskedT", bound=Begun)
GroupT = TypeVar("GroupT")
BodyT = TypeVar("BodyT", bound=BaseModel)


@dataclass(frozen=True)
class Fetched:
    """What is kept of a clip, by the file each goes in, and how loud it was before any processing,
    for one that is processed."""

    files: Mapping[Path, bytes]
    original_level_db: float | None = None


@dataclass(frozen=True)
class TakeKept:
    """A take whose file is written: its id, the file as ``stored_paths`` keeps it, its seed, and
    how loud it was before any processing."""

    id: str
    file: str
    seed: int
    original_level_db: float | None = None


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


class ServerJobs(ABC, Generic[AskedT, GroupT]):
    """Some of the voice server's jobs of the game ``studio``, for the render line to run. A kind of
    work says what is asked for in groups, each one request, and how a clip becomes a take."""

    # What a job of each kind is doing, for its board.
    DOING: ClassVar[Mapping[str, str]]

    def __init__(self, state: _App, studio: _Game) -> None:
        self._app = state
        self._folder = Path(studio.folder)

    # ---- a kind of work's own -----------------------------------------------------------

    @abstractmethod
    def _parsed(self, kind: str, body: dict[str, object]) -> AskedT: ...

    @abstractmethod
    def _groups(self, asked: AskedT) -> list[GroupT]:
        """What is left to ask the server for; refuses what cannot be done."""

    @abstractmethod
    def _items(self, group: GroupT) -> list[Item]:
        """The takes a group is to become, none of them made yet."""

    @abstractmethod
    def _ask(self, service: SmidjaVoice, group: GroupT, seed: int | None) -> VoiceJob: ...

    @abstractmethod
    def _line_of(self, clip: Clip, group: GroupT) -> str | None:
        """What a clip is a take of, as its ``Item`` says it."""

    @abstractmethod
    def _file_of(self, clip: Clip, group: GroupT, take_id: str) -> Path: ...

    @abstractmethod
    def _set_down(self, repo: CatalogRepository, clip: Clip, group: GroupT, take: TakeKept) -> bool:
        """Write a take's row; False when what it is of was taken out meanwhile."""

    @abstractmethod
    def _measured(
        self, repo: CatalogRepository, take_id: str, checks: dict[str, object]
    ) -> None: ...

    def _fetched(self, service: SmidjaVoice, clip: Clip, file: Path) -> Fetched:
        """What is kept of a clip: its sound as ``file``, and what else belongs beside it."""
        return Fetched({file: service.sound(clip)})

    def _ended(self, asked: AskedT) -> None:
        """What is left to do once every take that will be made is."""

    def _refused(self, failed: VoiceFailed) -> Invalid:
        return refused(failed)

    # ---- asking ----------------------------------------------------------------------

    def validate(self, kind: str, body: dict[str, object]) -> None:
        """Refuse now what could not be done when its turn came."""
        self._groups(self._parsed(kind, body))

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
        asked = self._parsed(kind, body)
        groups = self._groups(asked)
        items = [item for group in groups for item in self._items(group)]
        with self._app.progress.job(entry_id, self.DOING[kind], total=len(items)) as watch:
            watch.set_items([{"index": at, **item} for at, item in enumerate(items)])
            told = Told(watch, cast("Callable[..., None]", keep), asked.made_takes)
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
            self._ended(asked)
        return {"takes": [one.take for one in told.made], "stopped": ended != "done"}

    def _did_all(self, groups: Sequence[GroupT], seed: int | None, told: Told) -> Ended:
        if groups:
            self._app.comfy.let_go_of_memory()
        for group in groups:
            # A seed gives the same take again, so what is made after another gets the next one.
            own = None if seed is None else (seed + len(told.made)) % SEED_LIMIT
            ended = self._did(group, own, told)
            if ended != "done":
                return ended
        return "done"

    def _did(self, group: GroupT, seed: int | None, told: Told) -> Ended:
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
            raise self._refused(failed) from None

    def _follow(self, service: SmidjaVoice, job: VoiceJob, group: GroupT, told: Told) -> Ended:
        kept: dict[str, str | None] = {}
        ended: Ended | None = None
        until = 0.0
        while True:
            for clip in job.clips:
                if clip.url not in kept:
                    seed = job.seed if clip.seed is None else clip.seed
                    kept[clip.url] = self._keep(service, clip, group, seed)
                    told.made_one(kept[clip.url], self._line_of(clip, group))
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

    def _keep(self, service: SmidjaVoice, clip: Clip, group: GroupT, seed: int) -> str | None:
        """One clip as a take of the game's: its file, then its row. None, with neither, when
        what it is of was taken out meanwhile."""
        take = TakeKept(new_id(), "", seed)
        file = self._file_of(clip, group, take.id)
        fetched = self._fetched(service, clip, file)
        file.parent.mkdir(parents=True, exist_ok=True)
        stored = to_stored(file, self._folder)
        take = TakeKept(take.id, stored, seed, fetched.original_level_db)
        is_kept = False
        try:
            for each, sound in fetched.files.items():
                write_atomic_bytes(each, sound)
            with self._app.catalog_db.for_folder(self._folder).writing() as session:
                is_kept = self._set_down(CatalogRepository(session), clip, group, take)
        finally:
            if not is_kept:
                for each in fetched.files:
                    each.unlink(missing_ok=True)
        return take.id if is_kept else None

    def _measure(self, clips: Iterable[Clip], kept: dict[str, str | None]) -> None:
        with self._app.catalog_db.for_folder(self._folder).writing() as session:
            repo = CatalogRepository(session)
            for clip in clips:
                if (take_id := kept.get(clip.url)) is not None:
                    self._measured(repo, take_id, measured(clip))


class Told:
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


def parsed_as(model: type[BodyT], body: dict[str, object]) -> BodyT:
    """A job's body as ``model``; refused by the first field that is wrong."""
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


def measured(clip: Clip) -> dict[str, object]:
    return checks_said(clip.checks)


def checks_said(checks: Checks) -> dict[str, object]:
    """What was measured, as a take's row keeps it."""
    return {name: value for name, value in asdict(checks).items() if value is not None}
