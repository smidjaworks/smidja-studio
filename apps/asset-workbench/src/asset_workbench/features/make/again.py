"""A render asked again: what made it, with another seed (assets canvas 2026-12-16, 4).

:func:`asked_again` turns an asset's ``made_with`` (``made_with.py``) into a render the project's
line takes: an edit of the same picture for anything made from one (an edit, a variant, another
side, a move), else one exact image of the same prompt. The pipeline, pictures, size and changed
settings are the asset's own, never the ones chosen on the page now; what an older asset did not
record is the pipeline's saved value. Pure: dicts in, a kind of job and its body out.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast, get_args

from sprite_workbench.web.errors import Gone, Invalid

from ...jobs.line import Filed
from ...marks import MAX_TAGS
from .made_with import EditMaker, MadeAnswer, MadeWith
from .render_jobs import MORE_IMAGE_INDEX, SOURCE_SIZE
from .tabs import MAIN

# What of ``made_with`` goes into an edit's body under the same name.
_EDIT_KEYS = (
    "slots",
    "size",
    "max_side",
    "overrides",
    "snap",
    "skip_enhancer",
    "canvas",
    "backdrop",
)
_ITEM_KEYS = ("size", "node_map", "overrides", "sources", "backdrop")
# The longest label an edit's body takes.
_MAX_LABEL = 120


def asked_again(
    entry: Mapping[str, object],
    answer: MadeAnswer,
    *,
    seed: int,
    prompt: str | None,
    lyrics: str | None,
    held: Mapping[str, object] | None,
) -> tuple[str, dict[str, object]]:
    """The job and its body. ``prompt`` and ``lyrics`` are the words to use instead of its own;
    ``held`` is the render of this project it is, while that is still held: the new one is filed
    beside it, in its tab and under its prompt."""
    made = answer["made_with"]
    if made is None:
        raise Invalid("again.not_made", "no pipeline made this, so it cannot be made again")
    if answer["missing"]:
        raise Gone("again.picture_gone", "a picture it was made from is no longer in this project")
    words = (prompt if prompt is not None else answer["prompt"]).strip()
    if not words:
        raise Invalid("again.no_words", "the words it was made with are not known; write some")
    if made.get("picture"):
        body = _edit(entry, made, words, seed)
        # Every edit dialog asks for its picture's own size unless told otherwise.
        return "edit", body if answer["recorded"] else {"size": SOURCE_SIZE, **body}
    sung = lyrics if lyrics is not None else answer["lyrics"]
    return "items", _items(made, words, sung, seed, held)


def _kept(made: MadeWith, keys: tuple[str, ...]) -> dict[str, object]:
    said = cast("Mapping[str, object]", made)
    return {key: said[key] for key in keys if key in said}


def _edit(entry: Mapping[str, object], made: MadeWith, words: str, seed: int) -> dict[str, object]:
    tags = entry.get("tags")
    label = entry.get("label")
    maker = made["maker"]
    return {
        "workflow": made["workflow"],
        "images": [made.get("picture")],
        "instruction": words,
        "seeds": 1,
        "seed": seed,
        "variant": maker == "variant",
        # A frame set's edit is asked again of the frame's kept copy, as any picture's is.
        "maker": maker if maker in get_args(EditMaker) else "edit",
        **_kept(made, _EDIT_KEYS),
        # The prompt its pipeline wrote is of the words it was written from.
        **(_kept(made, ("written",)) if words == entry.get("prompt") else {}),
        # Its side, its move or its character stay said of it, so it is filed beside the first.
        **({"tags": [str(tag) for tag in tags][:MAX_TAGS]} if isinstance(tags, list) else {}),
        **({"label": str(label)[:_MAX_LABEL]} if label else {}),
    }


def _items(
    made: MadeWith,
    words: str,
    lyrics: str | None,
    seed: int,
    held: Mapping[str, object] | None,
) -> dict[str, object]:
    index = held.get("prompt_index") if held else None
    item = {
        "prompt_index": index if isinstance(index, int) else 0,
        "image_index": MORE_IMAGE_INDEX,
        "seed": seed,
        "prompt": words,
        "lyrics": lyrics,
        "from_id": held["id"] if held else None,
    }
    return {
        "workflow": made["workflow"],
        "items": [item],
        **_kept(made, _ITEM_KEYS),
        "snap": made.get("snap_to"),
        "apart": True,
        # Under no prompt of this project, it is filed in no tab either.
        "tab": (held.get("tab") or MAIN) if held and isinstance(index, int) else None,
    }


def filed_again(
    kind: str, body: Mapping[str, object], *, library: str | None, render: str | None
) -> Filed:
    """Where a render asked again is filed on the line (TODO canvas 2026-12-19, 4): in the tab of
    the prompt it is filed under (``items``' own ``tab``), else in no tab, never the tab that
    happens to be open; and what it renders, its pipeline and words, with the asset it leads back
    to, so its row on the jobs page can say so."""
    if kind == "edit":
        words, tab = body.get("instruction"), None
    else:
        items = cast("list[Mapping[str, object]]", body.get("items") or [{}])
        words, tab = items[0].get("prompt"), body.get("tab")
    return {
        "tab": str(tab) if tab else None,
        "again": {
            "pipeline": str(body.get("workflow") or ""),
            "words": str(words or ""),
            "library": library,
            "render": render,
        },
    }
