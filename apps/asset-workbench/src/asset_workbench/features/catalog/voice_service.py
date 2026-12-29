"""The voices place: who is cast, which lines there are and what each still needs, and the
person's (or an agent's) choices about them. What records is ``voice_jobs.py``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from typing import TypedDict

from sprite_workbench.web.errors import Invalid, Missing

from ...catalog import family
from ...catalog.db import Character
from ...catalog.repository import CatalogRepository
from ...catalog.repository.voices import (
    MAX_DESCRIPTION,
    CharacterVoices,
    NamedLineSent,
    SpokenRow,
    TakeRow,
    VoiceRow,
)
from .all_or_none import why_none, written_each
from .voice_lines import (
    SAMPLE,
    SPEAKER,
    STATES,
    LineState,
    State,
    Why,
    changed,
    han_reads_as,
    speaks,
    spoken_by,
    state_of,
    words_of,
)
from .voice_speakers import known_speaker

Counts = dict[State, int]


class CastRow(TypedDict):
    """A character as the voices place heads its lines."""

    character_id: str
    name: str
    role: str
    # The voice it speaks with, and the base whose voice that is when it has none of its own.
    voice: VoiceRow | None
    follows: str | None
    before: VoiceRow | None
    # Its lines by state.
    lines: Counts


class LineRow(TypedDict):
    id: str
    character_id: str
    name: str
    dialog_id: str | None
    dialog: str
    words: str
    emotion: str
    intent: str
    state: State
    why: list[Why]
    language: str
    takes: list[TakeRow]


class Place(TypedDict):
    cast: list[CastRow]
    lines: list[LineRow]
    # Every take that is of no line: the voices made to choose from, by nobody or by somebody.
    voices: list[TakeRow]
    states: Counts


class Chosen(TypedDict):
    """What a changed voice comes to: the lines that went stale, and those there are to record."""

    character_id: str
    voice: VoiceRow | None
    stale: int
    to_record: int


class LineSent(NamedLineSent):
    """A line to write: a named one, or by its ``id`` the direction of a script row."""


class LeftOut(TypedDict):
    """A line that cannot be recorded, and why."""

    line: str
    character: str
    why: Why


class Recordable(TypedDict):
    lines: list[str]
    left_out: list[LeftOut]


class ToSay(TypedDict):
    """A line somebody can say now: who, in which language."""

    line: SpokenRow
    who: str
    spoken_by: str
    language: str


class RecordedLine(TypedDict):
    """A line with its takes in use, for an export: a named one or, with a ``dialog_id``, a script
    row. ``words`` and ``language`` are what is heard in them."""

    id: str
    character_id: str
    name: str
    dialog_id: str | None
    dialog: str
    words: str
    language: str
    # The tracks of the takes in use; none while there is nothing to export.
    tracks: list[str]
    # What of the line changed since any of them was recorded.
    changed: list[Why]
    # It has takes to pick from, and uses none.
    to_pick: bool


def _no_lines() -> Counts:
    return dict.fromkeys(STATES, 0)


def _counted(states: Iterable[State]) -> Counts:
    counts = _no_lines()
    for state in states:
        counts[state] += 1
    return counts


class _Read:
    """The voices as they stand, read once."""

    def __init__(self, repo: CatalogRepository) -> None:
        self.characters = repo.every_character()
        self.names = {c.id: c.name for c in self.characters}
        self.bases = {c.id: c.variant_of for c in self.characters}
        self.voices: dict[str, CharacterVoices] = repo.voices()
        self.lines: list[SpokenRow] = [*repo.named_lines(), *repo.script_lines()]
        self.han = han_reads_as(self.lines)
        self.takes: dict[str, list[TakeRow]] = {}
        self.loose: list[TakeRow] = []
        for take in repo.takes():
            line = take["line_id"] or take["script_id"]
            if line is None:
                self.loose.append(take)
            else:
                self.takes.setdefault(line, []).append(take)

    def full_name(self, character_id: str) -> str:
        base = self.bases.get(character_id)
        return family.full_name(self.names[character_id], self.names.get(base or ""))

    def voice_of(self, character_id: str) -> VoiceRow | None:
        return speaks(character_id, self.bases, self.voices)["voice"]

    def stands(self, line: SpokenRow) -> LineState:
        voice = self.voice_of(line["character_id"])
        return state_of(line, voice, self.takes.get(line["id"], []), self.han)

    def says_like(self, character_id: str) -> set[str]:
        """The characters that speak with ``character_id``'s voice, itself among them."""
        return {
            each
            for each in self.names
            if each == character_id
            or speaks(each, self.bases, self.voices)["follows"] == character_id
        }


