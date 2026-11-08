"""A tool call refused before its handler ran. Each carries a ``code`` the host files its own
refusals under, the ``message`` as a sentence and the ``params`` it was built from."""

from __future__ import annotations

from dataclasses import dataclass


class Refused(Exception):
    """A call that was not made: what a model is told, so it may try again."""

    code = "agent.refused"
    template = "the call was refused"

    def __init__(self, **params: object) -> None:
        self.params = params
        self.message = self.template.format(**params)
        super().__init__(self.message)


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
    """The arguments do not fit the tool's schema; ``problems`` lists every way they do not."""

    code = "agent.bad_args"
    template = "{tool}: {why}"

    def __init__(self, tool: str, problems: list[Problem]) -> None:
        self.problems = problems
        super().__init__(tool=tool, why=problems[0].said)
