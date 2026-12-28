"""Voices for characters, directed lines in them and sound effects, asked of smidja-voice.

``SmidjaVoice`` starts a design, a set of lines or a set of effects and answers a ``Job``; the host asks for it until
it is ``over`` and keeps its clips. Standard library only: the host keeps the key and the voices,
and says no in its own words.
"""

from __future__ import annotations

from .service import (
    ALIKE,
    LEAST_SECONDS,
    MOST_CANDIDATES,
    MOST_EFFECTS,
    MOST_LINES,
    MOST_SECONDS,
    MOST_TAKES,
    MOST_WORDS,
    Checks,
    Clip,
    DesignRequest,
    Effect,
    EffectsHealth,
    EffectsRequest,
    Health,
    Job,
    Kind,
    Line,
    SpeakRequest,
    State,
    Status,
    Voice,
    VoiceFailed,
)
from .smidja import ADDRESS, SmidjaVoice

__all__ = [
    "ADDRESS",
    "ALIKE",
    "LEAST_SECONDS",
    "MOST_CANDIDATES",
    "MOST_EFFECTS",
    "MOST_LINES",
    "MOST_SECONDS",
    "MOST_TAKES",
    "MOST_WORDS",
    "Checks",
    "Clip",
    "DesignRequest",
    "Effect",
    "EffectsHealth",
    "EffectsRequest",
    "Health",
    "Job",
    "Kind",
    "Line",
    "SmidjaVoice",
    "SpeakRequest",
    "State",
    "Status",
    "Voice",
    "VoiceFailed",
]
