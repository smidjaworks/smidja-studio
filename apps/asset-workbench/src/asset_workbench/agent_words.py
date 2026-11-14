"""What a model is told of a tool call that was not made, and how a model that cannot be
offered tools writes its calls: the same sentences for every turn the app runs (the board's
chat, the recipes planner), from the ``board.chat.*`` model prompts."""

from __future__ import annotations

from workbench_agent import Words, WrittenWords

from .model_prompts import Render, json_reply


def words(prompts: Render) -> Words:
    """What the model is told of a call that was not made."""
    return Words(
        refused=lambda why: prompts("board.chat.refused", why=why),
        stopped=lambda: prompts("board.chat.stopped"),
        limited=lambda max_calls: prompts("board.chat.limited", max_calls=max_calls),
        left=lambda calls: prompts("board.chat.calls_left", left=calls),
    )


def written_words(prompts: Render) -> WrittenWords:
    """What a model that cannot be offered tools is told: the tools and how to write a call,
    and what a call it wrote answered."""

    def how(tools: str) -> str:
        shape = json_reply(prompts, "board.chat.written.reply")
        return "\n".join([prompts("board.chat.written", tools=tools), shape])

    return WrittenWords(
        how=how,
        answered=lambda tool, told: prompts("board.chat.written.answer", tool=tool, told=told),
    )
