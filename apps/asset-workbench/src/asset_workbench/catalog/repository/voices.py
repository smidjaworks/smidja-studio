"""The characters' voices, their named lines and the takes, as rows (``catalog/db/voice.py``).

Mixed into ``CatalogRepository``. What a line's state is, and who speaks for whom, is worked out
from these in ``features/catalog/voice_lines.py``; nothing here decides it.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import NotRequired, TypedDict, cast

from sqlalchemy import literal_column
from sqlmodel import col, delete, select

from sprite_workbench.web.errors import Exists, Invalid

from ..db import (
    Act,
    Character,
    Dialog,
    DialogLine,
    Quest,
    QuestStep,
    Voice,
    VoiceLine,
    VoiceSample,
    VoiceTake,
)
from ..db.base import now
from .part import RepositoryPart
from .story import MAX_EXPRESSION, MAX_INTENT, within

MAX_LINE_NAME = 48
# What the voice server takes of one line.
MAX_SPOKEN = 1000
MAX_DESCRIPTION = 1000
# How many lines a character has beside the story's.
MAX_NAMED = 400


class VoiceRow(TypedDict):
    """A voice: its description or built-in speaker, and the take it speaks each language from."""

    id: str
    description: str
    speaker: str | None
    since: str
    samples: dict[str, str]


class CharacterVoices(TypedDict):
    """The voice a character has, and the one before it."""

    now: VoiceRow | None
    before: VoiceRow | None


class TakeRow(TypedDict):
    id: str
    character_id: str
    line_id: str | None
    script_id: str | None
    language: str
    file: str
    library_id: str | None
    picked: bool
    dropped: bool
    words: str
    emotion: str
    intent: str
    description: str
    spoken_by: str
    voice_id: str | None
    seed: int | None
    seconds: float
    checks: dict[str, object]
    created: str


class SpokenRow(TypedDict):
    """A line a character says: a named one, or a row of a dialog's script."""

    id: str
    character_id: str
    # The name the game calls it by; empty for a script line.
    name: str
    dialog_id: str | None
    dialog: str
    words: str
    emotion: str
    intent: str


class NamedLineSent(TypedDict):
    """A named line to make (``character_id``, ``name`` and ``words`` needed) or, by its ``id``, to
    change, keeping what is left out."""

    id: NotRequired[str]
    character_id: NotRequired[str]
    name: NotRequired[str]
    words: NotRequired[str]
    emotion: NotRequired[str]
    intent: NotRequired[str]


class NewTake(TypedDict):
    id: str
    character_id: str
    line_id: str | None
    script_id: str | None
    language: str
    file: str
    words: str
    emotion: str
    intent: str
    description: str
    spoken_by: str
    voice_id: str | None
    seed: int | None
    seconds: float
    checks: dict[str, object]


def _voice_row(voice: Voice, samples: dict[str, str]) -> VoiceRow:
    return {
        "id": voice.id,
        "description": voice.description,
        "speaker": voice.speaker,
        "since": voice.created,
        "samples": samples,
    }


def _take_row(take: VoiceTake) -> TakeRow:
    return cast("TakeRow", take.model_dump())


def _one_line(value: object, most: int, what: str) -> str:
    return within(" ".join(str(value or "").split()), most, what)


def _emotion(value: object) -> str:
    return _bracketed(_one_line(value, MAX_EXPRESSION, "an emotion"), ",()")


def _intent(value: object) -> str:
    return _bracketed(_one_line(value, MAX_INTENT, "an intent"), "()")


def _bracketed(said: str, marks: str) -> str:
    """``said``, when it reads back as it is from the bracket the script writes it in: ``Ember
    (sly, wants her gone): Hello.``"""
    if any(mark in said for mark in marks):
        raise Invalid(
            "voice.direction_marks",
            "an emotion holds no comma or bracket and an intent no bracket: the script writes"
            " them as (emotion, intent)",
        )
    return said


