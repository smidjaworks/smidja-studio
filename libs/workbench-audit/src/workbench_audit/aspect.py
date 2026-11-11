"""``@audited``: what is logged is marked where it is written.

Around-advice as a decorator. The mark records one entry when the call ends, with how long it
took and how it ended; an exception is recorded as an error and raised on unchanged. With no
sink installed the mark only times the call and records nothing.

    @audited("job", target=lambda self, entry_id, kind, *_: kind,
             scope=lambda self, entry_id, *_: {"job_id": entry_id}, announce=True)
    def run(self, entry_id, kind, body, keep): ...

``audited_calls`` marks the methods of an object made elsewhere (a tool's client, which
knows nothing of the trail) at the point the host hands it out.
"""

from __future__ import annotations

import functools
import inspect
import time
from collections.abc import Callable, Iterable, Iterator
from typing import ParamSpec, TypedDict, TypeVar, Unpack, cast

from . import context
from .sink import record

# A describing lambda: called with the marked call's own arguments, whatever they are.
Fn = Callable[..., object]
P = ParamSpec("P")
R = TypeVar("R")
Inner = TypeVar("Inner")


class Options(TypedDict, total=False):
    """:func:`audited`'s options, as ``audited_class`` and ``audited_calls`` pass them on."""

    target: Fn | None
    scope: Fn | None
    outcome: Fn | None
    announce: bool
    stops: tuple[type[BaseException], ...]
    streams: bool
    after: Fn | None


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def _safely(fn: Fn | None, *args: object, **kwargs: object) -> object:
    """A describing lambda that fails leaves its field empty, never the call."""
    if fn is None:
        return None
    try:
        return fn(*args, **kwargs)
    except Exception:  # noqa: BLE001
        return None


def _scope_fields(found: object) -> dict[str, str | None]:
    """What a ``scope`` lambda answered, kept to the context's own fields: a lambda that names
    another field (or answers no dict) leaves it out, never fails the call."""
    if not isinstance(found, dict):
        return {}
    return {
        str(k): None if v is None else str(v)
        for k, v in cast("dict[object, object]", found).items()
        if k in context.FIELDS
    }


def _text(value: object) -> str | None:
    return None if value is None else str(value)[:300]


def _error(exc: BaseException) -> dict[str, object]:
    return {"error": f"{type(exc).__name__}: {exc}"[:2000]}


