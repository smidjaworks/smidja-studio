"""What a host says to a voice service and hears back, in smidja-voice's own words.

The names, limits and codes are its contract's (``api/openapi.yaml`` in its repo; the tests keep a
copy and hold this module to it). Another voice model is taken in there, behind the same contract,
so there is no list of providers here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Kind = Literal["design", "speak", "effects"]
State = Literal["waiting", "running", "checking", "done", "failed", "stopped"]
Status = Literal["ok", "degraded", "down"]

# A voice's likeness to its sample under this may be somebody else's.
ALIKE = 0.5
MOST_LINES = 500
MOST_TAKES = 8
MOST_CANDIDATES = 8
MOST_WORDS = 1000
MOST_EFFECTS = 100
# How long an effect may be asked for.
LEAST_SECONDS = 0.5
MOST_SECONDS = 30.0
# What an effect's processing takes: seconds of a fade, and dB of its level.
LONGEST_FADE = 10.0
QUIETEST = -40.0
LOUDEST = -6.0


class VoiceFailed(Exception):
    """The service said no, or nothing. ``code`` is the contract's (``speaker.unknown``,
    ``gpu.full``) or one of ``unreachable``, ``timeout`` and ``unreadable`` when there was no
    answer to read; ``why`` is a sentence for a person, ``params`` the values it speaks of."""

    def __init__(self, code: str, why: str, params: dict[str, object] | None = None) -> None:
        super().__init__(why)
        self.code = code
        self.why = why
        self.params = params or {}


@dataclass(frozen=True)
class Voice:
    """Who speaks: a kept clip of a designed voice (a WAV's bytes) or a built-in speaker's name."""

    sample: bytes | None = field(default=None, repr=False)
    speaker: str | None = None

    def __post_init__(self) -> None:
        if (self.sample is None) == (self.speaker is None):
            raise ValueError("a voice is a sample or a speaker, one of the two")


@dataclass(frozen=True)
class Line:
    """One line to say. ``id`` is the host's own; ``direction`` is how it is said, in English."""

    id: str
    words: str
    direction: str = ""


@dataclass(frozen=True)
class DesignRequest:
    """Candidates for a voice. ``words`` may be left out in English only."""

    description: str
    words: str | None = None
    language: str = "english"
    count: int = 3
    seed: int | None = None
    check_words: bool = True


@dataclass(frozen=True)
class SpeakRequest:
    """Lines in one voice and one language, each said ``takes`` times."""

    voice: Voice
    lines: tuple[Line, ...]
    language: str = "english"
    takes: int = 1
    seed: int | None = None
    check_words: bool = True


@dataclass(frozen=True)
class Processing:
    """What is done to an effect once it is made; what is None is left to the service. ``trim`` takes
    the silence off both ends, ``loop`` blends the end into the start, the fades are seconds, and
    ``level`` is how loud it is to be, in dB (``Checks.level_db``)."""

    trim: bool | None = None
    loop: bool | None = None
    fade_in: float | None = None
    fade_out: float | None = None
    level: float | None = None


@dataclass(frozen=True)
class Effect:
    """One sound nobody says. ``id`` is the host's own, the clip's ``line``; ``description`` is what
    is heard, in English or Chinese, without its length."""

    id: str
    description: str
    seconds: float = 3.0
    processing: Processing = Processing()


@dataclass(frozen=True)
class EffectsRequest:
    """Sounds, each made ``takes`` times."""

    sounds: tuple[Effect, ...]
    takes: int = 1
    seed: int | None = None


@dataclass(frozen=True)
class Checks:
    """What was measured in a clip. None: not measured (yet), or it says nothing for this clip."""

    seconds: float
    peak_db: float
    loudness_db: float
    silence: float
    likeness: float | None = None
    heard: str | None = None
    words_wrong: float | None = None
    # How loud an effect is heard to be, whatever its length: ``Processing.level`` as measured.
    level_db: float | None = None


@dataclass(frozen=True)
class Processed:
    """A sound processed anew: its WAV, and what was measured in it."""

    sound: bytes = field(repr=False)
    checks: Checks


@dataclass(frozen=True)
class Clip:
    """A clip that is made. ``line`` is its line's id or its effect's, None for a candidate of a
    design; ``words`` is what was said, or the effect's description. ``seed`` is an effect's own:
    asked for alone with it, the same one is made again. ``original`` is where an effect is as the
    model made it, before any processing. None: the service does not say."""

    url: str
    line: str | None
    take: int
    words: str
    checks: Checks
    seed: int | None = None
    original: str | None = None


@dataclass(frozen=True)
class Job:
    """A job as it is now. ``over``: nothing more will change; ``failed``: why, once it failed. The
    ``language`` of effects is empty."""

    id: str
    kind: Kind
    state: State
    over: bool
    ahead: int
    total: int
    language: str
    seed: int
    clips: tuple[Clip, ...]
    failed: VoiceFailed | None = None


@dataclass(frozen=True)
class EffectsHealth:
    """Whether the service can make effects, whose model is downloaded apart from the voices'
    (``missing``); ``longest`` is the most seconds of one."""

    is_ready: bool
    missing: tuple[str, ...] = ()
    longest: float = MOST_SECONDS


@dataclass(frozen=True)
class Health:
    """Whether the service can speak: ``degraded`` while a model is not downloaded (``missing``),
    ``down`` when it does not answer; ``detail`` says it in a few words. ``effects`` is None for a
    service that knows none: one from before 0.2.0."""

    status: Status
    detail: str = ""
    missing: tuple[str, ...] = ()
    languages: tuple[str, ...] = ()
    speakers: tuple[str, ...] = ()
    loaded: str | None = None
    waiting: int = 0
    effects: EffectsHealth | None = None