class VoiceRepository(RepositoryPart):
    """The voices' part of the catalog repository (a mixin; see the module)."""

    def every_character(self) -> list[Character]:
        return list(self._s.exec(select(Character)).all())

    # ---- voices ----------------------------------------------------------------------

    def voices(self) -> dict[str, CharacterVoices]:
        """Each character's own voices; one with none is not in the answer."""
        samples: dict[str, dict[str, str]] = {}
        for sample in self._s.exec(select(VoiceSample)).all():
            samples.setdefault(sample.voice_id, {})[sample.language] = sample.take_id
        found: dict[str, CharacterVoices] = {}
        for voice in self._s.exec(select(Voice)).all():
            held = found.setdefault(voice.character_id, {"now": None, "before": None})
            row = _voice_row(voice, samples.get(voice.id, {}))
            if voice.in_use:
                held["now"] = row
            else:
                held["before"] = row
        return found

    def _voices_of(self, character_id: str) -> tuple[Voice | None, Voice | None]:
        rows = self._s.exec(select(Voice).where(Voice.character_id == character_id)).all()
        return (
            next((v for v in rows if v.in_use), None),
            next((v for v in rows if not v.in_use), None),
        )

    def use_voice(self, character_id: str, *, description: str, speaker: str | None) -> str:
        """Give a character a new voice, which has no sample yet; the one it had is the one
        before, and the one before that is forgotten."""
        self._get(Character, character_id, "character")
        held, before = self._voices_of(character_id)
        if before is not None:
            self._s.delete(before)
        if held is not None:
            held.in_use = False
            self._s.add(held)
        self._s.flush()
        voice = Voice(character_id=character_id, description=description, speaker=speaker)
        self._s.add(voice)
        self._s.flush()
        return voice.id

    def set_sample(self, voice_id: str, language: str, take_id: str) -> None:
        """The clip a voice speaks ``language`` from now on."""
        self._s.exec(
            delete(VoiceSample).where(
                col(VoiceSample.voice_id) == voice_id, col(VoiceSample.language) == language
            )
        )
        self._s.add(VoiceSample(voice_id=voice_id, language=language, take_id=take_id))
        self._s.flush()

    def swap_voice(self, character_id: str) -> None:
        """Put the voice before in use again; the one in use becomes the one before. Before its
        first voice a character had none, and speaks as its base again when it has one."""
        held, before = self._voices_of(character_id)
        if held is None and before is None:
            raise Invalid("voice.none_before", "there is no voice before this one to go back to")
        if held is not None:
            held.in_use = False
            self._s.add(held)
            self._s.flush()
        if before is not None:
            before.in_use = True
            self._s.add(before)
            self._s.flush()

    # ---- lines -----------------------------------------------------------------------

    def named_lines(self) -> list[SpokenRow]:
        rows = self._s.exec(
            select(VoiceLine).order_by(col(VoiceLine.position), col(VoiceLine.created))
        ).all()
        return [
            {
                "id": line.id,
                "character_id": line.character_id,
                "name": line.name,
                "dialog_id": None,
                "dialog": "",
                "words": line.words,
                "emotion": line.emotion,
                "intent": line.intent,
            }
            for line in rows
        ]

    def script_lines(self) -> list[SpokenRow]:
        """Every script row a character of the catalog says, in the story's order."""
        rows = self._s.exec(
            select(DialogLine, Dialog)
            .where(
                DialogLine.dialog_id == Dialog.id,
                Dialog.step_id == QuestStep.id,
                QuestStep.quest_id == Quest.id,
                Quest.act_id == Act.id,
                DialogLine.kind == "say",
                col(DialogLine.speaker_id).is_not(None),
                DialogLine.text != "",
            )
            .order_by(
                col(Act.position),
                col(Quest.position),
                col(QuestStep.position),
                col(DialogLine.position),
            )
        ).all()
        return [
            {
                "id": line.id,
                "character_id": str(line.speaker_id),
                "name": "",
                "dialog_id": dialog.id,
                "dialog": dialog.name,
                "words": line.text,
                "emotion": line.expression,
                "intent": line.intent,
            }
            for line, dialog in rows
        ]

    def save_named_line(self, sent: NamedLineSent) -> str:
        """Make a named line or change one; its id."""
        if sent.get("id"):
            line = self._get(VoiceLine, str(sent.get("id")), "line")
        else:
            character_id = str(sent.get("character_id") or "")
            self._get(Character, character_id, "character")
            held = self._named_of(character_id)
            if len(held) >= MAX_NAMED:
                raise Invalid(
                    "story.too_many", "at most {max} {things}", max=MAX_NAMED, things="lines"
                )
            position = max((each.position for each in held), default=-1) + 1
            line = VoiceLine(character_id=character_id, position=position, name="", words="")
        name, words = sent.get("name", line.name), sent.get("words", line.words)
        name = _one_line(name, MAX_LINE_NAME, "a line's name")
        words = _one_line(words, MAX_SPOKEN, "a line")
        if not name or not words:
            raise Invalid("voice.line_incomplete", "a line needs a name and the words it says")
        emotion = _emotion(sent.get("emotion", line.emotion))
        intent = _intent(sent.get("intent", line.intent))
        self._refuse_line_name(line, name)
        # Only once nothing of it is refused: a row left changed would be written with the next.
        line.name, line.words, line.emotion, line.intent = name, words, emotion, intent
        line.updated = now()
        self._s.add(line)
        self._s.flush()
        return line.id

    def _named_of(self, character_id: str) -> Sequence[VoiceLine]:
        return self._s.exec(select(VoiceLine).where(VoiceLine.character_id == character_id)).all()

    def _refuse_line_name(self, line: VoiceLine, name: str) -> None:
        taken = {
            each.name.casefold() for each in self._named_of(line.character_id) if each.id != line.id
        }
        if name.casefold() in taken:
            raise Exists(
                "voice.line_exists",
                "this character already has a line named {name}",
                name=name,
            )

    def remove_named_line(self, line_id: str) -> None:
        """Take a named line out with its takes; the files stay."""
        self._s.delete(self._get(VoiceLine, line_id, "line"))
        self._s.flush()

    def direct_script_line(self, line_id: str, emotion: str | None, intent: str | None) -> None:
        """How a script row is said; its words are the story's to change."""
        line = self._get(DialogLine, line_id, "line")
        said = _emotion(line.expression if emotion is None else emotion)
        line.intent = _intent(line.intent if intent is None else intent)
        line.expression = said
        line.updated = now()
        self._s.add(line)
        self._s.flush()

    # ---- takes -----------------------------------------------------------------------

    def takes(self, ids: Collection[str] | None = None) -> list[TakeRow]:
        """The takes, oldest first; those of ``ids`` alone when given."""
        # Several are made within a second, so by when each was written down (SQLite's rowid).
        query = select(VoiceTake).order_by(literal_column("voice_takes.rowid"))
        if ids is not None:
            query = query.where(col(VoiceTake.id).in_(list(ids)))
        return [_take_row(take) for take in self._s.exec(query).all()]

    def take(self, take_id: str) -> TakeRow:
        return _take_row(self._get(VoiceTake, take_id, "take"))

    def add_take(self, new: NewTake) -> bool:
        """Set a take down; False when its character or its line was taken out meanwhile."""
        belongs = (
            (Character, new["character_id"]),
            (VoiceLine, new["line_id"]),
            (DialogLine, new["script_id"]),
        )
        if any(each is not None and self._s.get(table, each) is None for table, each in belongs):
            return False
        if new["voice_id"] is not None and self._s.get(Voice, new["voice_id"]) is None:
            new = {**new, "voice_id": None}
        self._s.add(VoiceTake(**new))
        self._s.flush()
        return True

    def measured(self, take_id: str, checks: Mapping[str, object]) -> None:
        """What the voice server found in a take once it had listened to it; one taken out
        meanwhile is passed over."""
        take = self._s.get(VoiceTake, take_id)
        if take is None:
            return
        take.checks = dict(checks)
        self._s.add(take)
        self._s.flush()

    def mark_take(
        self,
        take_id: str,
        *,
        picked: bool | None = None,
        dropped: bool | None = None,
        library_id: str | None = None,
    ) -> None:
        take = self._get(VoiceTake, take_id, "take")
        take.picked = take.picked if picked is None else picked
        take.dropped = take.dropped if dropped is None else dropped
        take.library_id = library_id or take.library_id
        self._s.add(take)
        self._s.flush()
