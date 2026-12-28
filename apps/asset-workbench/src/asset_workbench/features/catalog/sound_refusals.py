"""What the voice server says no to sound effects with, in the workbench's codes."""

from __future__ import annotations

from workbench_voice import Health, VoiceFailed

from sprite_workbench.web.errors import Invalid

from .server_jobs import refused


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
