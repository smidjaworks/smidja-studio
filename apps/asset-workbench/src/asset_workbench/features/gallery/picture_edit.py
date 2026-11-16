"""The edit page of one picture (TODO canvas 2026-11-16 (2), EA): the frame editor on a picture
of the assets.

The editor works on the open frame set, so opening the page makes the picture a set of one frame
(``picture-<id>``, a working set) and opens it; the page then saves its work as the editor
always does (into the set's cutouts). Keeping reads that saved frame, lays on the crop the page
drew (a crop is the last step, in the saved frame's pixels), and keeps it as the quick turn does
(``picture_turn.keep_picture``: a new asset, or in the picture's place). Closing removes the
working set and opens the set that was open before, so the frame sets place never keeps it.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

from sprite_workbench.web.errors import Invalid

from ...frameset import clean_name
from ...studio import Studio
from . import picture_turn

PREFIX = "picture-"
# What the item history says an edit on the page did.
DETAIL = "edited by hand"


class Opened(TypedDict):
    """The working set opened for one picture, the set open before it, the picture's name, and
    whether it is kept (only a kept one is replaced)."""

    set: str
    back: str | None
    label: str
    kept: bool


def set_name(library_id: str) -> str:
    return clean_name(f"{PREFIX}{library_id[:12]}")


def open_picture(studio: Studio, entry: dict) -> Opened:
    """``entry``'s picture as a working set of one frame, opened; what was open is answered."""
    back = studio.active_set
    name = set_name(entry["id"])
    studio.import_picture(Path(entry["file"]), name, entry["id"])
    return {
        "set": name,
        "back": back if back != name else None,
        "label": picture_turn.label_of(entry),
        "kept": entry.get("state") == "kept",
    }


def check_working(name: str) -> None:
    if not name.startswith(PREFIX):
        raise Invalid("picture.not_working_set", "{name} is not a picture's working set", name=name)


def saved_frame(studio: Studio, name: str) -> Path:
    """The frame the editor saved for the working set ``name``; nothing saved is refused."""
    check_working(name)
    cutouts = studio.output_root_of(name) / "cutouts" / name
    found = sorted(cutouts.glob("*.png")) if cutouts.is_dir() else []
    if not found:
        raise Invalid("picture.nothing_saved", "nothing was saved in the editor yet")
    return found[0]


def edited_png(studio: Studio, entry: dict, name: str, crop: picture_turn.TurnStep | None) -> bytes:
    """The saved frame as a PNG, the crop laid on when there is one; one that is ``entry``'s
    picture as it was is refused, since keeping it would keep a copy."""
    frame = saved_frame(studio, name)
    image = picture_turn.opened({"file": str(frame)})
    if crop is not None:
        image = picture_turn.turned(image, [crop])
    if picture_turn.same_picture(picture_turn.opened(entry), image):
        raise Invalid("picture.nothing_changes", "the picture is the same after these steps")
    return picture_turn.png_of(image)


def detail_of(crop: picture_turn.TurnStep | None) -> str:
    return DETAIL if crop is None else f"{DETAIL}, {picture_turn.words_of([crop])}"


def close(studio: Studio, name: str, back: str | None) -> str | None:
    """Remove the working set ``name`` and open ``back`` again when it is still there; the set
    open now is answered."""
    check_working(name)
    if any(s["name"] == name for s in studio.sets()):
        studio.remove_set(name)
    if back and back != name and any(s["name"] == back for s in studio.sets()):
        studio.open_set(back)
    return studio.active_set
