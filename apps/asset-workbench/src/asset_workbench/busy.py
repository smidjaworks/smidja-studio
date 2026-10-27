"""The refusal a project gives while a render holds its lock."""


class Busy(RuntimeError):
    """A render is already running for this project."""
