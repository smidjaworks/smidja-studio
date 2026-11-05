"""Editing one prompt by talking to the writer: say what to change, get the same prompt back with
only that changed, and keep going. Each answer is the whole prompt as it now stands, so the page
can show it against the text it started from and use it as it is.

The thread lives on the page; every call carries it, so nothing is kept here. Pure, like
refine_service: a completer in, a dict out, checked with a fake completer. What the writer is
told is the ``chat.*`` model prompts (``model_prompts/chat/``).
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ...model_prompts import Render, json_reply
from ...services.llm_reply import reply_object, same_words
from .refine_service import MAX_PROMPT

MAX_ASK = 1000
MAX_TURNS = 12
MAX_RULES = 2000


def build_messages(
    *, prompt: str, ask: str, turns: list[dict], target: str, rules: str = "", prompts: Render
) -> list[dict[str, str]]:
    parts = [prompts("chat.prompt", prompt=prompt.strip())]
    for at, turn in enumerate(turns, start=1):
        parts.append(
            prompts("chat.turn", at=at, ask=turn["ask"].strip(), prompt=turn["prompt"].strip())
        )
    if rules.strip():
        parts.append(prompts("writer.rules", rules=rules.strip()))
    parts.append(prompts("chat.ask", ask=ask.strip()))
    # The generator's kind is a variant per target model: an image unless the target has its own.
    system = prompts("chat.system", target=target or "the model", kind=prompts("chat.kind", target))
    system += "\n" + json_reply(prompts, "chat.reply")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n\n".join(parts)}]


def _check(*, prompt: str, ask: str, turns: list[dict], rules: str) -> None:
    if not prompt.strip():
        raise Invalid("chat.no_prompt", "there is no prompt to edit")
    if not ask.strip():
        raise Invalid("chat.no_ask", "say what should change")
    if len(ask) > MAX_ASK:
        raise Invalid(
            "chat.ask_too_long", "what should change is longer than {max} characters", max=MAX_ASK
        )
    if not isinstance(turns, list) or len(turns) > MAX_TURNS:
        raise Invalid(
            "chat.thread_full",
            "the thread holds at most {max} changes; use one and start again",
            max=MAX_TURNS,
        )
    for turn in turns:
        if not (
            isinstance(turn, dict)
            and isinstance(turn.get("ask"), str)
            and isinstance(turn.get("prompt"), str)
        ):
            raise Invalid(
                "chat.turn_malformed",
                "every change in the thread needs what was asked and the prompt it gave",
            )
        if len(turn["ask"]) > MAX_ASK or len(turn["prompt"]) > MAX_PROMPT:
            raise Invalid("chat.turn_too_long", "a change in the thread is too long")
    if len(prompt) > MAX_PROMPT:
        raise Invalid(
            "prompt.too_long", "the prompt is longer than {max} characters", max=MAX_PROMPT
        )
    if len(rules) > MAX_RULES:
        raise Invalid(
            "prompt.rules_too_long", "the rules are longer than {max} characters", max=MAX_RULES
        )


def edit(
    completer,
    *,
    prompt: str,
    ask: str,
    turns: list[dict] | None = None,
    target: str = "",
    rules: str = "",
    prompts: Render,
) -> dict:
    """``{prompt, note, unchanged, format_note}``: the prompt with the asked change made.

    ``turns`` are the earlier changes of this thread, ``{ask, prompt}`` each, oldest first; the
    answer builds on the last of them. ``unchanged`` compares it with that latest prompt.
    ``prompts`` renders the model prompts (``chat.*``).
    """
    turns = turns or []
    _check(prompt=prompt, ask=ask, turns=turns, rules=rules)
    latest = turns[-1]["prompt"] if turns else prompt
    reply = completer.complete(
        build_messages(
            prompt=prompt, ask=ask, turns=turns, target=target, rules=rules, prompts=prompts
        )
    )
    loaded = reply_object(reply)
    format_note = ""
    if loaded and isinstance(loaded.get("prompt"), str) and loaded["prompt"].strip():
        proposed = " ".join(loaded["prompt"].split())
        note = str(loaded.get("note") or "").strip()
    else:
        # Say so rather than pretend the format was followed; the page shows the note.
        proposed = " ".join(reply.split())
        note = ""
        format_note = "the model did not answer in the requested format, so its whole reply is shown as the prompt"
        if not proposed:
            raise Invalid(
                "writer.empty_answer", "the writer's model answered with nothing; try again"
            )
    return {
        "prompt": proposed,
        "note": note,
        "unchanged": same_words(proposed, latest),
        "format_note": format_note,
    }
