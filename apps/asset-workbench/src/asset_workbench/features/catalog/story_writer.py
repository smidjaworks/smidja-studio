"""Steps from free writing: the writer's model turns a paragraph about a quest into steps to tick
(story canvas 2026-10-29, 2B: the second way into a step, beside the unfolding row).

Pure, like ``board_writer``: a completer in, a dict out, checked with a fake completer. The model
is told the catalog's characters and areas by name so it can name them back; the route turns a
name it used into the catalog's id, and leaves one it made up as a name the page can show. A reply
that is not the JSON asked for is refused, never guessed at. What the writer is told is the
``story.writer.*`` model prompts (``model_prompts/story/``).
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ...model_prompts import Render, json_reply
from ...services.llm_reply import reply_object

MAX_SENTENCE = 2000
MAX_STEPS = 12
MAX_GOAL = 300
MAX_NAMES = 60
MAX_FLAG = 60
# What of the context the writer is told by name, and the model prompt that says each.
NAMED = (
    ("characters", "story.writer.characters"),
    ("areas", "story.writer.areas"),
    ("flags", "story.writer.flags"),
)


def build_messages(sentence: str, context: dict, *, prompts: Render) -> list[dict[str, str]]:
    lines = [sentence]
    if context.get("quest"):
        lines += ["", prompts("story.writer.quest", quest=context["quest"])]
    if context.get("steps"):
        lines.append(prompts("story.writer.steps"))
        lines.extend(f"- {goal}" for goal in context["steps"])
    for key, prompt_id in NAMED:
        if context.get(key):
            lines.append(prompts(prompt_id, **{key: list(context[key])}))
    system = prompts("story.writer.system", max_steps=MAX_STEPS)
    system += "\n" + json_reply(prompts, "story.writer.reply")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(lines)}]


def _names(value, most: int) -> list[str]:
    out: list[str] = []
    for raw in value if isinstance(value, list) else []:
        name = " ".join(str(raw).split())[:most] if isinstance(raw, str) else ""
        if name and name not in out:
            out.append(name)
    return out


def steps_from_sentence(
    completer, sentence: str, context: dict | None = None, *, prompts: Render
) -> dict:
    """``{steps: [{goal, where, who, needs, gives}]}`` for a quest described in ``sentence``.

    ``context`` names what the writer may refer to: ``quest`` (its name), ``steps`` (the goals it
    has), ``characters`` and ``areas`` (the catalog's names), ``flags`` (the story's). ``prompts``
    renders the model prompts (``story.writer.*``).
    """
    sentence = " ".join(sentence.split())
    if not sentence:
        raise Invalid("story.sentence.empty", "write what happens in the quest first")
    if len(sentence) > MAX_SENTENCE:
        raise Invalid(
            "story.sentence.too_long",
            "the text is longer than {max} characters",
            max=MAX_SENTENCE,
        )
    loaded = reply_object(
        completer.complete(build_messages(sentence, context or {}, prompts=prompts))
    )
    if loaded is None:
        raise Invalid(
            "story.writer.no_answer",
            "the writer did not answer with steps; try again, or another model in settings",
        )
    steps = []
    for raw in loaded.get("steps") if isinstance(loaded.get("steps"), list) else []:
        if (
            not isinstance(raw, dict)
            or not isinstance(raw.get("goal"), str)
            or not raw["goal"].strip()
        ):
            continue
        where = raw.get("where") if isinstance(raw.get("where"), str) else ""
        steps.append(
            {
                "goal": " ".join(raw["goal"].split())[:MAX_GOAL],
                "where": " ".join(where.split())[:MAX_NAMES],
                "who": _names(raw.get("who"), MAX_NAMES),
                "needs": _names(raw.get("needs"), MAX_FLAG),
                "gives": _names(raw.get("gives"), MAX_FLAG),
            }
        )
    if not steps:
        raise Invalid(
            "story.writer.no_steps",
            "the writer wrote no steps; try again, or another model in settings",
        )
    return {"steps": steps[:MAX_STEPS]}


def resolved(steps: list[dict], areas: list[dict], characters: list[dict]) -> list[dict]:
    """The writer's names turned into the catalog's ids where one matches (case apart): ``area_id``
    (null when the place is not in the catalog), ``who_ids``, and ``who_missing`` (the names no
    character has); ``where`` and ``who`` keep the names, so the page can show what the catalog
    lacks."""
    by_area = {a["name"].strip().lower(): a["id"] for a in areas}
    by_character = {c["name"].strip().lower(): c["id"] for c in characters}
    out = []
    for step in steps:
        who_ids = [by_character[n.lower()] for n in step["who"] if n.lower() in by_character]
        out.append(
            {
                **step,
                "area_id": by_area.get(step["where"].lower()) if step["where"] else None,
                "who_ids": list(dict.fromkeys(who_ids)),
                "who_missing": [n for n in step["who"] if n.lower() not in by_character],
            }
        )
    return out
