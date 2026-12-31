"""A turn: the model and the tools in turn, until the model answers with no call, ``max_calls``
calls were made, or the host stops it. A turn that spent its calls is asked once more, with no
call run, so it ends on the model's words and not on a refused call.

PydanticAI runs the loop and speaks each provider's format (docs/adr/0001): the model is any
PydanticAI ``Model`` the host built (an OpenAI-compatible, Anthropic or Gemini one, a
:class:`~workbench_agent.written.WrittenModel`, a test's ``FunctionModel``). What is ours stays
here: each offered tool is one wrapper (:mod:`.bridge`) that calls the registry, makes the call's
row ``{id, tool, args, status, result | error}``, checks *stop* and the limit, and tells the model
a refusal in the host's words (:class:`Words`). A :class:`Watcher` hears the rows as they are
made; a :class:`~workbench_agent.record.Recorder` is handed the whole turn when it ends.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

from pydantic_ai import Agent, UsageLimits
from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import Model

from .record import Recorder, TurnRecord, Usage
from .shapes import CallRow, ChatLine, Described
from .tools import Answer, Caller, ToolRegistry

MAX_CALLS = 12
# From this many calls left, a call's answer says how many are.
WARN_AT = 3

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Words:
    """What a model is told of a call that was not made, in the host's words; ``left`` is added
    to a call's answer when few calls are left (how many), so the model spends them well."""

    refused: Callable[[str], str]
    stopped: Callable[[], str]
    limited: Callable[[int], str]
    left: Callable[[int], str] = lambda calls: f"({calls} calls left in this turn)"


class Watcher:
    """What a host hears of a turn, and how it stops one. This one hears nothing."""

    def should_stop(self) -> bool:
        return False

    def calling(self, rows: list[CallRow], asked: CallRow) -> None:
        """``asked`` is about to be made, after ``rows``."""

    def called(self, rows: list[CallRow]) -> None:
        """The last of ``rows`` was just made (or refused)."""


@dataclass
class Turn:
    """What a turn did: the model's words, a row per call, why it ended early if it did, what it
    used, and the run's messages (PydanticAI's, for a recorder). ``wrapped`` once a limited turn
    was asked for its last words."""

    text: str = ""
    calls: list[CallRow] = field(default_factory=list[CallRow])
    stopped: bool = False
    limited: bool = False
    wrapped: bool = False
    usage: Usage = field(default_factory=Usage)
    messages: list[ModelMessage] = field(default_factory=list[ModelMessage])


@dataclass(frozen=True)
class Table:
    """What a turn is run with: the tools, who calls them and the host's side of it. ``skip``
    names tools the model is not offered; ``refusals`` are the handlers' own refusals (exceptions
    with a ``code`` and a ``message``), told to the model like the registry's. With ``pictures``
    a tool's image goes to the model as an image (a model that sees them); without, the model
    reads the tool's words only. From ``warn_at`` calls left, each answer says how many are.
    ``recorder`` is handed the turn once it ends, however it ends."""

    tools: ToolRegistry
    caller: Caller
    words: Words
    watcher: Watcher = field(default_factory=Watcher)
    max_calls: int = MAX_CALLS
    warn_at: int = WARN_AT
    skip: frozenset[str] = frozenset()
    refusals: tuple[type[Exception], ...] = ()
    pictures: bool = False
    recorder: Recorder | None = None


def offered(tools: ToolRegistry, caller: Caller, skip: Iterable[str] = ()) -> list[Described]:
    """The tools ``caller`` can reach, as they are described, but those skipped."""
    left_out = set(skip)
    return [tool for tool in tools.tools(caller) if tool["name"] not in left_out]


