"""What a render can be (image, video, audio, text), as one record each.

A pipeline and a render say what they make in these ids; the library says it in its own word
(still, clip, track), which is the record's ``library_kind``. Code that needs a kind's rule
reads it here instead of testing the id: how its thumbnail is made, whether it plays, what a
sentence calls it, what the target model writes for it.

The page reads the same records from ``ui/static/lib/media.json``, written from here:

    uv run python -c "from asset_workbench import media; media.write()"   # rewrite it

``tests/core/test_media_kinds.py`` fails while the file is stale.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Media:
    id: str
    library_kind: str | None  # what the library calls it; None: the library never keeps one
    thumb: str  # how its thumbnail is made: "picture", "frame" (a clip's first), "waveform", "none"
    playable: bool  # the viewer plays it rather than shows it
    words: str  # what a sentence calls one ("that render is a video clip")
    target_model: str | None  # the prompt target written for a pipeline of this kind


IMAGE = Media("image", "still", "picture", False, "a picture", "qwen")
VIDEO = Media("video", "clip", "frame", True, "a video clip", "h3")
AUDIO = Media("audio", "track", "waveform", True, "an audio track", "music")
TEXT = Media("text", None, "none", False, "an answer in words", None)

MEDIA: dict[str, Media] = {m.id: m for m in (IMAGE, VIDEO, AUDIO, TEXT)}
IDS = tuple(MEDIA)

# What the library keeps beside renders: built from frame sets, no render's media.
BUILT_KINDS = ("sheet", "animation")
LIBRARY_KINDS = tuple(m.library_kind for m in MEDIA.values() if m.library_kind) + BUILT_KINDS

JSON_FILE = Path(__file__).parent / "ui" / "static" / "lib" / "media.json"


def of(media_id: str | None) -> Media:
    """The record for ``media_id``; an unknown or missing one is an image, the common case."""
    return MEDIA.get(media_id or "", IMAGE)


def of_library(kind: str | None) -> Media | None:
    """The media a library entry of ``kind`` is; None for one built from frames (a sheet)."""
    return next((m for m in MEDIA.values() if m.library_kind == kind), None)


def library_kind(media_id: str | None) -> str:
    """What the library calls a kept render of ``media_id`` (a still when it cannot say)."""
    return of(media_id).library_kind or IMAGE.library_kind


def json_text() -> str:
    """``lib/media.json`` as it should read."""
    return json.dumps({m.id: asdict(m) for m in MEDIA.values()}, indent=2) + "\n"


def write() -> None:
    """Rewrite ``lib/media.json`` from the records."""
    JSON_FILE.write_text(json_text(), encoding="utf-8", newline="\n")