class VoiceService:
    """Reads and choices over one catalog session; ``repo`` is None while there is no catalog."""

    def __init__(self, repo: CatalogRepository | None) -> None:
        self._repo = repo

    def _writer(self) -> CatalogRepository:
        if self._repo is None:
            raise Missing("catalog.missing", "no such {what}", what="character")
        return self._repo

    # ---- reading ---------------------------------------------------------------------

    def place(self) -> Place:
        if self._repo is None:
            return {"cast": [], "lines": [], "voices": [], "states": _no_lines()}
        read = _Read(self._repo)
        lines: list[LineRow] = []
        for line in read.lines:
            stands = read.stands(line)
            lines.append(
                {
                    **line,
                    "state": stands["state"],
                    "why": stands["why"],
                    "language": stands["language"],
                    "takes": read.takes.get(line["id"], []),
                }
            )
        return {
            "cast": [self._cast_row(read, c, lines) for c in family.in_order(read.characters)],
            "lines": lines,
            "voices": read.loose,
            "states": _counted(line["state"] for line in lines),
        }

    def recorded(self) -> list[RecordedLine]:
        """Every line, in the place's order, with what the game would play of it."""
        if self._repo is None:
            return []
        read = _Read(self._repo)
        found: list[RecordedLine] = []
        for line in read.lines:
            live = [take for take in read.takes.get(line["id"], []) if not take["dropped"]]
            used = [take for take in live if take["picked"] and take["library_id"]]
            stands = read.stands(line)
            says = stands["spoken_by"]
            found.append(
                {
                    "id": line["id"],
                    "character_id": line["character_id"],
                    "name": line["name"],
                    "dialog_id": line["dialog_id"],
                    "dialog": line["dialog"],
                    "words": words_of((used[0] if used else line)["words"]),
                    "language": used[0]["language"] if used else stands["language"],
                    "tracks": [str(take["library_id"]) for take in used],
                    "changed": list(
                        dict.fromkeys(why for take in used for why in changed(line, says, take))
                    ),
                    "to_pick": bool(live) and not used,
                }
            )
        return found

    def _cast_row(self, read: _Read, character: Character, lines: Sequence[LineRow]) -> CastRow:
        with_whose = speaks(character.id, read.bases, read.voices)
        own = read.voices.get(character.id)
        mine: list[State] = [
            line["state"] for line in lines if line["character_id"] == character.id
        ]
        return {
            "character_id": character.id,
            "name": read.full_name(character.id),
            "role": character.role,
            "voice": with_whose["voice"],
            "follows": with_whose["follows"],
            "before": own["before"] if own else None,
            "lines": _counted(mine),
        }

    # ---- a character's voice -----------------------------------------------------------

    def choose(
        self, character_id: str, *, take_id: str | None = None, speaker: str | None = None
    ) -> Chosen:
        """Have a character speak with a voice made for it (``take_id``) or as a built-in
        ``speaker``. A take that says another language in the voice it already has becomes that
        language's sample, and leaves the voice as it is."""
        repo = self._writer()
        if (take_id is None) == (speaker is None):
            raise Invalid("voice.choose_one", "choose a voice made for it or a built-in speaker")
        if speaker is not None:
            named = known_speaker(speaker)
            return self._changed(character_id, lambda: self._speak_like(repo, character_id, named))
        take = repo.take(str(take_id))
        if take["line_id"] or take["script_id"]:
            raise Invalid("voice.not_a_voice", "that take is a line, not a voice to choose")
        return self._changed(character_id, lambda: self._speak_as(repo, character_id, take))

    def _speak_like(self, repo: CatalogRepository, character_id: str, speaker: str) -> None:
        held = (repo.voices().get(character_id) or {"now": None})["now"]
        # Chosen again it stays, and with it the voice before, which a new one would push out.
        if held is None or held["speaker"] != speaker:
            repo.use_voice(character_id, description="", speaker=speaker)

    def _speak_as(self, repo: CatalogRepository, character_id: str, take: TakeRow) -> None:
        speaking = _Read(repo).voice_of(character_id)
        if speaking is not None and take["id"] in speaking["samples"].values():
            return
        if take["voice_id"] is not None or take["spoken_by"].startswith(SAMPLE):
            # Heard in another language: that voice's own sample there, its base's for a variation.
            if speaking is None or take["voice_id"] != speaking["id"]:
                raise Invalid(
                    "voice.of_another", "that take is in a voice this character no longer has"
                )
            _refuse_length(take)
            repo.set_sample(speaking["id"], take["language"], take["id"])
            return
        if take["character_id"] != character_id:
            raise Invalid(
                "voice.of_another", "that take is in a voice this character no longer has"
            )
        if take["spoken_by"].startswith(SPEAKER):
            self._speak_like(repo, character_id, take["spoken_by"].removeprefix(SPEAKER))
            return
        _refuse_length(take)
        voice_id = repo.use_voice(character_id, description=take["description"], speaker=None)
        repo.set_sample(voice_id, take["language"], take["id"])

    def take_back(self, character_id: str) -> Chosen:
        """Give a character the voice it had before; the one it has becomes the one before."""
        repo = self._writer()
        return self._changed(character_id, lambda: repo.swap_voice(character_id))

    def _changed(self, character_id: str, change: Callable[[], object]) -> Chosen:
        repo = self._writer()
        read = _Read(repo)
        if character_id not in read.names:
            raise Missing("catalog.missing", "no such {what}", what="character")
        was_stale = {line["id"] for line in read.lines if read.stands(line)["state"] == "stale"}
        change()
        read = _Read(repo)
        theirs = read.says_like(character_id)
        states = {
            line["id"]: read.stands(line)["state"]
            for line in read.lines
            if line["character_id"] in theirs
        }
        stale = {line for line, state in states.items() if state == "stale"}
        return {
            "character_id": character_id,
            "voice": read.voice_of(character_id),
            "stale": len(stale - was_stale),
            "to_record": sum(state in ("to_record", "stale") for state in states.values()),
        }

    # ---- lines -----------------------------------------------------------------------

    def write(self, lines: Sequence[LineSent], remove: Sequence[str]) -> list[str]:
        """Add, change and take out lines, all of them or none; the ids written. Every line that
        cannot be is said, each by its place in ``lines``."""
        repo = self._writer()
        script = {line["id"] for line in repo.script_lines()}
        written, problems = written_each(
            lines, lambda line: self._write_one(repo, line, script), "lines"
        )
        for line_id in remove:
            repo.remove_named_line(line_id)
        if problems:
            raise Invalid(
                "voice.lines_refused",
                "nothing was written: {why}",
                errors=problems,
                why=why_none(problems),
            )
        return written

    def _write_one(self, repo: CatalogRepository, line: LineSent, script: Collection[str]) -> str:
        line_id = line.get("id")
        if line_id is None or line_id not in script:
            return repo.save_named_line(line)
        if "words" in line or "name" in line:
            raise Invalid(
                "voice.words_are_the_storys",
                "a script line's words are changed in the story place; here only how it is said",
            )
        repo.direct_script_line(line_id, line.get("emotion"), line.get("intent"))
        return line_id

    def lines_in(self, character_id: str, states: Collection[State]) -> list[str]:
        """A character's lines in some states, for a recording that names no line."""
        read = _Read(self._writer())
        if character_id not in read.names:
            raise Missing("catalog.missing", "no such {what}", what="character")
        return [
            line["id"]
            for line in read.lines
            if line["character_id"] == character_id and read.stands(line)["state"] in states
        ]

    def recordable(self, ids: Sequence[str]) -> Recordable:
        """Which of ``ids`` somebody can say now, and why the others are left out."""
        read = _Read(self._writer())
        by_id = {line["id"]: line for line in read.lines}
        lines: list[str] = []
        left_out: list[LeftOut] = []
        for line_id in dict.fromkeys(ids):
            line = by_id.get(line_id)
            if line is None:
                raise Missing("catalog.missing", "no such {what}", what="line")
            stands = read.stands(line)
            if stands["state"] == "none":
                name = read.full_name(line["character_id"])
                left_out.append({"line": line_id, "character": name, "why": stands["why"][0]})
            else:
                lines.append(line_id)
        return {"lines": lines, "left_out": left_out}

    def to_say(self, ids: Sequence[str]) -> list[ToSay]:
        """Those of ``ids`` that can be recorded now, in the place's order; one that is gone, or
        that nobody can say any more, is left out. None of them is a refusal."""
        read = _Read(self._writer())
        wanted = set(ids)
        ready: list[ToSay] = []
        for line in read.lines:
            if line["id"] not in wanted:
                continue
            stands = read.stands(line)
            if stands["state"] != "none":
                ready.append(
                    {
                        "line": line,
                        "who": read.full_name(line["character_id"]),
                        "spoken_by": stands["spoken_by"],
                        "language": stands["language"],
                    }
                )
        if not ready:
            raise Invalid("voice.none", "nobody can say these lines yet: give them a voice first")
        return ready

    def who_is(self, character_id: str) -> str:
        """A character's name, with its base's."""
        read = _Read(self._writer())
        if character_id not in read.names:
            raise Missing("catalog.missing", "no such {what}", what="character")
        return read.full_name(character_id)

    def heard_as(self, character_id: str, language: str) -> tuple[str, str | None]:
        """Who says something in ``language`` for a character: its voice's sample there, or the
        first it has, for a first try in a new language; and which voice that is."""
        voice = _Read(self._writer()).voice_of(character_id)
        says = spoken_in(voice, language)
        if voice is None or not says:
            raise Invalid("voice.none", "nobody can say these lines yet: give them a voice first")
        return says, None if voice["speaker"] else voice["id"]

    # ---- takes -----------------------------------------------------------------------

    def mark(
        self,
        *,
        pick: Sequence[str] = (),
        unpick: Sequence[str] = (),
        drop: Sequence[str] = (),
        undrop: Sequence[str] = (),
    ) -> list[TakeRow]:
        """Use some takes, put some aside, or take either back; the takes as they are now. A
        script line has one picked take, so picking lets its last one go; a named line may have
        several, and the game varies between them, so there picking lets go those that no longer
        fit the line, once one that does is picked."""
        repo = self._writer()
        for take_id in unpick:
            repo.mark_take(take_id, picked=False)
        for take_id in undrop:
            repo.mark_take(take_id, dropped=False)
        for take_id in drop:
            repo.mark_take(take_id, picked=False, dropped=True)
        for take in self.lines_takes(pick):
            self._pick(repo, take)
        return repo.takes([*pick, *unpick, *drop, *undrop])

    def take(self, take_id: str) -> TakeRow:
        return self._writer().take(take_id)

    def lines_takes(self, ids: Sequence[str]) -> list[TakeRow]:
        """These takes, each of which has to be of a line."""
        found = [self.take(take_id) for take_id in dict.fromkeys(ids)]
        if any(not (take["line_id"] or take["script_id"]) for take in found):
            raise Invalid("voice.not_a_line", "that take is a voice to choose, not a line")
        return found

    def keep_as(self, take_id: str, library_id: str) -> None:
        """Note the track a take is among the assets."""
        self._writer().mark_take(take_id, library_id=library_id)

    def check_takes(self, ids: Iterable[str]) -> None:
        """Refuse an id no take has, before anything is done for the others."""
        for take_id in ids:
            self.take(take_id)

    def _pick(self, repo: CatalogRepository, take: TakeRow) -> None:
        read = _Read(repo)
        line_id = take["line_id"] or take["script_id"]
        line = next((each for each in read.lines if each["id"] == line_id), None)
        says = "" if line is None else read.stands(line)["spoken_by"]

        def fits(each: TakeRow) -> bool:
            return line is not None and not changed(line, says, each)

        for other in read.takes.get(str(line_id), []):
            is_past = take["script_id"] is not None or (fits(take) and not fits(other))
            if other["picked"] and other["id"] != take["id"] and is_past:
                repo.mark_take(other["id"], picked=False)
        repo.mark_take(take["id"], picked=True, dropped=False)

    def label_of(self, take: TakeRow) -> str:
        """What a picked take is called among the assets: who says it, and what."""
        read = _Read(self._writer())
        line = next(
            (one for one in read.lines if one["id"] in (take["line_id"], take["script_id"])), None
        )
        said = (line or {"name": ""})["name"] or " ".join(take["words"].split()[:6])
        # It becomes a file's name, so it holds nothing a path would be cut at.
        return re.sub(r"[\\/]+", " ", f"{read.full_name(take['character_id'])} · {said}")


# How long the clip is that a voice speaks from, as the voice server takes one.
SHORTEST_S, LONGEST_S = 1.0, 60.0


def _refuse_length(take: TakeRow) -> None:
    if not SHORTEST_S <= take["seconds"] <= LONGEST_S:
        raise Invalid(
            "voice.sample_length",
            "a voice speaks from a clip of {least} to {most} seconds, and this one has {seconds}:"
            " have it say a line or two",
            least=int(SHORTEST_S),
            most=int(LONGEST_S),
            seconds=round(take["seconds"], 1),
        )


def checked_description(text: str) -> str:
    """A voice's description on one line, within what the voice server takes."""
    description = " ".join(text.split())
    if len(description) > MAX_DESCRIPTION:
        raise Invalid(
            "voice.description_too_long",
            "a voice's description is at most {max} characters",
            max=MAX_DESCRIPTION,
        )
    return description


def spoken_in(voice: VoiceRow | None, language: str) -> str:
    """Who would say something in ``language``: the voice's sample there, else its first one."""
    says = spoken_by(voice, language)
    if says or voice is None:
        return says
    first: Mapping[str, str] = voice["samples"]
    return next((SAMPLE + take for take in first.values()), "")
