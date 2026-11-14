"""Written calls: a model that cannot be offered tools writes the calls it wants, as JSON.

:class:`WrittenModel` is a PydanticAI model over another one. It sends the request with no tools:
the tools and how to answer are added to the instructions in the host's words
(:class:`WrittenWords`), and the turn's own messages (the calls asked for, the tools' answers) are
said again as text. The reply ``{"say": "...", "calls": [{"tool": "...", "args": {...}}]}`` is
read back as calls, which the loop then makes as it makes any. A reply with no such object is the
model's words alone, and the turn ends.

:class:`Fallback` asks one model and, once it refuses (the host's test of the error), another for
the rest of the turn: a model offered tools first, then the same one writing its calls.
PydanticAI's own ``FallbackModel`` decides again on every request, so it is not used here.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, cast

from pydantic_ai import InstructionPart
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import Model, ModelRequestParameters
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


@dataclass(frozen=True)
class WrittenWords:
    """What a model that writes its calls is told, in the host's words: ``how`` to answer, given
    the tools (one JSON object a line: ``tool``, ``description``, ``args`` as a JSON Schema), and
    what a tool ``answered``, given its name and its answer."""

    how: Callable[[str], str]
    answered: Callable[[str, str], str]


def listed(tools: list[dict[str, object]]) -> str:
    """The offered tools (``name``, ``description``, ``parameters``) as a model reads them: one
    JSON object a line."""
    lines: list[str] = []
    for tool in tools:
        shown = {
            "tool": tool["name"],
            "description": tool["description"],
            "args": tool["parameters"],
        }
        lines.append(json.dumps(shown, ensure_ascii=False))
    return "\n".join(lines)


def written_object(text: str) -> dict[str, object] | None:
    """The JSON object in a reply, if there is one, allowing a code fence or a lead-in."""
    text = _FENCE.sub("", text.strip())
    inner = text[text.find("{") : text.rfind("}") + 1] if "{" in text else ""
    for candidate in (text, inner):
        try:
            loaded = json.loads(candidate) if candidate else None
        except ValueError:
            continue
        if isinstance(loaded, dict):
            return cast("dict[str, object]", loaded)
    return None


class WrittenModel(WrapperModel):
    """A model over one that is not offered tools. One is made per turn: it numbers the calls it
    reads (``w1``, ``w2``, …)."""

    def __init__(self, wrapped: Model, words: WrittenWords) -> None:
        super().__init__(wrapped)
        self.words = words
        self._made = 0

    async def request(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
    ) -> ModelResponse:
        params = self._bare(model_request_parameters)
        response = await self.wrapped.request(plainly(messages, self.words), model_settings, params)
        return self._read(response)

    def _bare(self, params: ModelRequestParameters) -> ModelRequestParameters:
        """The request with no tools, how to write them added to the instructions."""
        tools: list[dict[str, object]] = [
            {"name": t.name, "description": t.description, "parameters": t.parameters_json_schema}
            for t in params.function_tools
        ]
        how = InstructionPart(content=self.words.how(listed(tools)))
        return replace(
            params,
            function_tools=[],
            instruction_parts=[*(params.instruction_parts or []), how],
        )

    def _read(self, response: ModelResponse) -> ModelResponse:
        text = "".join(p.content for p in response.parts if isinstance(p, TextPart))
        loaded = written_object(text)
        if loaded is None or not ({"say", "calls"} & loaded.keys()):
            return replace(response, parts=[TextPart(text.strip())])
        say = loaded.get("say")
        parts: list[Any] = [TextPart(say.strip())] if isinstance(say, str) and say.strip() else []
        asked = loaded.get("calls")
        calls = cast("list[object]", asked) if isinstance(asked, list) else []
        parts.extend(self._call(one) for one in calls)
        return replace(response, parts=parts)

    def _call(self, one: object) -> ToolCallPart:
        """A call as written. What is not one is still a call, of no tool or with arguments that
        are not an object, so the loop refuses it and the model is told."""
        self._made += 1
        call_id = f"w{self._made}"
        asked = cast("dict[str, object]", one) if isinstance(one, dict) else {}
        tool = asked.get("tool")
        if not isinstance(tool, str):
            return ToolCallPart("", "a call is an object with tool and args", call_id)
        args = asked.get("args", {})
        if isinstance(args, dict):
            return ToolCallPart(tool, cast("dict[str, Any]", args), call_id)
        # Not JSON on purpose: the loop refuses arguments it cannot read, and says so.
        raw = json.dumps(args, ensure_ascii=False)
        return ToolCallPart(tool, f"its arguments are not an object: {raw}", call_id)


def plainly(messages: list[ModelMessage], words: WrittenWords) -> list[ModelMessage]:
    """The messages as a model without tools reads them: a call it asked for as the JSON it
    wrote, the tools' answers as the next line from the person's side."""
    plain: list[ModelMessage] = []
    names: dict[str, str] = {}
    for message in messages:
        if isinstance(message, ModelResponse):
            names.update(
                (p.tool_call_id, p.tool_name) for p in message.parts if isinstance(p, ToolCallPart)
            )
            plain.append(replace(message, parts=[TextPart(_rewritten(message))]))
        else:
            plain.append(_told(message, names, words))
    return plain


def _told(request: ModelRequest, names: dict[str, str], words: WrittenWords) -> ModelRequest:
    """A request's parts as one line of text from the person's side (a model without tools often
    takes only alternating sides); the system's words stay as they are."""
    kept: list[Any] = []
    lines: list[str] = []
    for part in request.parts:
        if isinstance(part, ToolReturnPart):
            told = part.model_response_str()
            lines.append(words.answered(names.get(part.tool_call_id, part.tool_name), told))
        elif isinstance(part, UserPromptPart):
            lines.append(part.content if isinstance(part.content, str) else str(part.content))
        else:
            kept.append(part)
    if lines:
        kept.append(UserPromptPart("\n\n".join(lines)))
    return replace(request, parts=kept)


def _rewritten(response: ModelResponse) -> str:
    """A reply as the model wrote it: its words, and its calls as the JSON it wrote them in."""
    text = "".join(p.content for p in response.parts if isinstance(p, TextPart))
    calls = [
        {"tool": p.tool_name, "args": _args(p)}
        for p in response.parts
        if isinstance(p, ToolCallPart)
    ]
    if not calls:
        return text
    return json.dumps({"say": text, "calls": calls}, ensure_ascii=False)


def _args(part: ToolCallPart) -> Any:
    try:
        return part.args_as_dict()
    except ValueError:
        return part.args


class Fallback(WrapperModel):
    """A model that asks ``first`` and, when its first request fails with an error ``refuses``
    says yes to, ``then`` for the rest of the turn. ``fell`` says it did. One is made per turn.
    Only the first request decides: a model that took the tools once takes them, and a later
    400 (a context too long, a malformed history) is that error, not a refusal of tools."""

    def __init__(self, first: Model, then: Model, refuses: Callable[[Exception], bool]) -> None:
        super().__init__(first)
        self.then = then
        self.refuses = refuses
        self.fell = False
        self.asked = False

    async def request(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
    ) -> ModelResponse:
        if not self.fell:
            first, self.asked = not self.asked, True
            try:
                return await self.wrapped.request(
                    messages, model_settings, model_request_parameters
                )
            except Exception as failed:
                if not first or not self.refuses(failed):
                    raise
                self.fell = True
        return await self.then.request(messages, model_settings, model_request_parameters)
