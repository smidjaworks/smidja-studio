"""What the sound effects job of the render line does: makes the game's sounds that nobody says, each
from what is heard in it. How it goes, is stopped, held and gone on with is ``server_jobs.py``'s.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from pydantic import Field
from workbench_voice import (
    MOST_EFFECTS,
    Clip,
    Effect,
    EffectsRequest,
    Health,
    SmidjaVoice,
    VoiceFailed,
)
from workbench_voice import Job as VoiceJob

from sprite_workbench.web.errors import Invalid

from ...catalog.repository import CatalogRepository
from ...jobs.voice_turn import EFFECT
from .server_jobs import (
    Begun,
    Item,
    ServerJobs,
    TakeKept,
    measured,
    parsed_as,
    refused,
)
from .sound_service import HeardRow, SoundService
from .voice_files import EFFECTS

# What the voice server takes in one request.
MOST_SOUNDS = MOST_EFFECTS
MOST_TAKES = 4


class EffectJob(Begun):
    """Sounds to make by their ids, each so many times, and the takes made already."""

    sounds: list[str] = Field(min_length=1, max_length=MOST_SOUNDS)
    takes: int = Field(3, ge=1, le=MOST_TAKES)
    # Take the silence off both ends, so a take can be shorter than was asked.
    trim: bool = True


@dataclass(frozen=True)
class _Group:
    """What one request to the server makes: some sounds, by their ids, so many times."""

    takes: int
    trim: bool
    sounds: Mapping[str, HeardRow]


def refused_effect(failed: VoiceFailed) -> Invalid:
    """What the voice server said no to effects with, in the workbench's codes."""
    match failed.code:
        case "gpu.full":
            return Invalid(
                "sound.gpu_full",
                "the sound effects model does not fit on the graphics card beside what is on it",
            )
        case "model.missing":
            return Invalid(
                "sound.model_missing",
                "the voice server has not downloaded its sound effects model: run smidja-voice"
                " fetch --effects there",
            )
        case _:
            return refused(failed)


def check_makes_effects(health: Health) -> None:
    """Refuse when the voice server, as it is now, would make no effect."""
    if health.status == "down":
        raise refused(VoiceFailed("unreachable", health.detail or "it is not running"))
    if health.effects is None:
        raise Invalid(
            "sound.server_old",
            "this voice server is too old to make sound effects: update smidja-voice",
        )
    if not health.effects.is_ready:
        raise refused_effect(VoiceFailed("model.missing", ", ".join(health.effects.missing)))


class SoundJobs(ServerJobs[EffectJob, _Group]):
    """The sound effects jobs of the game ``studio``."""

    DOING: ClassVar[Mapping[str, str]] = {EFFECT: "making sounds"}

    def _parsed(self, kind: str, body: dict[str, object]) -> EffectJob:
        assert kind == EFFECT, kind
        return parsed_as(EffectJob, body)

    def _groups(self, asked: EffectJob) -> list[_Group]:
        with self._app.catalog_db.for_folder(self._folder).reading() as session:
            service = SoundService(None if session is None else CatalogRepository(session))
            sounds = service.to_make(asked.sounds)
        made = [one.line for one in asked.made_takes]
        left: dict[int, dict[str, HeardRow]] = {}
        for sound in sounds:
            if (takes := asked.takes - made.count(sound["id"])) > 0:
                left.setdefault(takes, {})[sound["id"]] = sound
        return [_Group(takes, asked.trim, some) for takes, some in left.items()]

    def _items(self, group: _Group) -> list[Item]:
        return [
            Item(
                line=sound["id"],
                who=sound["character"] or "",
                words=sound["description"],
                status="queued",
                take=None,
            )
            for sound in group.sounds.values()
            for _ in range(group.takes)
        ]

    def _ask(self, service: SmidjaVoice, group: _Group, seed: int | None) -> VoiceJob:
        sounds = tuple(
            Effect(sound["id"], sound["description"], sound["seconds"])
            for sound in group.sounds.values()
        )
        return service.effects(EffectsRequest(sounds, group.takes, seed, group.trim))

    def _line_of(self, clip: Clip, group: _Group) -> str | None:
        return clip.line

    def _file_of(self, clip: Clip, group: _Group, take_id: str) -> Path:
        return self._folder / EFFECTS / f"{clip.line}-{take_id}.wav"

    def _set_down(self, repo: CatalogRepository, clip: Clip, group: _Group, take: TakeKept) -> bool:
        sound = group.sounds[str(clip.line)]
        return repo.add_sound_take(
            {
                "id": take.id,
                "sound_id": sound["id"],
                "description": sound["description"],
                "asked_seconds": sound["seconds"],
                "seconds": clip.checks.seconds,
                "file": take.file,
                "seed": take.seed,
                "checks": measured(clip),
            }
        )

    def _measured(self, repo: CatalogRepository, take_id: str, checks: dict[str, object]) -> None:
        """An effect is measured whole as it is made: nobody listens to it for words afterwards."""

    def _refused(self, failed: VoiceFailed) -> Invalid:
        return refused_effect(failed)


def label_of_sounds(sounds: Sequence[HeardRow]) -> str:
    """How the line lists a job: the one sound it makes, or whose and how many."""
    whose = {sound["character"] for sound in sounds}
    first = sounds[0]
    what = first["name"] if len(sounds) == 1 else f"{len(sounds)} sounds"
    return f"{first['character']} · {what}" if len(whose) == 1 and first["character"] else what
