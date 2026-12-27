"""Voices for characters and directed lines in them, asked of smidja-voice.

``SmidjaVoice`` starts a design or a set of lines and answers a ``Job``; the host asks for it until
it is ``over`` and keeps its clips. Standard library only: the host keeps the key and the voices,
and says no in its own words.
"""

from __future__ import annotations

from .service import (
    ALIKE,
    MOST_CANDIDATES,
    MOST_LINES,
    MOST_TAKES,
    MOST_WORDS,
    Checks,
    Clip,
    DesignRequest,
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
    "MOST_CANDIDATES",
    "MOST_LINES",
    "MOST_TAKES",
    "MOST_WORDS",
    "Checks",
    "Clip",
    "DesignRequest",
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
