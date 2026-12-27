"""What stands of the voices: who speaks for whom, and where each line is.

Worked out from the rows every time, never stored. A line is ``none`` (nobody to say it: no
voice, or none in its language yet), ``to_record``, ``to_pick`` (takes that fit it, none of them picked),
``ready`` or ``stale``: its words, its direction or the voice changed after what it has was
recorded.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Literal, TypedDict

from ...catalog.repository.voices import (
    MAX_SPOKEN,
    CharacterVoices,
    SpokenRow,
    TakeRow,
    VoiceRow,
)
from ...model_prompts import Render

State = Literal["none", "to_record", "to_pick", "ready", "stale"]
Why = Literal["no_voice", "no_sample", "too_long", "words", "direction", "voice"]
STATES: tuple[State, ...] = ("none", "to_record", "to_pick", "ready", "stale")

SAMPLE, SPEAKER = "take:", "speaker:"
ENGLISH, JAPANESE, CHINESE = "english", "japanese", "chinese"
# The languages the page offers, English first; the voice server may know more.
LANGUAGES = (ENGLISH, JAPANESE, CHINESE)

_KANA = re.compile(r"[\u3040-\u30ff\uff66-\uff9f]")
_HAN = re.compile(r"[\u3400-\u9fff]")


class Speaks(TypedDict):
    """Whose voice a character has: its own, or while it has none its base's (``follows``)."""

    voice: VoiceRow | None
    follows: str | None


class LineState(TypedDict):
    id: str
    state: State
    # What keeps it from being recorded, or what changed since it was.
    why: list[Why]
    language: str
    # Who would say it now, as a take's ``spoken_by`` has it; empty with nobody.
    spoken_by: str


def words_of(text: str) -> str:
    return " ".join(text.split())


def han_reads_as(lines: Iterable[SpokenRow]) -> str:
    """What a line in Han characters alone is in: Japanese where any line has kana."""
    return JAPANESE if any(_KANA.search(line["words"]) for line in lines) else CHINESE


def language_of(words: str, han: str = CHINESE) -> str:
    """The language a line is written in, read off its letters."""
    if _KANA.search(words):
        return JAPANESE
    return han if _HAN.search(words) else ENGLISH


def speaks(
    character_id: str, bases: Mapping[str, str | None], voices: Mapping[str, CharacterVoices]
) -> Speaks:
    """Whose voice ``character_id`` speaks with; ``bases`` has every character's base."""
    own = (voices.get(character_id) or {"now": None})["now"]
    base = bases.get(character_id)
    if own is not None or base is None:
        return {"voice": own, "follows": None}
    held = (voices.get(base) or {"now": None})["now"]
    return {"voice": held, "follows": base if held is not None else None}


def spoken_by(voice: VoiceRow | None, language: str) -> str:
    """Who says a line in ``language``, as a take's ``spoken_by`` has it; "" with nobody."""
    if voice is None:
        return ""
    if voice["speaker"]:
        return SPEAKER + voice["speaker"]
    sample = voice["samples"].get(language)
    return SAMPLE + sample if sample else ""


def changed(line: SpokenRow, says: str, take: TakeRow) -> list[Why]:
    """What of ``line`` is no longer what ``take`` was recorded from."""
    found: list[Why] = []
    if words_of(take["words"]) != words_of(line["words"]):
        found.append("words")
    if (take["emotion"], take["intent"]) != (line["emotion"], line["intent"]):
        found.append("direction")
    if take["spoken_by"] != says:
        found.append("voice")
    return found


def state_of(
    line: SpokenRow, voice: VoiceRow | None, takes: Sequence[TakeRow], han: str
) -> LineState:
    """Where ``line`` is, said by ``voice``, with its ``takes``."""
    language = language_of(line["words"], han)
    says = spoken_by(voice, language)
    live = [take for take in takes if not take["dropped"]]

    def stands(state: State, *why: Why) -> LineState:
        return {
            "id": line["id"],
            "state": state,
            "why": list(why),
            "language": language,
            "spoken_by": says,
        }

    if voice is None:
        return stands("none", "no_voice")
    if not says:
        return stands("none", "no_sample")
    if len(line["words"]) > MAX_SPOKEN:
        return stands("none", "too_long")
    if not live:
        return stands("to_record")
    differs = {take["id"]: changed(line, says, take) for take in live}
    picked = [take["id"] for take in live if take["picked"]]
    fitting = {take_id for take_id, why in differs.items() if not why}
    # What fits waits to be heard also while an older take, which no longer does, is in use.
    if fitting and not fitting.intersection(picked):
        return stands("to_pick")
    why: list[Why] = [w for take_id in picked or differs for w in differs[take_id]]
    return stands("stale", *dict.fromkeys(why)) if why else stands("ready")


def _sentence(text: str) -> str:
    text = words_of(text).rstrip(".")
    return text[:1].upper() + text[1:]


def direction_of(prompts: Render, emotion: str, intent: str) -> str:
    """How a line is said, as the voice server is told it; "" for a plain one."""
    if emotion and intent:
        return prompts("voice.direction", emotion=_sentence(emotion), intent=_sentence(intent))
    if emotion:
        return prompts("voice.direction.emotion", emotion=_sentence(emotion))
    return prompts("voice.direction.intent", intent=_sentence(intent)) if intent else ""
