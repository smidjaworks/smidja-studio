"""The planner: a model splits what the person asks into a plan of steps (recipes canvas, R4).

The model is offered the steps as tools (one per registered step, described from its registry
entry: what it gives, which earlier answers each arg may take, its args' schema). The turn runs
in **plan mode**: a call is not made, it is written down as a step of the plan and answered
with what it would give, so the model can hand that on (``{"from": "s3"}``) to the next. What
the person asked, and what the run is made on, come with the message; a plan already there is
sent too, so the model changes it rather than starting over. The plan is checked when the turn
ends; its problems come back with it, for the person to see.

The words the model is told of a refused or stopped call are the board chat's (the same
sentences); the planner's own prompts are ``recipes.plan.*``.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from dataclasses import dataclass, field

from sprite_workbench.web.errors import Invalid
from workbench_agent import (
    Answer,
    Caller,
    ChatLine,
    Fallback,
    Table,
    Turn,
    Words,
    WrittenModel,
    WrittenWords,
    arun_turn,
)

from .. import model_prompts
from ..model_prompts import json_reply
from .plan import MAX_STEPS, check_plan
from .steps import STEPS, Step, listed

MAX_CALLS = MAX_STEPS
# The part a plan-mode caller carries: the plan being written.
PART = "plan"

Render = Callable[..., str]


def _link_schema(step: Step, arg: str) -> dict:
    kinds = ", ".join(step.takes.get(arg, ()))
    return {
        "type": "object",
        "description": f"An earlier step's answer: its id (it gives {kinds or 'anything'}).",
        "properties": {"from": {"type": "string"}},
        "required": ["from"],
    }


def describe_tool(step: Step) -> dict:
    """A step as a tool the planner's model is offered: its args' schema, with an arg an earlier
    step fills taken as ``{"from": "<step id>"}``, and ``stop`` to park the run after it."""
    schema = copy.deepcopy(step.schema) or {"type": "object", "properties": {}}
    properties = dict(schema.get("properties") or {})
    properties.pop("on", None)
    for arg in step.takes:
        properties[arg] = _link_schema(step, arg)
    if not step.stops:
        properties["stop"] = {
            "type": "boolean",
            "description": "Park the run after this step, for the person to look.",
        }
    schema["properties"] = properties
    takes = "; ".join(f"{arg} takes {', '.join(kinds)}" for arg, kinds in step.takes.items())
    description = f"{step.label or step.id}. Gives {step.gives}." + (f" {takes}." if takes else "")
    if step.stops:
        description += " Stops for the person."
    return {"name": step.id, "description": description, "inputSchema": schema}


def plan_tools() -> list[dict]:
    """Every registered step as a tool, in registration order; a test's steps left out."""
    ids = {s["id"] for s in listed()}
    return [describe_tool(step) for step in STEPS.values() if step.id in ids]


@dataclass
class Planning:
    """The plan a turn writes: a step per call, each answered with what it will give."""

    on: dict
    steps: list[dict] = field(default_factory=list)

    def add(self, name: str, args: dict) -> Answer:
        step = STEPS[name]
        args = dict(args)
        stop = bool(args.pop("stop", False))
        known = {s["id"] for s in self.steps}
        for arg, value in args.items():
            if isinstance(value, dict) and set(value) == {"from"} and value["from"] not in known:
                raise Invalid(
                    "recipe.from_unknown",
                    "{arg} takes from {source}, which is not a step here",
                    arg=arg,
                    source=str(value["from"]),
                )
        if len(self.steps) >= MAX_STEPS:
            raise Invalid("recipe.plan_too_long", "a recipe has at most {max} steps", max=MAX_STEPS)
        step_id = f"s{len(self.steps) + 1}"
        if name == "read_board":
            args["on"] = dict(self.on)
        spec: dict = {"id": step_id, "step": name, "args": args}
        if stop:
            spec["stop"] = True
        self.steps.append(spec)
        return Answer(
            {"step": step_id, "gives": step.gives},
            text=f"planned as step {step_id}; it will give {step.gives}",
        )


def _handler(name: str):
    def planned(args: dict, caller: Caller) -> Answer:
        return caller.part(PART).add(name, args)

    return planned


def plan_registry(tools_class):
    """The step tools, each handler writing its call into the caller's plan."""
    registry = tools_class(plan_tools())
    for tool in plan_tools():
        registry.register(tool["name"], _handler(tool["name"]), needs=(PART,))
    return registry


def _steps_text() -> str:
    return "\n".join(
        f"- {s['id']}: {s['label']}; gives {s['gives']}"
        + (" (stops for the person)" if s["stops"] else "")
        for s in listed()
    )


def build_messages(
    text: str, on_text: str, current: list[dict] | None, *, prompts: Render
) -> list[ChatLine]:
    system: ChatLine = {
        "role": "system",
        "content": prompts("recipes.plan.system", max_calls=MAX_CALLS, steps=_steps_text()),
    }
    plan = json.dumps(current, ensure_ascii=False, indent=1) if current else "(none yet)"
    line = prompts("recipes.plan.turn", text=text, on=on_text, plan=plan)
    return [system, {"role": "user", "content": line}]


def words(prompts: Render) -> Words:
    return Words(
        refused=lambda why: prompts("board.chat.refused", why=why),
        stopped=lambda: prompts("board.chat.stopped"),
        limited=lambda max_calls: prompts("board.chat.limited", max_calls=max_calls),
    )


def written_words(prompts: Render) -> WrittenWords:
    def how(tools: str) -> str:
        shape = json_reply(prompts, "board.chat.written.reply")
        return "\n".join([prompts("board.chat.written", tools=tools), shape])

    return WrittenWords(
        how=how,
        answered=lambda tool, told: prompts("board.chat.written.answer", tool=tool, told=told),
    )


@dataclass(frozen=True)
class Planned:
    """What a planning turn made: the steps, the model's words, its calls, and the plan's
    problems (empty when it can run)."""

    steps: list[dict]
    said: str
    calls: list[dict]
    problems: list[dict]


def _problems(steps: list[dict]) -> list[dict]:
    if not steps:
        return []
    try:
        check_plan(steps)
    except Invalid as refused:
        return refused.errors or [refused.body()]
    return []


async def plan(
    model,
    registry,
    *,
    text: str,
    on: dict,
    on_text: str,
    current: list[dict] | None,
    refuses: Callable[[BaseException], bool],
    watcher=None,
    recorder=None,
) -> Planned:
    """One planning turn: the model, offered the step tools in plan mode, writes the plan."""
    planning = Planning(on)
    prompts = model_prompts.render
    table = Table(
        registry,
        Caller("planner", {PART: planning}),
        words(prompts),
        **({"watcher": watcher} if watcher is not None else {}),
        max_calls=MAX_CALLS,
        refusals=(Invalid,),
        recorder=recorder,
    )
    written = WrittenModel(model, written_words(prompts))
    turn = Turn()
    await arun_turn(
        Fallback(model, written, refuses),
        table,
        build_messages(text, on_text, current, prompts=prompts),
        turn,
    )
    steps = planning.steps or list(current or [])
    return Planned(steps, turn.text, [dict(row) for row in turn.calls], _problems(steps))
