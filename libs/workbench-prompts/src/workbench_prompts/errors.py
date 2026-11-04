"""What the registry, a render and a change to a prompt refuse.

Each names the prompt it is about (``prompt``: its id, or ``id@variant``), and the variable ones
the variable too, so a host can say no in its own words and codes; the English here is for a
traceback, not for a person.
"""

from __future__ import annotations


class PromptError(Exception):
    """Anything the prompts refuse."""

    def __init__(self, message: str, prompt: str | None = None) -> None:
        super().__init__(message)
        self.prompt = prompt


class UnknownPrompt(PromptError, KeyError):
    """A render, a change or a question names a prompt the registry does not have."""

    def __init__(self, prompt: str) -> None:
        super().__init__(f"no prompt {prompt!r}", prompt)

    def __str__(self) -> str:  # KeyError would quote the message again
        return self.args[0]


class LockedPrompt(PromptError, ValueError):
    """A change tries to edit a prompt that is not editable (a reply contract, say)."""

    def __init__(self, prompt: str) -> None:
        super().__init__(f"{prompt} cannot be edited", prompt)


class UnknownVariable(PromptError, ValueError):
    """A text uses, or a render is given, a variable the prompt does not declare."""

    def __init__(self, prompt: str, variable: str) -> None:
        super().__init__(f"{prompt} has no variable ${variable}", prompt)
        self.variable = variable


class MissingVariable(PromptError, ValueError):
    """A text leaves out, or a render is not given, a variable the prompt requires."""

    def __init__(self, prompt: str, variable: str) -> None:
        super().__init__(f"{prompt} needs ${variable}", prompt)
        self.variable = variable


class BadValue(PromptError, TypeError):
    """A render gives a variable a value of the wrong type."""

    def __init__(self, prompt: str, variable: str, wanted: str) -> None:
        super().__init__(f"{prompt}: ${variable} must be {wanted}", prompt)
        self.variable = variable


class BadTemplate(PromptError, ValueError):
    """A text is not a template: not a string, or a ``$`` that is neither ``$name``,
    ``${name}`` nor ``$$``."""


class BadRegistry(PromptError, ValueError):
    """The prompts listed do not hold together: a file that cannot be read, a repeated id, a
    variant without its prompt, a body whose variables are not the ones declared, or a sample
    that does not render."""
