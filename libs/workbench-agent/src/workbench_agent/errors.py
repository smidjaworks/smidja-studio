"""A tool call refused before its handler ran, or one whose handler failed. Each carries a
``code`` the host files its own refusals under, the ``message`` as a sentence and the ``params``
it was built from."""

from __future__ import annotations

from dataclasses import dataclass


class Said(Exception):
    """A call that did not end in an answer, in words: its ``code``, and its ``message`` made
    from ``template`` and the ``params``. Each kind names its own; this one is never raised."""

    code: str
    template: str

    def __init__(self, **params: object) -> None:
        self.params = params
        self.message = self.template.format(**params)
        super().__init__(self.message)


class Refused(Said):
    """A call that was not made: what a model is told, so it may try again."""

    code = "agent.refused"
    template = "the call was refused"


class NoTool(Refused):
    """No tool of that name is registered."""

    code = "agent.no_tool"
    template = "there is no tool {name}"


class NoPart(Refused):
    """The tool acts on a part of the workbench this caller was not given."""

    code = "agent.no_part"
    template = "{tool} needs {part}, which this caller cannot reach"


@dataclass(frozen=True)
class Problem:
    """One thing wrong with a call's arguments: ``field`` is its dotted path, None for the whole."""

    field: str | None
    why: str

    @property
    def said(self) -> str:
        return f"{self.field}: {self.why}" if self.field else self.why


class BadArgs(Refused):
    """The arguments do not fit the tool's schema; ``problems`` lists every way they do not, and
    ``why`` says the first few, so a model mends them in one try."""

    code = "agent.bad_args"
    template = "{tool}: {why}"

    def __init__(self, tool: str, problems: list[Problem]) -> None:
        self.problems = problems
        super().__init__(tool=tool, why=why_of(problems))


def why_of(problems: list[Problem], told: int = 5) -> str:
    """The first ``told`` problems as one line, with how many more there are."""
    said = "; ".join(p.said for p in problems[:told])
    more = len(problems) - told
    return f"{said}; and {more} more" if more > 0 else said


class Repeated(Refused):
    """A reading call asked again in one turn, with nothing changed since: its answer is already
    before the model, and asking again would only spend the turn's calls."""

    code = "agent.repeated_call"
    template = "{tool} was already asked just this in this turn; its answer is above, use it"


class Failed(Said):
    """A handler raised what is no refusal: a fault, logged by the host; the model is told the
    tool failed, and may go on without it. Its row is written ``failed``, not ``refused``, so a
    host that counts refusals does not count faults with them. (Rows kept before said
    ``refused`` with this code, ``agent.tool_failed``.)"""

    code = "agent.tool_failed"
    template = "{tool} failed ({why}); it may work later, or do without it"
