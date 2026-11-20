"""The improving step of the refine loop: given what a prompt rendered as and what the
user wants, ask the writer's model for a prompt that closes the gap.

The loop itself (render, describe) runs from the page through the routes that already
exist; this is the one new server step. It is pure -- a completer in, a dict out -- so it
is checked with a fake completer. A model that ignores the JSON format still gets a
usable result: its whole reply becomes the proposal, flagged with a note, never guessed at.
What the writer is told is the ``refine.*`` model prompts (``model_prompts/refine/``).
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ...model_prompts import Render, json_reply
from ...services.llm_reply import reply_object, same_words

MAX_TARGET = 2000
MAX_PROMPT = 4000
# What the page can send as "what was seen", the lines to keep and the rules; each becomes
# part of one completion, so each is bounded the way the other services bound theirs.
MAX_SEEN = 16  # renders described
MAX_LINES = 40  # lines per render
MAX_LINE_TEXT = 2000
MAX_KEEP = 20
MAX_KEEP_TEXT = 500
MAX_RULES = 2000


def _check_lines(lines, name: str) -> None:
    """Each of ``lines`` is a ``{label, text}`` of sensible size, else a ValueError naming ``name``."""
    if not isinstance(lines, list) or len(lines) > MAX_LINES:
        raise Invalid(
            "refine.lines_too_many",
            "{field} must be a list of at most {max} lines",
            field=name,
            max=MAX_LINES,
        )
    for line in lines:
        if not (
            isinstance(line, dict)
            and isinstance(line.get("label"), str)
            and isinstance(line.get("text"), str)
        ):
            raise Invalid(
                "refine.line_malformed",
                "every line of {field} needs a label and a text",
                field=name,
            )
        if len(line["label"]) > 60 or len(line["text"]) > MAX_LINE_TEXT:
            raise Invalid("refine.line_too_long", "a line of {field} is too long", field=name)


def _seen_block(seen: list[list[dict]]) -> str:
    blocks = []
    for at, items in enumerate(seen, start=1):
        lines = "\n".join(f"{i['label']}: {i['text']}" for i in items) or "(nothing)"
        blocks.append(f"image {at}:\n{lines}")
    return "\n\n".join(blocks)


def build_messages(
    *,
    target: str,
    prompt: str,
    seen: list[list[dict]],
    keep: list[str],
    rules: str = "",
    reference: list[dict] | None = None,
    prompts: Render,
) -> list[dict[str, str]]:
    parts = [prompts("refine.wanted", target=target.strip())]
    if reference:
        lines = "\n".join(f"{i['label']}: {i['text']}" for i in reference)
        parts.append(prompts("refine.reference", lines=lines))
    parts.append(prompts("refine.prompt_used", prompt=prompt.strip()))
    parts.append(prompts("refine.seen", seen=_seen_block(seen)))
    if keep:
        parts.append(prompts("refine.keep", keep=[f"- {k}" for k in keep]))
    if rules.strip():
        parts.append(prompts("writer.rules", rules=rules.strip()))
    system = prompts("refine.improve.system") + "\n" + json_reply(prompts, "refine.improve.reply")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n\n".join(parts)}]


def improve(
    completer,
    *,
    target: str,
    prompt: str,
    seen: list[list[dict]],
    keep: list[str] | None = None,
    rules: str = "",
    reference: list[dict] | None = None,
    prompts: Render,
) -> dict:
    """``{prompt, reason, lines, unchanged, note}``: the proposed prompt and why.

    ``prompts`` renders the model prompts (``refine.*``).

    ``seen`` is one list of ``{label, text}`` per render. ``lines`` carries a
    ``matches``/``differs`` verdict per label so the page can show where the gap is.
    """
    _check_request(target, prompt, seen, keep or [], rules, reference)

    reply = completer.complete(
        build_messages(
            target=target,
            prompt=prompt,
            seen=seen,
            keep=keep or [],
            rules=rules,
            reference=reference,
            prompts=prompts,
        )
    )
    proposed, reason, lines, note = _proposal(reply)
    return {
        "prompt": proposed,
        "reason": reason,
        "lines": lines,
        "unchanged": same_words(proposed, prompt),
        "note": note,
    }


def _check_seen(seen: list[list[dict[str, object]]]) -> None:
    """Refuse a ``seen`` that is no list, holds too many renders, or describes nothing."""
    if not isinstance(seen, list) or len(seen) > MAX_SEEN:
        raise Invalid(
            "refine.seen_too_many",
            "seen must be a list of at most {max} described renders",
            max=MAX_SEEN,
        )
    for group in seen:
        _check_lines(group, "seen")
    if not any(seen):
        raise Invalid(
            "refine.nothing_described",
            "the renders were described with nothing to compare; describe them again",
        )


def _check_request(
    target: str,
    prompt: str,
    seen: list[list[dict]],
    keep: list[str],
    rules: str,
    reference: list[dict] | None,
) -> None:
    """Refuse a request the writer cannot be asked: no target, too long, nothing described."""
    if not target.strip() and not reference:
        raise Invalid("refine.no_target", "say what you want, or choose a picture to match")
    if len(target) > MAX_TARGET:
        raise Invalid(
            "refine.target_too_long", "the target is longer than {max} characters", max=MAX_TARGET
        )
    if not prompt.strip():
        raise Invalid("refine.no_prompt", "there is no prompt to improve")
    if len(prompt) > MAX_PROMPT:
        raise Invalid(
            "prompt.too_long", "the prompt is longer than {max} characters", max=MAX_PROMPT
        )
    _check_seen(seen)
    if reference is not None:
        _check_lines(reference, "reference")
    if len(keep) > MAX_KEEP or any(len(k) > MAX_KEEP_TEXT for k in keep):
        raise Invalid(
            "refine.keep_too_long",
            "keep takes at most {max} lines of {max_text} characters",
            max=MAX_KEEP,
            max_text=MAX_KEEP_TEXT,
        )
    if len(rules) > MAX_RULES:
        raise Invalid(
            "prompt.rules_too_long", "the rules are longer than {max} characters", max=MAX_RULES
        )


def _proposal(reply: str) -> tuple[str, str, list[dict], str]:
    """``(prompt, reason, lines, note)`` from the reply: its JSON when it answered in the
    requested format, else the whole reply as the proposal and a note that says so."""
    loaded = reply_object(reply)
    note = ""
    if loaded and isinstance(loaded.get("prompt"), str) and loaded["prompt"].strip():
        proposed = " ".join(loaded["prompt"].split())
        reason = str(loaded.get("reason") or "").strip()
        lines = [
            {
                "label": str(x["label"]),
                "verdict": "differs" if x.get("verdict") == "differs" else "matches",
            }
            for x in loaded.get("lines") or []
            if isinstance(x, dict) and x.get("label")
        ]
    else:
        # Say so rather than pretend the format was followed; the page shows the note.
        proposed = " ".join(reply.split())
        reason, lines = "", []
        note = "the model did not answer in the requested format, so its whole reply is shown as the proposal"
        if not proposed:
            raise Invalid(
                "writer.empty_answer", "the writer's model answered with nothing; try again"
            )
    return proposed, reason, lines, note