def audited(
    source: str,
    action: str | None = None,
    *,
    target: Fn | None = None,
    scope: Fn | None = None,
    outcome: Fn | None = None,
    announce: bool = False,
    stops: tuple[type[BaseException], ...] = (),
    streams: bool = False,
    after: Fn | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Mark a function or method as audited.

    - ``action``: what the entry calls it; the function's qualified name by default.
    - ``target(*args, **kwargs)``: what it ran on, in a few words.
    - ``scope(*args, **kwargs)``: context fields (``project``, ``job_id``) set while it runs,
      so the calls it makes are filed under it. For work on a thread of its own.
    - ``outcome(result)``: a short status for a call that returned (``"8 images"``).
    - ``announce``: also record when it starts (a long job is seen while it runs).
    - ``stops``: exceptions that mean "stopped as asked", recorded as info, not as errors.
    - ``streams``: the call returns an iterator; the entry is recorded when it is used up.
    - ``after()``: detail fields only known once the call (or its stream) has ended, such as
      the token counts a client reads off the reply. Asked on the thread that ended it.
    """

    def wrap(fn: Callable[P, R]) -> Callable[P, R]:
        name = action or getattr(fn, "__qualname__", repr(fn))

        @functools.wraps(fn)
        def around(*args: P.args, **kwargs: P.kwargs) -> R:
            with context.scope(**_scope_fields(_safely(scope, *args, **kwargs))):
                aim = _text(_safely(target, *args, **kwargs))
                if announce:
                    record(source, name, target=aim, status="started")
                started = time.perf_counter()
                try:
                    result = fn(*args, **kwargs)
                except stops:
                    record(source, name, target=aim, status="stopped", duration_ms=_ms(started))
                    raise
                except Exception as exc:
                    record(
                        source,
                        name,
                        level="error",
                        target=aim,
                        status="failed",
                        duration_ms=_ms(started),
                        detail=_error(exc),
                    )
                    raise
                if streams and isinstance(result, Iterator):
                    chunks = cast("Iterator[object]", result)
                    followed = _followed(
                        chunks, source, name, aim, started, context.current(), after, stops
                    )
                    # The same stream, handed on: what the call answered, as it answered it.
                    return cast("R", followed)
                record(
                    source,
                    name,
                    target=aim,
                    status=_text(_safely(outcome, result)) or "ok",
                    duration_ms=_ms(started),
                    detail=_extra(after),
                )
                return result

        around.__dict__["__audited__"] = (source, name)
        return around

    return wrap


def _extra(after: Fn | None) -> dict[str, object]:
    found = _safely(after)
    if not isinstance(found, dict):
        return {}
    return {str(k): v for k, v in cast("dict[object, object]", found).items()}


def _followed(
    chunks: Iterator[object],
    source: str,
    name: str,
    aim: str | None,
    started: float,
    fields: dict[str, str],
    after: Fn | None = None,
    stops: tuple[type[BaseException], ...] = (),
) -> Iterator[object]:
    """Hand on a stream's chunks, and record the call when the stream ends: used up, stopped
    as asked (``stops``), failed, or abandoned by its reader part-way (closed, or let go)."""
    count = 0
    try:
        for chunk in chunks:
            count += 1
            yield chunk
    except GeneratorExit:
        _close(chunks)
        with context.scope(**fields):
            record(
                source,
                name,
                target=aim,
                status="abandoned",
                duration_ms=_ms(started),
                detail={"chunks": count},
            )
        raise
    except stops:
        with context.scope(**fields):
            record(
                source,
                name,
                target=aim,
                status="stopped",
                duration_ms=_ms(started),
                detail={"chunks": count},
            )
        raise
    except Exception as exc:
        with context.scope(**fields):
            record(
                source,
                name,
                level="error",
                target=aim,
                status="failed",
                duration_ms=_ms(started),
                detail={**_error(exc), "chunks": count},
            )
        raise
    with context.scope(**fields):
        record(
            source,
            name,
            target=aim,
            status=f"{count} chunks",
            duration_ms=_ms(started),
            detail=_extra(after),
        )


def _close(chunks: Iterator[object]) -> None:
    """Let the stream behind go too (a reply it holds open), as its reader let this one go."""
    close = getattr(chunks, "close", None)
    if callable(close):
        _safely(close)


def audited_class(
    source: str, *, exclude: Iterable[str] = (), **options: Unpack[Options]
) -> Callable[[type], type]:
    """Mark every public method a class defines itself (not those it inherits)."""
    skipped = set(exclude)

    def wrap(cls: type) -> type:
        for name, member in list(vars(cls).items()):
            if name.startswith("_") or name in skipped or not inspect.isfunction(member):
                continue
            setattr(cls, name, audited(source, f"{cls.__name__}.{name}", **options)(member))
        return cls

    return wrap


class _Audited:
    """An object's marked methods audited, everything else passed straight through."""

    _inner: object
    _marked: dict[str, Fn]

    def __init__(self, inner: object, marked: dict[str, Fn]) -> None:
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "_marked", marked)

    def __getattr__(self, name: str) -> object:
        marked = self._marked.get(name)
        if marked is not None:
            return marked
        return getattr(self._inner, name)

    def __setattr__(self, name: str, value: object) -> None:
        setattr(self._inner, name, value)

    def __repr__(self) -> str:
        return f"audited({self._inner!r})"


def audited_calls(inner: Inner, source: str, methods: dict[str, Options | None]) -> Inner:
    """``inner`` with the named methods audited; ``methods`` maps a name to its options.

        audited_calls(client, "comfy", {"queue": None, "fetch_image": {"target": lambda f, *_: f}})

    A method's options are ``audited``'s; the methods are bound, so the describing lambdas
    see the call's own arguments. The answer stands in for ``inner`` (every attribute passed
    through), so it is typed as ``inner`` is.
    """
    kind = type(inner).__name__
    marked: dict[str, Fn] = {}
    for name, options in methods.items():
        method = getattr(inner, name, None)
        if not callable(method):
            continue  # a stand-in (a test's fake) that lacks it: nothing to mark
        marked[name] = audited(source, f"{kind}.{name}", **(options or {}))(method)
    return cast("Inner", _Audited(inner, marked))
