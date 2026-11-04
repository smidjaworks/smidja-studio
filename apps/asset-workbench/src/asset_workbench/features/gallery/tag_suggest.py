"""Describe suggests tags: the vision model names what is in a picture, with the game's tags in
the question, and the answer is sorted into the game's tags, words said another way, and new ones.

The vision model (the describe pipeline) is asked for short tags, choosing from the game's own
first (``question``). Its words are sorted without a model first (``tag_words.sort_words``: a tag
of the game's as written, an old spelling of one, or one that looks like it). Words left over go
to the writer's model, when one is set up, which only says which of the game's tags a word means
(``kimono`` is ``robe``), never makes one up (``map_with_writer``); whatever it does not place is
new to the game. Nothing is put on the picture here: the page offers the tags and a person adds them.
What the vision model and the writer are asked is the ``tags.*`` model prompts
(``model_prompts/tags/``).
"""

from __future__ import annotations

import re

from ...catalog.tag_words import as_tag, sort_words
from ...model_prompts import Render, json_reply
from ...services.llm_reply import reply_object

# The game's tags named in the question, most used first; past this the question gets long.
MAX_LISTED = 150
MAX_WORDS = 24

_FENCE = re.compile(r"^```\w*|```$", re.MULTILINE)
_LABEL = re.compile(r"^\s*(?:tags?|keywords?)\s*:\s*", re.IGNORECASE)
_BULLET = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s*")


def question(vocabulary: list[str], *, prompts: Render) -> str:
    """What the vision model is asked, with the game's tags in it when it has some."""
    parts = [prompts("tags.question")]
    if vocabulary:
        parts.append(prompts("tags.listed", tags=vocabulary[:MAX_LISTED]))
    parts.append(prompts("tags.format"))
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


def map_messages(words: list[str], vocabulary: list[str], *, prompts: Render) -> list[dict]:
    system = prompts("tags.map.system") + "\n" + json_reply(prompts, "tags.map.reply")
    user = prompts("tags.map.message", tags=vocabulary[:MAX_LISTED], words=words)
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def map_with_writer(
    completer, words: list[str], vocabulary: list[str], *, prompts: Render
) -> dict[str, str]:
    """``{word: the game's tag it means}`` for the words the writer's model placed; a word it
    left out, or put under a tag that is not the game's, is not placed."""
    if not words or not vocabulary:
        return {}
    loaded = (
        reply_object(completer.complete(map_messages(words, vocabulary, prompts=prompts))) or {}
    )
    placed = loaded.get("tags") if isinstance(loaded.get("tags"), dict) else loaded
    known = set(vocabulary)
    asked = set(words)
    return {
        str(word): tag
        for word, tag in placed.items()
        if isinstance(tag, str) and tag in known and str(word) in asked
    }


def sort_answer(
    answer: str,
    vocabulary: list[str],
    aliases: dict[str, str],
    completer=None,
    *,
    prompts: Render,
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
        placed = map_with_writer(completer, left, vocabulary, prompts=prompts)
        sorted_by = "writer"
        if placed:
            for word, tag in placed.items():
                if tag not in sorted_words["listed"]:
                    sorted_words["listed"].append(tag)
                    sorted_words["said_as"].append({"word": word, "tag": tag})
            gone = {as_tag(w) for w in placed}
            sorted_words["new"] = [t for t in sorted_words["new"] if t not in gone]
    return {**sorted_words, "words": words, "sorted_by": sorted_by}
