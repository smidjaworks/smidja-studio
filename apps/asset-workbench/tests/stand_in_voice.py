"""A voice server that is not one: it answers as ``SmidjaVoice`` does and makes one clip each time
its job is looked at, so a test sees a job part-way. ``speaking`` puts it behind the app's own."""

from __future__ import annotations

import threading
from dataclasses import replace

from conftest import wav_bytes
from workbench_voice import Checks, Clip, DesignRequest, Health, Job, SpeakRequest, VoiceFailed

from asset_workbench.services.voice_server import VoiceServer

NEW = Checks(seconds=1.5, peak_db=-3.0, loudness_db=-18.0, silence=0.1)
HEARD = replace(NEW, likeness=0.91, heard="as asked", words_wrong=0.0)


class StandInVoice:
    def __init__(self) -> None:
        self.asked: list[DesignRequest | SpeakRequest] = []
        self.health = Health("ok", languages=("english",), speakers=("ryan", "serena"))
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

    def _new(self, request, clips) -> Job:
        self.asked.append(request)
        name = f"job-{len(self.asked)}"
        todo = [
            Clip(f"/v1/jobs/{name}/clips/{at}.wav", line, take, words, self.new)
            for at, (line, take, words) in enumerate(clips)
        ]
        job = Job(
            id=name,
            kind="design" if isinstance(request, DesignRequest) else "speak",
            state="running",
            over=False,
            ahead=0,
            total=len(todo),
            language=request.language,
            seed=request.seed or 7,
            clips=(),
        )
        self._jobs[name] = (job, todo)
        return job

    def job(self, job_id: str) -> Job:
        job, todo = self._jobs[job_id]
        made = len(job.clips)
        if job.over or (made == self.holds_after and not self.go_on.is_set()):
            return job
        if made == self.fails_after:
            job = replace(job, state="failed", over=True, failed=self.fails)
        elif made < len(todo):
            job = replace(job, clips=(*job.clips, todo[made]))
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
        return wav_bytes()


def speaking(monkeypatch, voice: StandInVoice | None = None) -> StandInVoice:
    """The app's voice server is a stand-in (``voice``, or a new one) from now on."""
    voice = voice or StandInVoice()
    monkeypatch.setattr(VoiceServer, "service", lambda self: voice)
    monkeypatch.setattr("asset_workbench.features.catalog.voice_jobs.LOOK_S", 0.01)
    return voice
