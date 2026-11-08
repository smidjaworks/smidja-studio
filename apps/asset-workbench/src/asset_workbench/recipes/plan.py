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

from .steps import step_of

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


def flat_steps(steps: list[dict]) -> list[dict]:
    """Every step of a plan in order, a loop's own steps where the loop is."""
    out: list[dict] = []
    for spec in steps:
        if isinstance(spec, dict) and isinstance(spec.get("loop"), dict):
            out.append(spec)
            out.extend(s for s in spec["loop"].get("steps") or [] if isinstance(s, dict))
        elif isinstance(spec, dict):
            out.append(spec)
    return out


def _problem(code: str, message: str, at: str, **params) -> dict:
    text = message.format(**params) if params else message
    return {"code": code, "message": text, "field": at, "params": params}


def _check_loop(spec: dict, at: str) -> list[dict]:
    loop = spec["loop"]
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
    elif any(isinstance(s, dict) and "loop" in s for s in inner):
        problems.append(_problem("recipe.loop_nested", "a loop cannot hold another loop", at))
    return problems


def _check_step(spec: dict, at: str, seen: dict[str, str], later: set[str]) -> list[dict]:
    known = step_of(spec.get("step", ""))
    if known is None:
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
    found = step_of(str(spec.get("step", "")))
    return found.gives if found else "?"


def check_plan(steps) -> None:
    """Refuse a plan that cannot run, naming every problem (``recipe.plan_invalid``)."""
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
        if isinstance(spec.get("loop"), dict):
            problems += _check_loop(spec, spec.get("id", "?"))
            inner = [
                s
                for s in spec["loop"].get("steps") or []
                if isinstance(s, dict) and "loop" not in s
            ]
            later = {str(s.get("id")) for s in inner}
            for one in inner:
                problems += _check_step(one, str(one.get("id", "?")), seen, later)
                seen[str(one.get("id"))] = _gives(one)
            seen[str(spec.get("id"))] = "rounds"
        else:
            problems += _check_step(spec, str(spec.get("id", "?")), seen, set())
            seen[str(spec.get("id"))] = _gives(spec)
    if problems:
        raise Invalid(
            "recipe.plan_invalid",
            "the recipe cannot run: {count} problems",
            count=len(problems),
            errors=problems,
        )
