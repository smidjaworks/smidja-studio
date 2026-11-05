"""Start a board from a sentence: the writer's model turns one line about a game into a few notes
and a palette to begin with (idea board canvas 2026-10-25, R1). It may also read what is on the
board already (sentence context canvas 2026-10-27, B), and then builds on it rather than repeating
it; a colour the board has is not offered again.

Pure, like refine_service: a completer in, a dict out, checked with a fake completer. What the
writer is told is the ``board.writer.*`` model prompts (``model_prompts/board/``). A reply that
is not the JSON asked for is refused with a ValueError, never guessed at: nothing is put on the
board that the model did not say.
"""

from __future__ import annotations

import re

from sprite_workbench.web.errors import Invalid

from ...model_prompts import Render, json_reply
from ...services.llm_reply import reply_object

MAX_SENTENCE = 600
MAX_NOTES = 6
MAX_NOTE = 600
MAX_TITLE = 80
MAX_COLOURS = 8
MAX_CONTEXT = 12000
HEX = re.compile(r"^#[0-9a-f]{6}$")


def build_messages(sentence: str, context: str = "", *, prompts: Render) -> list[dict[str, str]]:
    system = prompts("board.writer.system", max_notes=MAX_NOTES)
    system += "\n" + json_reply(prompts, "board.writer.reply")
    if context:
        user = prompts("board.writer.with_board", sentence=sentence, context=context)
    else:
        user = sentence
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def start_from_sentence(completer, sentence: str, context: str = "", *, prompts: Render) -> dict:
    """``{notes: [{title, text}], colours: [hex]}`` for a board started from ``sentence``.

    ``context`` is what the writer reads from the board (the page writes it: notes, pictures as
    described, relations, the palette); a colour named in it is not offered again. ``prompts``
    renders the model prompts (``board.writer.*``).
    """
    sentence = " ".join(sentence.split())
    context = context.strip()[:MAX_CONTEXT]
    have = set(re.findall(r"#[0-9a-f]{6}", context.lower()))
    if not sentence:
        raise Invalid("board.sentence.empty", "write a sentence about the game first")
    if len(sentence) > MAX_SENTENCE:
        raise Invalid(
            "board.sentence.too_long",
            "the sentence is longer than {max} characters",
            max=MAX_SENTENCE,
        )
    loaded = reply_object(completer.complete(build_messages(sentence, context, prompts=prompts)))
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
        if HEX.match(colour) and colour not in colours and colour not in have:
            colours.append(colour)
    if not notes:
        raise Invalid(
            "board.writer.no_notes",
            "the writer wrote no notes; try again, or another model in settings",
        )
    return {"notes": notes[:MAX_NOTES], "colours": colours[:MAX_COLOURS]}
