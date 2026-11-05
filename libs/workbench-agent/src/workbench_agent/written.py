"""Written calls: a model that cannot be offered tools writes the calls it wants, as JSON.

:class:`Written` is a turn's model (``complete_tools``) over a plain ``complete(messages) ->
str``. The tools and how to answer are added to the system message in the host's words
(:class:`WrittenWords`), the turn's own messages (the calls asked for, the tools' answers) are
said again as text, and the reply ``{"say": "...", "calls": [{"tool": "...", "args": {...}}]}``
is read back as calls. A reply with no such object is the model's words alone, and the turn ends.

:class:`Fallback` asks one model and, once it refuses (the host names the exceptions), another for
the rest of the turn: a model offered tools first, then the same one writing its calls.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from .turn import Model, Reply

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class Plain(Protocol):
    """A model that only answers in text."""

    def complete(self, messages: list[dict]) -> str: ...


@dataclass(frozen=True)
class WrittenWords:
    """What a model that writes its calls is told, in the host's words: ``how`` to answer, given
    the tools (one JSON object a line: ``tool``, ``description``, ``args`` as a JSON Schema), and
    what a tool ``answered``, given its name and its answer."""

    how: Callable[[str], str]
    answered: Callable[[str, str], str]


@dataclass(frozen=True)
class WrittenCall:
    """One call read from a reply. ``args`` is None when what was written is not a call (``error``
    says why); ``raw`` is the arguments as written."""

    id: str
    name: str
    args: dict | None
    error: str = ""
    raw: str = "{}"


@dataclass(frozen=True)
class WrittenReply:
    text: str
    calls: list[WrittenCall] = field(default_factory=list)


def listed(tools: list[dict]) -> str:
    """The offered tools (OpenAI's shape) as a model reads them: one JSON object a line."""
    lines = []
    for tool in tools:
        described = tool["function"]
        shown = {
            "tool": described["name"],
            "description": described["description"],
            "args": described["parameters"],
        }
        lines.append(json.dumps(shown, ensure_ascii=False))
    return "\n".join(lines)


def written_object(text: str) -> dict | None:
    """The JSON object in a reply, if there is one, allowing a code fence or a lead-in."""
    text = _FENCE.sub("", text.strip())
    inner = text[text.find("{") : text.rfind("}") + 1] if "{" in text else ""
    for candidate in (text, inner):
        try:
            loaded = json.loads(candidate) if candidate else None
        except ValueError:
            continue
        if isinstance(loaded, dict):
            return loaded
    return None


class Written:
    """A turn's model over one that only answers in text. One is made per turn: it numbers the
    calls it reads."""

    def __init__(self, model: Plain, words: WrittenWords) -> None:
        self.model = model
        self.words = words
        self._made = 0

    def complete_tools(self, messages: list[dict], tools: list[dict]) -> WrittenReply:
        return self._read(self.model.complete(self._said(messages, tools)))

    def _said(self, messages: list[dict], tools: list[dict]) -> list[dict]:
        """The messages as a model without tools reads them: how to answer after the system's
        words, a call it asked for as the JSON it wrote, the tools' answers as the next line."""
        how = self.words.how(listed(tools))
        plain: list[dict] = []
        names: dict[str, str] = {}
        for message in messages:
            if message["role"] == "tool":
                told = self.words.answered(
                    names.get(message["tool_call_id"], ""), message["content"]
                )
                _add(plain, "user", told)
            elif message.get("tool_calls"):
                names.update((c["id"], c["function"]["name"]) for c in message["tool_calls"])
                _add(plain, "assistant", _rewritten(message))
            else:
                _add(plain, message["role"], message.get("content") or "")
        if plain and plain[0]["role"] == "system":
            plain[0] = {"role": "system", "content": f"{plain[0]['content']}\n\n{how}"}
            return plain
        return [{"role": "system", "content": how}, *plain]

    def _read(self, text: str) -> WrittenReply:
        loaded = written_object(text)
        if loaded is None or not ({"say", "calls"} & loaded.keys()):
            return WrittenReply(text.strip())
        said = loaded.get("say")
        asked = loaded.get("calls")
        calls = [self._call(one) for one in asked] if isinstance(asked, list) else []
        return WrittenReply(said.strip() if isinstance(said, str) else "", calls)

    def _call(self, one: Any) -> WrittenCall:
        self._made += 1
        call_id = f"w{self._made}"
        if not isinstance(one, dict) or not isinstance(one.get("tool"), str):
            return WrittenCall(call_id, "", None, "a call is an object with tool and args")
        args = one.get("args", {})
        raw = json.dumps(args, ensure_ascii=False)
        if not isinstance(args, dict):
            return WrittenCall(call_id, one["tool"], None, "its arguments are not an object", raw)
        return WrittenCall(call_id, one["tool"], args, raw=raw)


def _add(plain: list[dict], role: str, content: str) -> None:
    """One more message; a second in a row from the same side joins the first, since a model
    without tools often takes only alternating sides."""
    if plain and plain[-1]["role"] == role and role != "system":
        plain[-1] = {"role": role, "content": f"{plain[-1]['content']}\n\n{content}"}
    else:
        plain.append({"role": role, "content": content})


def _rewritten(message: dict) -> str:
    """The calls a model asked for, as the JSON it wrote them in."""
    calls = []
    for call in message["tool_calls"]:
        asked = call["function"]
        try:
            args = json.loads(asked.get("arguments") or "{}")
        except ValueError:
            args = asked.get("arguments")
        calls.append({"tool": asked["name"], "args": args})
    return json.dumps({"say": message.get("content") or "", "calls": calls}, ensure_ascii=False)


class Fallback:
    """A turn's model that asks ``first`` and, once it raised one of ``on``, ``then`` for the rest
    of the turn. ``fell`` says it did."""

    def __init__(self, first: Model, then: Model, on: tuple[type[Exception], ...]) -> None:
        self.first = first
        self.then = then
        self.on = on
        self.fell = False

    def complete_tools(self, messages: list[dict], tools: list[dict]) -> Reply:
        if not self.fell:
            try:
                return self.first.complete_tools(messages, tools)
            except self.on:
                self.fell = True
        return self.then.complete_tools(messages, tools)
