"""An asset as a list shows it: enough for a tile, a picker's row or an agent to choose by.

The whole row carries the render's settings, its history and a sheet's frames, some 2.6 KB each; a
card is what is drawn, a fifth of that. ``rows=full`` (and the asset's own routes) answer the rest.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import NotRequired, TypedDict, cast

from ...catalog.repository.library_search import MEDIA_KINDS
from .asset_facts import is_sung

# How much of a prompt a card carries: enough to tell two apart.
PROMPT_START = 160
# What a card says only when the row has it, as the row says it.
_WHEN_SAID = (
    "project",
    "tab",
    "run",
    "seed",
    "render_id",
    "created",
    "count",
    "file_size",
    "imported",
)


class AssetCard(TypedDict):
    id: str
    kind: str
    media: str
    state: str
    label: str | None
    prompt: str
    file: str
    exists: bool
    starred: bool
    tags: list[str]
    width: int | None
    height: int | None
    # A track's: whether any words are sung.
    sung: NotRequired[bool]
    project: NotRequired[str]
    tab: NotRequired[str]
    run: NotRequired[str]
    seed: NotRequired[int]
    render_id: NotRequired[str]
    created: NotRequired[str]
    count: NotRequired[int]
    file_size: NotRequired[int]
    imported: NotRequired[bool]


def media_of_kind(kind: str) -> str:
    """The media of an asset of ``kind``: a clip is a video, a track audio, the rest pictures."""
    return next((media for media, kinds in MEDIA_KINDS.items() if kind in kinds), "image")


def _start_of(prompt: object) -> str:
    words = " ".join(str(prompt or "").split())
    return words if len(words) <= PROMPT_START else words[: PROMPT_START - 1] + "…"


def _side(row: Mapping[str, object], name: str) -> int | None:
    """A side in pixels, as measured on the file, else as the render was asked for."""
    params = row.get("params")
    asked = params.get(name) if isinstance(params, Mapping) else None
    side = row.get(name) or asked
    return side if isinstance(side, int) else None


def card_of(row: Mapping[str, object]) -> AssetCard:
    kind = str(row.get("kind") or "still")
    card = {
        "id": row["id"],
        "kind": kind,
        "media": media_of_kind(kind),
        "state": row["state"],
        "label": row.get("label"),
        "prompt": _start_of(row.get("prompt")),
        "file": row["file"],
        "exists": row["exists"],
        "starred": row["starred"],
        "tags": row["tags"],
        "width": _side(row, "width"),
        "height": _side(row, "height"),
        **{name: row[name] for name in _WHEN_SAID if row.get(name) is not None},
    }
    if card["media"] == "audio":
        card["sung"] = is_sung(str(row.get("lyrics") or ""))
    return cast("AssetCard", card)
