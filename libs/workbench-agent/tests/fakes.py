"""What the tests stand a host in with: two described tools on a list, a scripted model."""

from __future__ import annotations

from dataclasses import dataclass, field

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
)


@dataclass
class Call:
    id: str
    name: str
    args: dict | None = field(default_factory=dict)
    error: str | None = None
    raw: str | None = "{}"


@dataclass
class Reply:
    text: str = ""
    calls: list[Call] = field(default_factory=list)


class Model:
    """Answers each request with the next scripted reply, and keeps what it was sent."""

    def __init__(self, *replies: Reply) -> None:
        self.replies = list(replies)
        self.sent: list[list[dict]] = []
        self.menus: list[list[dict]] = []

    def complete_tools(self, messages: list[dict], tools: list[dict]) -> Reply:
        self.sent.append([dict(m) for m in messages])
        self.menus.append(tools)
        return self.replies.pop(0) if self.replies else Reply("done.")
