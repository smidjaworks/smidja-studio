"""What a call runs within: the request, the project, the job.

Held in a ``ContextVar``, so a request's id reaches the threads its route runs on and a job's
id reaches every call the job makes. A new ``threading.Thread`` starts with an empty
context; a job running on one sets its own with ``scope`` (or ``@audited(scope=...)``).
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TypeVar

_R = TypeVar("_R")

FIELDS = ("project", "request_id", "job_id")

_current: ContextVar[dict[str, str]] = ContextVar("workbench_audit_scope", default={})  # noqa: B039 -- only ever replaced, never changed


def safely(fn: Callable[..., _R] | None, *args: object, **kwargs: object) -> _R | None:
    """What a describing callable (a scope's project, an audited call's target) answers; one
    that fails leaves its field empty, never the call or the request."""
    if fn is None:
        return None
    try:
        return fn(*args, **kwargs)
    except Exception:  # noqa: BLE001
        return None


def current() -> dict[str, str]:
    """The fields set around this call, e.g. ``{"project": ..., "job_id": ...}``."""
    return dict(_current.get())


@contextmanager
def scope(**fields: str | None) -> Generator[None, None, None]:
    """Run the block with these fields added to the context; ``None`` values are ignored."""
    unknown = set(fields) - set(FIELDS)
    if unknown:
        raise ValueError(f"unknown context fields: {', '.join(sorted(unknown))}")
    given = {k: str(v) for k, v in fields.items() if v is not None}
    token = _current.set({**_current.get(), **given})
    try:
        yield
    finally:
        _current.reset(token)
