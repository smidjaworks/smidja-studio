"""What the sound effects job of the render line does: makes sounds for a character's actions, each
from what is heard in it. How it goes, is stopped, held and gone on with is ``server_jobs.py``'s.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, Field
from workbench_voice import (
    LEAST_SECONDS,
    MOST_SECONDS,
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
from ...catalog.repository.sound_takes import MAX_HEARD
from ...jobs.voice_turn import EFFECT
from .server_jobs import (
    SEED_LIMIT,
    Begun,
    Item,
    ServerJobs,
    TakeKept,
    measured,
    parsed_as,
    refused,
)
from .sound_service import Action, SoundService
from .voice_files import EFFECTS

MOST_SOUNDS = 40
MOST_TAKES = 4
MAX_NAME = 48


class ActionBody(BaseModel):
    """What a sound is for, one of the two: an animation by its type, or a name the game calls it."""

    anim_type_id: str | None = Field(None, min_length=1, max_length=40)
    voice: str | None = Field(None, min_length=1, max_length=MAX_NAME)

    def action(self) -> Action:
        return {"anim_type_id": self.anim_type_id, "voice": self.voice}


class SoundAsked(ActionBody):
    # What is heard, without its length.
    description: str = Field(min_length=1, max_length=MAX_HEARD, pattern=r"\S")
    seconds: float = Field(1.0, ge=LEAST_SECONDS, le=MOST_SECONDS)


class EffectBody(BaseModel):
    """Sounds for the actions of one character, each made so many times."""

    character_id: str = Field(min_length=1, max_length=40)
    sounds: list[SoundAsked] = Field(min_length=1, max_length=MOST_SOUNDS)
    takes: int = Field(3, ge=1, le=MOST_TAKES)
    # Take the silence off both ends, so a take can be shorter than was asked.
    trim: bool = True
    seed: int | None = Field(None, ge=0, lt=SEED_LIMIT)


class EffectJob(EffectBody, Begun):
    """Sounds to make, and the takes made already, by the sound's place in ``sounds``."""


@dataclass(frozen=True)
class _Group:
    """What one request to the server makes: some of the sounds, by their place, so many times."""

    character_id: str
    who: str
    takes: int
    trim: bool
    sounds: Mapping[str, SoundAsked]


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
            who = service.who_is(asked.character_id)
            service.named(sound.action() for sound in asked.sounds)
        made = [one.line for one in asked.made_takes]
        left: dict[int, dict[str, SoundAsked]] = {}
        for at, sound in enumerate(asked.sounds):
            if (takes := asked.takes - made.count(str(at))) > 0:
                left.setdefault(takes, {})[str(at)] = sound
        return [
            _Group(asked.character_id, who, takes, asked.trim, sounds)
            for takes, sounds in left.items()
        ]

    def _items(self, group: _Group) -> list[Item]:
        return [
            Item(line=at, who=group.who, words=sound.description, status="queued", take=None)
            for at, sound in group.sounds.items()
            for _ in range(group.takes)
        ]

    def _ask(self, service: SmidjaVoice, group: _Group, seed: int | None) -> VoiceJob:
        sounds = tuple(
            Effect(at, " ".join(sound.description.split()), sound.seconds)
            for at, sound in group.sounds.items()
        )
        return service.effects(EffectsRequest(sounds, group.takes, seed, group.trim))

    def _line_of(self, clip: Clip, group: _Group) -> str | None:
        return clip.line

    def _file_of(self, clip: Clip, group: _Group, take_id: str) -> Path:
        return self._folder / EFFECTS / f"{group.character_id}-{take_id}.wav"

    def _set_down(self, repo: CatalogRepository, clip: Clip, group: _Group, take: TakeKept) -> bool:
        sound = group.sounds[str(clip.line)]
        return repo.add_sound_take(
            {
                "id": take.id,
                "character_id": group.character_id,
                "anim_type_id": sound.anim_type_id,
                "voice": " ".join(sound.voice.split()) if sound.voice else None,
                "description": " ".join(sound.description.split()),
                "asked_seconds": sound.seconds,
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


def label_of_sounds(who: str, sounds: int) -> str:
    """How the line lists a job: whose sounds, and how many."""
    return f"{who} · {sounds} {'sound' if sounds == 1 else 'sounds'}"
