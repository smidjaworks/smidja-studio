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
    Processed,
    Processing,
    SpeakRequest,
    VoiceFailed,
)

from asset_workbench.services.voice_server import VoiceServer

NEW = Checks(seconds=1.5, peak_db=-3.0, loudness_db=-18.0, silence=0.1)
HEARD = replace(NEW, likeness=0.91, heard="as asked", words_wrong=0.0)

# What an effect is before it is processed, with whose it is after it.
ORIGINAL = b"RIFF as the model made it "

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
        # What it was asked to process anew, and what it says no to that with.
        self.processed: list[tuple[bytes, Processing]] = []
        self.no_processing: VoiceFailed | None = None
        self.original_level = -31.5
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
                self._original(request, name, at),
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

    def _original(self, request, name: str, at: int) -> str | None:
        is_effect = isinstance(request, EffectsRequest)
        return f"/v1/jobs/{name}/clips/{at}/original.wav" if is_effect else None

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

    def original(self, clip: Clip) -> bytes:
        return ORIGINAL + str(clip.original).encode()

    def process(self, sound: bytes, processing: Processing) -> Processed:
        """Each time another sound, told by its length from any it made."""
        if self.no_processing is not None:
            raise self.no_processing
        if processing == Processing(trim=False, loop=False, fade_in=0, fade_out=0):
            return Processed(sound, replace(self.new, level_db=self.original_level))
        self.processed.append((sound, processing))
        checks = replace(self.new, seconds=0.7, level_db=processing.level)
        return Processed(wav_bytes(5 + 0.1 * len(self.processed)), checks)


def speaking(monkeypatch, voice: StandInVoice | None = None) -> StandInVoice:
    """The app's voice server is a stand-in (``voice``, or a new one) from now on."""
    voice = voice or StandInVoice()
    monkeypatch.setattr(VoiceServer, "service", lambda self: voice)
    monkeypatch.setattr("asset_workbench.features.catalog.server_jobs.LOOK_S", 0.01)
    return voice