def run_turn(
    model: Model, table: Table, messages: Sequence[ChatLine], turn: Turn | None = None
) -> Turn:
    """:func:`arun_turn` from sync code with no loop running (a script, a test). Code on a loop
    awaits :func:`arun_turn`."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(arun_turn(model, table, messages, turn))
    raise RuntimeError("run_turn is called with no loop running; on a loop, await arun_turn")


async def arun_turn(
    model: Model, table: Table, messages: Sequence[ChatLine], turn: Turn | None = None
) -> Turn:
    """The model and the tools in turn. ``messages`` are the system's words, the chat so far and
    this turn's line (``{role, content}``, the last a ``user``'s). Rows are added to ``turn`` as
    they are made, so a turn the model fails part-way still says what it did; one cancelled is
    ``stopped``, its record kept before the cancel goes on. The host's sync
    side (each tool's call with its watcher, the recorder) runs in a worker thread, so the loop
    never waits on it."""
    turn = turn if turn is not None else Turn()
    started = time.monotonic()
    ended = "failed"
    try:
        try:
            await _drive(model, table, messages, turn)
        except (UnexpectedModelBehavior, UsageLimitExceeded) as spent:
            # PydanticAI's own limits (a tool's retries, the requests) are the turn's limit.
            if isinstance(spent, UnexpectedModelBehavior) and not _retries_spent(spent):
                raise
            turn.limited = True
        ended = _ending(turn)
        return turn
    except asyncio.CancelledError:  # the host gave up on it (its page left): a stop
        turn.stopped = True
        ended = "stopped"
        raise
    finally:
        if table.recorder is not None:
            await _recorded(table.recorder, _record(model, turn, ended, started))


def _retries_spent(behaviour: UnexpectedModelBehavior) -> bool:
    """Whether PydanticAI gave up because a tool (or the output) was retried too often."""
    return "retries" in behaviour.message


async def _recorded(recorder: Recorder, record: TurnRecord) -> None:
    """The turn handed to its recorder; one that fails is logged, and the turn stands."""
    try:
        await asyncio.to_thread(recorder.turn, record)
    except Exception:
        log.exception("the turn's record was not kept")


async def _drive(model: Model, table: Table, messages: Sequence[ChatLine], turn: Turn) -> None:
    from .bridge import Bridge  # the bridge needs Turn, defined above

    instructions, past, line = split(messages)
    bridge = Bridge(table, turn)
    agent = Agent(
        model,
        instructions=instructions or None,
        deps_type=type(None),
        toolsets=[bridge.toolset()],
        retries=table.max_calls,
    )
    said: list[str] = []
    limits = UsageLimits(request_limit=2 * table.max_calls + 4)
    async with agent.iter(line, message_history=past, usage_limits=limits) as run:
        try:
            async for node in run:
                if Agent.is_call_tools_node(node):
                    said.extend(_words(node.model_response))
                    turn.text = "\n\n".join(said)
                    async with node.stream(run.ctx) as events:
                        await bridge.follow(node.model_response, events)
                elif Agent.is_model_request_node(node) and _ends(table, turn):
                    break
        finally:
            turn.text = "\n\n".join(said)
            turn.usage = Usage.of(run.usage)
            turn.messages = run.new_messages()


def _ends(table: Table, turn: Turn) -> bool:
    """Whether the turn ends before the model is asked again. One that spent its calls is asked
    once more: it was told so, and answers in words (a call it still asks is not run)."""
    if not turn.stopped and table.watcher.should_stop():
        turn.stopped = True
    if turn.stopped or not turn.limited:
        return turn.stopped
    ends, turn.wrapped = turn.wrapped, True
    return ends


def split(messages: Sequence[ChatLine]) -> tuple[str, list[ModelMessage], str]:
    """Our messages as PydanticAI takes them: the system's words as instructions, the chat so far
    as the history (a turn's calls as calls, :func:`_replayed`), the last line as the prompt."""
    system = [m["content"] for m in messages if m["role"] == "system"]
    rest = [m for m in messages if m["role"] != "system"]
    if not rest or rest[-1]["role"] != "user":
        raise ValueError("a turn's messages end with the person's line")
    past: list[ModelMessage] = []
    for at, message in enumerate(rest[:-1]):
        content = message["content"]
        if message["role"] == "user":
            past.append(ModelRequest(parts=[UserPromptPart(content)]))
            continue
        past.extend(_replayed(message.get("calls", []), at))
        if content:
            past.append(ModelResponse(parts=[TextPart(content)]))
    return "\n\n".join(system), past, rest[-1]["content"]


def _replayed(calls: Sequence[CallRow], at: int) -> list[ModelMessage]:
    """An earlier turn's calls as the model made them, and what each was answered. Their ids are
    made here: a provider wants each used once in a request, and the rows' own can repeat
    between turns (a :class:`~workbench_agent.written.WrittenModel` counts from one in each)."""
    if not calls:
        return []
    asked = [
        ToolCallPart(row["tool"], row["args"], f"past_{at}_{n}") for n, row in enumerate(calls)
    ]
    answers = [
        ToolReturnPart(call.tool_name, _answered(row), call.tool_call_id)
        for call, row in zip(asked, calls, strict=True)
    ]
    return [ModelResponse(parts=asked), ModelRequest(parts=answers)]


def _answered(row: CallRow) -> str:
    """What an earlier call answered, in short: why not, the id it made, or that it was done."""
    if row["status"] != "done":
        error = row.get("error")
        return f"{row['status']}: {error['message']} ({error['code']})" if error else row["status"]
    if "result" in row:
        return json.dumps(row["result"])
    return "done (its answer is not repeated here)"


def _words(response: ModelResponse) -> list[str]:
    text = "".join(part.content for part in response.parts if isinstance(part, TextPart))
    return [text.strip()] if text.strip() else []


def _ending(turn: Turn) -> str:
    if turn.stopped:
        return "stopped"
    return "limited" if turn.limited else "done"


def _record(model: Model, turn: Turn, ended: str, started: float) -> TurnRecord:
    return TurnRecord(
        model=getattr(model, "model_name", ""),
        # The host's own provider id (an audited model's), else PydanticAI's, which names the
        # client: every OpenAI-compatible provider is "openai" there.
        provider=getattr(model, "provider_id", None) or getattr(model, "system", ""),
        calls=list(turn.calls),
        usage=turn.usage,
        ms=int((time.monotonic() - started) * 1000),
        ended=ended,
        text=turn.text,
        messages=list(turn.messages),
    )


def told_of(answer: Answer) -> str:
    """A tool's answer as the model reads it."""
    return answer.text if answer.text is not None else json.dumps(answer.result)
