"""What the tests stand a host in with: two described tools on a list, a scripted model."""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from workbench_agent import Answer, Caller, ToolRegistry, Words

DESCRIBED = [
    {
        "name": "add",
        "description": "Add a line to the list.",
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {"text": {"type": "string", "minLength": 1}},
            "required": ["text"],
        },
        "outputSchema": {"type": "object"},
    },
    {
        "name": "read",
        "description": "Read the list.",
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
        "outputSchema": {"type": "object"},
        "annotations": {"readOnlyHint": True},
    },
]


class Full(Exception):
    """The fake host's own refusal."""

    code = "list.full"
    message = "the list is full"


def add(args: dict, caller: Caller) -> Answer:
    lines = caller.part("list")
    if len(lines) >= 3:
        raise Full
    lines.append(args["text"])
    return Answer({"at": len(lines) - 1})


def read(args: dict, caller: Caller) -> Answer:
    lines = caller.part("list")
    return Answer({"count": len(lines)}, text="\n".join(lines))


def registry() -> ToolRegistry:
    tools = ToolRegistry(DESCRIBED)
    tools.register("add", add, needs=("list",))
    tools.register("read", read, needs=("list",))
    tools.check()
    return tools


WORDS = Words(
    refused=lambda why: f"refused: {why}",
    stopped=lambda: "stopped",
    limited=lambda max_calls: f"limited to {max_calls}",
    left=lambda calls: f"{calls} left",
)


@dataclass
class Call:
    """A call a scripted reply asks for; ``raw`` is sent in place of ``args`` when that is None
    (arguments that are not JSON)."""

    id: str
    name: str
    args: dict | None = field(default_factory=dict)
    raw: str = "{}"


@dataclass
class Reply:
    text: str = ""
    calls: list[Call] = field(default_factory=list)


class Model(FunctionModel):
    """Answers each request with the next scripted reply, and keeps what it was sent and the
    names of the tools it was offered."""

    def __init__(self, *replies: Reply) -> None:
        super().__init__(self._answer)
        self.replies = list(replies)
        self.sent: list[list[ModelMessage]] = []
        self.menus: list[list[str]] = []

    def _answer(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        self.sent.append(list(messages))
        self.menus.append([tool.name for tool in info.function_tools])
        reply = self.replies.pop(0) if self.replies else Reply("done.")
        parts: list = [TextPart(reply.text)] if reply.text else []
        for call in reply.calls:
            args = call.raw if call.args is None else call.args
            parts.append(ToolCallPart(call.name, args, call.id))
        return ModelResponse(parts=parts)


def told(model: Model, call_id: str) -> str:
    """What the model was told of a call, in the request after it."""
    for messages in model.sent:
        for message in messages:
            for part in message.parts:
                if getattr(part, "tool_call_id", None) == call_id and part.part_kind in (
                    "tool-return",
                    "retry-prompt",
                ):
                    return (
                        part.model_response_str()
                        if part.part_kind == "tool-return"
                        else (part.model_response())
                    )
    raise AssertionError(f"the model was never told of {call_id}")
