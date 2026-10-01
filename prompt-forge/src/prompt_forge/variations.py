"""Orchestrate one batch: build the request, call the model, parse, record.

The manifest this returns is the tool's single output file — ``prompts.json`` — and
the same shape a ``--dry-run`` returns, minus the prompts and plus a
``planned_request`` describing what would have been sent. Writing is separate, so a
dry run reads and assembles everything and simply never calls the model.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from .parse import Variation, parse_variations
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
    target_model: str = "qwen",
    axes: tuple[str, ...] = (),
    model: str = "",
    base_url: str = "",
    temperature: float = 0.9,
    client: Completer | None = None,
    dry_run: bool = False,
) -> dict:
    """Generate a batch of variation prompts and return the manifest.

    With ``dry_run`` the messages are still assembled and the manifest still
    described, but the model is not called and nothing is generated -- the returned
    manifest carries an empty ``prompts`` list and a ``planned_request`` block.
    """
    axes = tuple(axes)
    messages = build_messages(
        anchor=anchor, idea=idea, count=count, target_model=target_model, axes=axes
    )
    source = {"anchor": anchor, "idea": idea}
    settings = {
        "model": model,
        "base_url": base_url,
        "temperature": temperature,
        "count": count,
        "axes": list(axes),
        "target_model": target_model,
    }

    if dry_run:
        planned = {
            "model": model,
            "base_url": base_url,
            "target_model": target_model,
            "message_count": len(messages),
            "system_chars": len(messages[0]["content"]),
            "user_preview": messages[1]["content"][:USER_PREVIEW_CHARS],
        }
        return _manifest(source, settings, [], planned_request=planned)

    if client is None:
        raise ValueError("a client is required unless dry_run is set")

    reply = client.complete(messages)
    variations = parse_variations(reply, expected=count)
    return _manifest(source, settings, variations)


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
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(variations),
        "prompts": [
            {
                "index": v.index,
                "label": v.label,
                "prompt": v.prompt,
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
    output.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return output
