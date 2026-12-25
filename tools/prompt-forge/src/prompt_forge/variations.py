"""Orchestrate one batch: build the request, call the model, parse, record.

The manifest this returns is the tool's single output file — ``prompts.json`` — and
the same shape a ``--dry-run`` returns, minus the prompts and plus a
``planned_request`` describing what would have been sent. Writing is separate, so a
dry run reads and assembles everything and simply never calls the model.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from .forges import Forge
from .parse import Variation, parse_partial, parse_variations, was_cut
from .system import build_messages

# Preview of the user message stored in a dry-run's planned_request, so the file
# shows what would be sent without carrying the whole thing.
USER_PREVIEW_CHARS = 280


class Completer(Protocol):
    """Anything that can turn a message list into a reply — a real or fake client."""

    def complete(self, messages: list[dict[str, str]]) -> str: ...


def generate_variations(
    *,
    anchor: str | None = None,
    idea: str | None = None,
    count: int = 8,
    target_model: str | Forge = "qwen",
    axes: tuple[str, ...] = (),
    rules: str | None = None,
    existing: tuple[str, ...] | list[str] = (),
    model: str = "",
    base_url: str = "",
    temperature: float = 0.9,
    client: Completer | None = None,
    dry_run: bool = False,
    on_partial: Callable[[list[Variation], dict | None], None] | None = None,
    on_phase: Callable[[str], None] | None = None,
    should_stop: Callable[[], bool] | None = None,
    parts: Mapping[str, str] | None = None,
    forges: Mapping[str, Forge] | None = None,
) -> dict:
    """Generate a batch of variation prompts and return the manifest.

    With ``dry_run`` the messages are still assembled and the manifest still
    described, but the model is not called and nothing is generated -- the returned
    manifest carries an empty ``prompts`` list and a ``planned_request`` block.

    ``existing`` lists prompts the batch already has; the model is asked to write
    different ones, and the manifest holds only the new prompts.

    The three callbacks are for a caller that wants to watch. They make the call
    stream when the client can (a client with only ``complete`` still works):
    ``on_phase`` hears connecting, waiting, writing and parsing;
    ``on_partial(done, writing)`` hears each time the reply grows, with the
    variations finished so far and the fields of the one being written;
    ``should_stop`` is asked after every chunk, and a True keeps what has arrived.

    ``parts`` is the caller's words for the system prompt's pieces, and ``forges`` the forges
    ``target_model`` is looked up in (``system_prompt``; the built-in ones when None).
    """
    axes = tuple(axes)
    rules = (rules or "").strip() or None
    messages = build_messages(
        anchor=anchor,
        idea=idea,
        count=count,
        target_model=target_model,
        axes=axes,
        rules=rules,
        existing=tuple(existing),
        parts=parts,
        forges=forges,
    )
    target = target_model.id if isinstance(target_model, Forge) else target_model
    source = {"anchor": anchor, "idea": idea}
    settings = {
        "model": model,
        "base_url": base_url,
        "temperature": temperature,
        "count": count,
        "axes": list(axes),
        "target_model": target,
        "rules": rules,
    }

    if dry_run:
        planned = {
            "model": model,
            "base_url": base_url,
            "target_model": target,
            "rules": rules,  # the preview below is cut short, so say it separately
            "existing_count": len(existing),
            "message_count": len(messages),
            "system_chars": len(messages[0]["content"]),
            "user_preview": messages[1]["content"][:USER_PREVIEW_CHARS],
        }
        return _manifest(source, settings, [], planned_request=planned)

    if client is None:
        raise ValueError("a client is required unless dry_run is set")

    if on_partial is None and on_phase is None and should_stop is None:
        return _answered(source, settings, client.complete(messages))

    if not hasattr(client, "stream"):
        # A completer that can't stream still honours the callbacks, just in one step.
        if on_phase:
            on_phase("waiting")
        reply = client.complete(messages)
        if on_phase:
            on_phase("parsing")
        return _answered(source, settings, reply)

    return _stream(client, messages, source, settings, on_partial, on_phase, should_stop)


def _answered(source: dict, settings: dict, reply: str) -> dict:
    """The manifest of a reply the model ended. One it ended inside the list (its token limit)
    keeps the prompts finished by then, under ``incomplete`` with no error to tell."""
    manifest = _manifest(source, settings, parse_variations(reply))
    if was_cut(reply):
        manifest["incomplete"] = {"reason": "error", "error": None}
    return manifest


def _stream(client, messages, source, settings, on_partial, on_phase, should_stop):
    """Read the reply as it arrives, reporting each prompt the moment it completes.

    A reply cut short -- the user stopped, or the connection dropped -- keeps
    the prompts already written and says so under ``incomplete``; only when
    nothing usable arrived does the failure propagate.
    """
    phase = on_phase or (lambda name: None)
    phase("connecting")
    text = ""
    incomplete: dict | None = None
    try:
        deltas = client.stream(messages)
        phase("waiting")
        for delta in deltas:
            if not text:
                phase("writing")
            text += delta
            if on_partial is not None:
                done, tail = parse_partial(text)
                on_partial(done, tail)
            if should_stop is not None and should_stop():
                incomplete = {"reason": "stopped", "error": None}
                break
    except Exception as exc:  # any mid-reply failure keeps what arrived
        if not parse_partial(text)[0]:
            raise
        incomplete = {"reason": "error", "error": str(exc)}

    phase("parsing")
    if incomplete is None:
        return _answered(source, settings, text)
    variations = parse_partial(text)[0]
    if not variations:
        raise ValueError("stopped before the model wrote any prompt")
    return {**_manifest(source, settings, variations), "incomplete": incomplete}


def _manifest(
    source: dict,
    settings: dict,
    variations: list[Variation],
    *,
    planned_request: dict | None = None,
) -> dict:
    manifest = {
        "source": source,
        "settings": settings,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "count": len(variations),
        "prompts": [
            {
                "index": v.index,
                "label": v.label,
                "prompt": v.prompt,
                **({"lyrics": v.lyrics} if v.lyrics is not None else {}),
                "axes": list(v.axes),
            }
            for v in variations
        ],
    }
    if planned_request is not None:
        manifest["planned_request"] = planned_request
    return manifest


def write_prompts(manifest: dict, output: str | Path) -> Path:
    """Write the manifest to ``output`` and return the path."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")
    return output
