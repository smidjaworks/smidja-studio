"""A recipe's plan, and the check it passes before it runs.

A plan is a list of steps, each ``{"id": "s2", "step": "render", "args": {...}, "stop": bool}``,
or a loop, ``{"id": "l1", "loop": {"steps": [...], "until": ..., "max": n, "stop_each": bool}}``.
An arg ``{"from": "s1"}`` is step s1's answer; ``{"from": ["s5", "s1"]}`` is the first of them
that has answered, which is how a loop feeds a round's answer to the next (the first round has
only s1). ``"stop": true`` parks the run after the step, so the person can look before it goes on.

A loop goes round ``max`` times at most, and ends sooner by ``until``:

- ``count``: only the count;
- ``matches``: the last step of a round answered ``{"matches": true}``;
- ``you``: it stops after each round and goes round again only when the person asks.

Loops are not nested. The check answers every problem at once, each with the step it is about.
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from .steps import is_owned, step_of

UNTIL = ("count", "matches", "you")
MAX_ROUNDS = 10
MAX_STEPS = 40


def from_ids(value) -> list[str]:
    """The step ids an arg takes its value from; none for a plain value."""
    if isinstance(value, dict) and set(value) == {"from"}:
        found = value["from"]
        ids = found if isinstance(found, list) else [found]
        return [i for i in ids if isinstance(i, str)]
    return []


def is_loop(spec: object) -> bool:
    """Whether a plan's entry is a loop: it names ``loop``, whatever that holds (the check says
    what is wrong with it); the check and the walk both ask this."""
    return isinstance(spec, dict) and "loop" in spec


def loop_of(spec: dict) -> dict:
    """A loop's own part; empty when it is not an object."""
    loop = spec.get("loop")
    return loop if isinstance(loop, dict) else {}


def _inner(spec: dict) -> list[dict]:
    steps = loop_of(spec).get("steps")
    return [s for s in steps if isinstance(s, dict)] if isinstance(steps, list) else []


def flat_steps(steps: list[dict]) -> list[dict]:
    """Every step of a plan in order, a loop's own steps where the loop is."""
    out: list[dict] = []
    for spec in steps:
        if is_loop(spec):
            out.append(spec)
            out.extend(_inner(spec))
        elif isinstance(spec, dict):
            out.append(spec)
    return out


def _problem(code: str, message: str, at: str, **params) -> dict:
    text = message.format(**params) if params else message
    return {"code": code, "message": text, "field": at, "params": params}


def _check_loop(spec: dict, at: str) -> list[dict]:
    loop = loop_of(spec)
    problems = []
    if loop.get("until", "count") not in UNTIL:
        problems.append(
            _problem(
                "recipe.until_unknown",
                "until must be one of {allowed}",
                at,
                allowed=", ".join(UNTIL),
            )
        )
    rounds = loop.get("max")
    if not (isinstance(rounds, int) and 1 <= rounds <= MAX_ROUNDS):
        problems.append(
            _problem("recipe.loop_max", "a loop goes round 1 to {max} times", at, max=MAX_ROUNDS)
        )
    inner = loop.get("steps")
    if not isinstance(inner, list) or not inner:
        problems.append(_problem("recipe.loop_empty", "a loop holds at least one step", at))
    elif any(is_loop(s) for s in inner):
        problems.append(_problem("recipe.loop_nested", "a loop cannot hold another loop", at))
    return problems


def _check_step(
    spec: dict, at: str, seen: dict[str, str], later: set[str], owned: bool
) -> list[dict]:
    known = step_of(spec.get("step"))
    # A step that runs only under an owner (the refine loop's) is no step of a plan of its own.
    if known is None or (is_owned(known.id) and not owned):
        return [
            _problem(
                "recipe.step_unknown", "there is no step {step}", at, step=str(spec.get("step"))
            )
        ]
    args = spec.get("args") or {}
    if not isinstance(args, dict):
        return [_problem("recipe.args_not_object", "a step's args are an object", at)]
    problems = []
    for name, value in args.items():
        for source in from_ids(value):
            if source not in seen and source not in later:
                problems.append(
                    _problem(
                        "recipe.from_unknown",
                        "{arg} takes from {source}, which is not a step here",
                        at,
                        arg=name,
                        source=source,
                    )
                )
            elif source in seen and name in known.takes and seen[source] not in known.takes[name]:
                problems.append(
                    _problem(
                        "recipe.from_wrong_kind",
                        "{arg} takes {wanted}, and {source} gives {given}",
                        at,
                        arg=name,
                        source=source,
                        wanted=", ".join(known.takes[name]),
                        given=seen[source],
                    )
                )
    return problems


def _gives(spec: dict) -> str:
    found = step_of(spec.get("step"))
    return found.gives if found else "?"


def check_plan(steps, *, owned: bool = False) -> None:
    """Refuse a plan that cannot run, naming every problem (``recipe.plan_invalid``). An
    ``owned`` plan (a refine loop's run) may name the steps only an owner runs."""
    if not isinstance(steps, list) or not steps:
        raise Invalid("recipe.plan_empty", "a recipe has at least one step")
    flat = flat_steps(steps)
    if len(flat) > MAX_STEPS:
        raise Invalid("recipe.plan_too_long", "a recipe has at most {max} steps", max=MAX_STEPS)
    problems: list[dict] = []
    ids = [spec.get("id") for spec in flat]
    for at in ids:
        if not isinstance(at, str) or not at or ids.count(at) > 1:
            problems.append(_problem("recipe.step_id", "each step has its own id", str(at)))
    # A loop's steps may take from a step later in the same loop: the round before's answer.
    seen: dict[str, str] = {}
    for spec in steps:
        if not isinstance(spec, dict):
            problems.append(_problem("recipe.step_not_object", "a step is an object", "?"))
            continue
        if is_loop(spec):
            problems += _check_loop(spec, str(spec.get("id", "?")))
            inner = [s for s in _inner(spec) if not is_loop(s)]
            later = {str(s.get("id")) for s in inner}
            for one in inner:
                problems += _check_step(one, str(one.get("id", "?")), seen, later, owned)
                seen[str(one.get("id"))] = _gives(one)
            seen[str(spec.get("id"))] = "rounds"
        else:
            problems += _check_step(spec, str(spec.get("id", "?")), seen, set(), owned)
            seen[str(spec.get("id"))] = _gives(spec)
    if problems:
        raise Invalid(
            "recipe.plan_invalid",
            "the recipe cannot run: {count} problems",
            count=len(problems),
            errors=problems,
        )
