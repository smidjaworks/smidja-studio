"""Describe suggests tags: the vision model names what is in a picture, with the game's tags in
the question, and the answer is sorted into the game's tags, words said another way, and new ones.

The vision model (the describe pipeline) is asked for short tags, choosing from the game's own
first (``question``). Its words are sorted without a model first (``tag_words.sort_words``: a tag
of the game's as written, an old spelling of one, or one that looks like it). Words left over go
to the writer's model, when one is set up, which only says which of the game's tags a word means
(``kimono`` is ``robe``), never makes one up (``map_with_writer``); whatever it does not place is
new to the game. Nothing is put on the picture here: the page offers the tags and a person adds them.
"""

from __future__ import annotations

import re

from ...catalog.tag_words import as_tag, sort_words
from ...services.llm_reply import reply_object

# The game's tags named in the question, most used first; past this the question gets long.
MAX_LISTED = 150
MAX_WORDS = 24

QUESTION = (
    "List short tags for this picture: who or what it shows, what they wear or hold, colours "
    "that stand out, the view it is seen from and the art style. Each tag is one or two words, "
    "lower case."
)
LISTED = (
    "This game already uses these tags; use one wherever it fits, written exactly as here: {tags}."
)
FORMAT = "Answer with the tags only, separated by commas, and nothing else."

MAP_SYSTEM = (
    "You sort words a vision model said about a picture into a game's existing tags. For each "
    "word, name the existing tag that means the same thing (another word for it, another "
    "spelling, a plural), or null when none does. A word for a different thing is null, even "
    "when it is close. Never answer a tag that is not in the list.\n"
    'Answer with one JSON object and nothing else: {"tags": {"<word>": "<existing tag>" or null}}'
)

_FENCE = re.compile(r"^```\w*|```$", re.MULTILINE)
_LABEL = re.compile(r"^\s*(?:tags?|keywords?)\s*:\s*", re.IGNORECASE)
_BULLET = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s*")


def question(vocabulary: list[str]) -> str:
    """What the vision model is asked, with the game's tags in it when it has some."""
    parts = [QUESTION]
    if vocabulary:
        parts.append(LISTED.format(tags=", ".join(vocabulary[:MAX_LISTED])))
    parts.append(FORMAT)
    return " ".join(parts)


def words_of(answer: str) -> list[str]:
    """The words of a model's answer: split on commas, semicolons and lines, a label
    (``tags:``), bullets and numbering taken off; each once, at most ``MAX_WORDS``."""
    text = _FENCE.sub("", answer)
    found: list[str] = []
    for line in text.splitlines():
        line = _BULLET.sub("", _LABEL.sub("", line))
        for part in re.split(r"[,;]", line):
            word = " ".join(part.split()).strip(" .\"'`*").lower()
            if word and len(word.split()) <= 4 and word not in found:
                found.append(word)
    return found[:MAX_WORDS]


def map_messages(words: list[str], vocabulary: list[str]) -> list[dict]:
    return [
        {"role": "system", "content": MAP_SYSTEM},
        {
            "role": "user",
            "content": "Existing tags: "
            + ", ".join(vocabulary[:MAX_LISTED])
            + "\nWords: "
            + ", ".join(words),
        },
    ]


def map_with_writer(completer, words: list[str], vocabulary: list[str]) -> dict[str, str]:
    """``{word: the game's tag it means}`` for the words the writer's model placed; a word it
    left out, or put under a tag that is not the game's, is not placed."""
    if not words or not vocabulary:
        return {}
    loaded = reply_object(completer.complete(map_messages(words, vocabulary))) or {}
    placed = loaded.get("tags") if isinstance(loaded.get("tags"), dict) else loaded
    known = set(vocabulary)
    asked = set(words)
    return {
        str(word): tag
        for word, tag in placed.items()
        if isinstance(tag, str) and tag in known and str(word) in asked
    }


def sort_answer(
    answer: str, vocabulary: list[str], aliases: dict[str, str], completer=None
) -> dict:
    """``{listed, said_as, new, words, sorted_by}``: the vision model's words sorted into the
    game's tags (``listed``), the ones said another way (``said_as``: ``{word, tag}``) and the
    ones new to the game. ``completer``, the writer's model, places what spelling could not;
    ``sorted_by`` says whether it did (``writer``) or only the spelling was read (``words``)."""
    words = words_of(answer)
    sorted_words = sort_words(words, vocabulary, aliases)
    sorted_by = "words"
    if completer is not None and sorted_words["new"] and vocabulary:
        spoken = {as_tag(w): w for w in words}
        left = [spoken.get(t, t) for t in sorted_words["new"]]
        placed = map_with_writer(completer, left, vocabulary)
        sorted_by = "writer"
        if placed:
            for word, tag in placed.items():
                if tag not in sorted_words["listed"]:
                    sorted_words["listed"].append(tag)
                    sorted_words["said_as"].append({"word": word, "tag": tag})
            gone = {as_tag(w) for w in placed}
            sorted_words["new"] = [t for t in sorted_words["new"] if t not in gone]
    return {**sorted_words, "words": words, "sorted_by": sorted_by}
