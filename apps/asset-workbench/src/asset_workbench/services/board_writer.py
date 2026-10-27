"""Start a board from a sentence: the writer's model turns one line about a game into a few notes
and a palette to begin with (idea board canvas 2026-10-25, R1).

Pure, like refine_service: a completer in, a dict out, checked with a fake completer. A reply that
is not the JSON asked for is refused with a ValueError, never guessed at: nothing is put on the
board that the model did not say.
"""

from __future__ import annotations

import re

from sprite_workbench.web.errors import Invalid

from .llm_reply import reply_object

MAX_SENTENCE = 600
MAX_NOTES = 6
MAX_NOTE = 600
MAX_TITLE = 80
MAX_COLOURS = 8
HEX = re.compile(r"^#[0-9a-f]{6}$")

SYSTEM = (
    "You help someone start a video game's idea board. They give you one sentence about the game. "
    "Write a few short notes that open the idea up, the way an art director would pin them on a "
    "board: the hero, the world, the mood, the look, what the player does. Each note has a short "
    "title and one to three sentences; plain words, no lists. Then choose a palette of 4 to 6 "
    "colours that fit the game's look, as #rrggbb hex.\n"
    "Rules:\n"
    f"- At most {MAX_NOTES} notes. Do not invent a name for the game.\n"
    "- Stay with what the sentence says; add detail, never a different game.\n"
    "Answer with one JSON object and nothing else: "
    '{"notes": [{"title": "<a few words>", "text": "<one to three sentences>"}], '
    '"colours": ["#rrggbb", ...]}'
)


def build_messages(sentence: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": sentence}]


def start_from_sentence(completer, sentence: str) -> dict:
    """``{notes: [{title, text}], colours: [hex]}`` for a board started from ``sentence``."""
    sentence = " ".join(sentence.split())
    if not sentence:
        raise Invalid("board.sentence.empty", "write a sentence about the game first")
    if len(sentence) > MAX_SENTENCE:
        raise Invalid(
            "board.sentence.too_long",
            "the sentence is longer than {max} characters",
            max=MAX_SENTENCE,
        )
    loaded = reply_object(completer.complete(build_messages(sentence)))
    if loaded is None:
        raise Invalid(
            "board.writer.no_answer",
            "the writer did not answer with notes; try again, or another model in settings",
        )
    notes = []
    for raw in loaded.get("notes") if isinstance(loaded.get("notes"), list) else []:
        if (
            not isinstance(raw, dict)
            or not isinstance(raw.get("text"), str)
            or not raw["text"].strip()
        ):
            continue
        title = raw.get("title") if isinstance(raw.get("title"), str) else ""
        notes.append(
            {"title": " ".join(title.split())[:MAX_TITLE], "text": raw["text"].strip()[:MAX_NOTE]}
        )
    colours = []
    for raw in loaded.get("colours") if isinstance(loaded.get("colours"), list) else []:
        colour = raw.strip().lower() if isinstance(raw, str) else ""
        if HEX.match(colour) and colour not in colours:
            colours.append(colour)
    if not notes:
        raise Invalid(
            "board.writer.no_notes",
            "the writer wrote no notes; try again, or another model in settings",
        )
    return {"notes": notes[:MAX_NOTES], "colours": colours[:MAX_COLOURS]}
