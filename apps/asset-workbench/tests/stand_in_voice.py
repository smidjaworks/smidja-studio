"""A voice server that is not one: it answers as ``SmidjaVoice`` does and makes one clip each time
its job is looked at, so a test sees a job part-way. ``speaking`` puts it behind the app's own."""

from __future__ import annotations

import threading
from dataclasses import replace

from conftest import wav_bytes
from workbench_voice import (
    Checks,
    Clip,
    DesignRequest,
    EffectsHealth,
    EffectsRequest,
    Health,
    Job,
    SpeakRequest,
    VoiceFailed,
)

from asset_workbench.services.voice_server import VoiceServer

NEW = Checks(seconds=1.5, peak_db=-3.0, loudness_db=-18.0, silence=0.1)
HEARD = replace(NEW, likeness=0.91, heard="as asked", words_wrong=0.0)

KINDS = {DesignRequest: "design", SpeakRequest: "speak", EffectsRequest: "effects"}


class StandInVoice:
    def __init__(self) -> None:
        self.asked: list[DesignRequest | SpeakRequest | EffectsRequest] = []
        self.health = Health(
            "ok",
            languages=("english",),
            speakers=("ryan", "serena"),
            effects=EffectsHealth(is_ready=True),
        )
        # Clips after which the job fails with ``fails``.
        self.fails_after: int | None = None
        self.fails = VoiceFailed("gpu.full", "the card is full")
        # Clips after which it makes no more until ``go_on`` is set.
        self.holds_after: int | None = None
        self.go_on = threading.Event()
        # The jobs it was told to stop.
        self.stopped: list[str] = []
        # What its clips are measured as.
        self.new = NEW
        self.effects_sent = 0
        self._jobs: dict[str, tuple[Job, list[Clip]]] = {}

    def check(self) -> Health:
        return self.health

    def design(self, request: DesignRequest) -> Job:
        clips = [(None, take, request.words or "a sample") for take in range(request.count)]
        return self._new(request, clips)

    def speak(self, request: SpeakRequest) -> Job:
        clips = [
            (line.id, take, line.words) for line in request.lines for take in range(request.takes)
        ]
        return self._new(request, clips)

    def effects(self, request: EffectsRequest) -> Job:
        clips = [
            (sound.id, take, sound.description)
            for sound in request.sounds
            for take in range(request.takes)
        ]
        return self._new(request, clips)

    def _new(self, request, clips) -> Job:
        self.asked.append(request)
        name = f"job-{len(self.asked)}"
        todo = [
            Clip(
                f"/v1/jobs/{name}/clips/{at}.wav",
                line,
                take,
                words,
                self.new,
                self._seed(request, at),
            )
            for at, (line, take, words) in enumerate(clips)
        ]
        job = Job(
            id=name,
            kind=KINDS[type(request)],
            state="running",
            over=False,
            ahead=0,
            total=len(todo),
            language="" if isinstance(request, EffectsRequest) else request.language,
            seed=request.seed or 7,
            clips=(),
        )
        self._jobs[name] = (job, todo)
        return job

    def _seed(self, request, at: int) -> int | None:
        return (request.seed or 7) + at if isinstance(request, EffectsRequest) else None

    def job(self, job_id: str) -> Job:
        job, todo = self._jobs[job_id]
        made = len(job.clips)
        if job.over or (made == self.holds_after and not self.go_on.is_set()):
            return job
        if made == self.fails_after:
            job = replace(job, state="failed", over=True, failed=self.fails)
        elif made < len(todo):
            job = replace(job, clips=(*job.clips, todo[made]))
        elif job.kind == "effects":
            job = replace(job, state="done", over=True)
        else:
            heard = tuple(
                replace(clip, checks=replace(HEARD, seconds=self.new.seconds)) for clip in job.clips
            )
            job = replace(job, state="done", over=True, clips=heard)
        self._jobs[job_id] = (job, todo)
        return job

    def stop(self, job_id: str) -> Job:
        self.stopped.append(job_id)
        if job_id not in self._jobs:
            raise VoiceFailed("job.missing", "there is no such job")
        job, todo = self._jobs[job_id]
        job = replace(job, state="stopped", over=True)
        self._jobs[job_id] = (job, todo)
        return job

    def sound(self, clip: Clip) -> bytes:
        """Each effect is a sound of its own, as the library keeps the same one only once."""
        if self._jobs[clip.url.split("/")[3]][0].kind != "effects":
            return wav_bytes()
        self.effects_sent += 1
        return wav_bytes(0.1 * self.effects_sent)


def speaking(monkeypatch, voice: StandInVoice | None = None) -> StandInVoice:
    """The app's voice server is a stand-in (``voice``, or a new one) from now on."""
    voice = voice or StandInVoice()
    monkeypatch.setattr(VoiceServer, "service", lambda self: voice)
    monkeypatch.setattr("asset_workbench.features.catalog.server_jobs.LOOK_S", 0.01)
    return voice
