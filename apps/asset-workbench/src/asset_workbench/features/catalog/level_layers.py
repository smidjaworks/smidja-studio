"""A parallax layer's picture, made fit for a level: does it wrap, mend it when it does not, and
split one picture into layers.

A layer that repeats across is drawn edge to edge, so its right edge must run into its left. The
seam is measured as the mean colour difference (CIE76 ΔE) between the last column and the first,
over a neutral grey where the picture is see-through. *Mend* blends a strip at each edge into the
picture's middle (rolled half a picture round, whose edges meet by construction), so the edges
then meet; the strip shows a little of the middle through it, which is the price of doing it
without a model.

*Split* runs a ComfyUI workflow that takes a picture (Qwen-Image-Layered, or any that answers
several pictures) on one picture, and keeps every picture it answers, in the order ComfyUI lists
them, as a layer to place.

What is made goes into the library as a new entry (into its folder when one is set, else
``levels/`` in the workbench home); the picture it was made from stays as it was.
"""

from __future__ import annotations

import copy
import io
import secrets
from pathlib import Path

import numpy as np
from palette_extractor import to_lab
from PIL import Image

from sprite_workbench.web.errors import Invalid, Refusal
from workbench_export import UNSAFE_IN_NAMES

from ... import gallery
from ...services import picture_file
from ...services.comfy_service import SEED_LIMIT
from ...services.library_keeper import LibraryKeeper, library_node, write_whole

# Mean ΔE down the seam under which the edges read as one: about where a difference starts to show.
SEAM_DELTA = 5.0
# The seam is read on columns this tall at most.
SEAM_ROWS = 256
STRIP_MIN, STRIP_MAX = 4, 1024
GREY = (128, 128, 128)


def _column(img: Image.Image, x: int) -> list[tuple[int, int, int]]:
    strip = img.crop((x, 0, x + 1, img.height))
    if strip.height > SEAM_ROWS:
        strip = strip.resize((1, SEAM_ROWS), Image.Resampling.BOX)
    flat = Image.new("RGB", strip.size, GREY)
    flat.paste(strip, mask=strip.getchannel("A"))
    return list(flat.get_flattened_data())


def _seam_delta(right: list[tuple[int, int, int]], left: list[tuple[int, int, int]]) -> float:
    """The mean CIE76 ΔE between two columns, row by row, to one decimal; 0 for no rows."""
    if not right:
        return 0.0
    apart = to_lab(np.array(right, dtype=float)) - to_lab(np.array(left, dtype=float))
    return round(float(np.sqrt((apart**2).sum(axis=1)).mean()), 1)


def seam(path: Path) -> dict:
    """How far the picture's right edge is from its left: {w, h, delta, wraps}."""
    with Image.open(path) as opened:
        img = opened.convert("RGBA")
    left, right = _column(img, 0), _column(img, img.width - 1)
    delta = _seam_delta(right, left)
    return {"w": img.width, "h": img.height, "delta": delta, "wraps": delta < SEAM_DELTA}


def mended(path: Path, strip: int) -> Image.Image:
    """The picture with `strip` px at each edge blended into its middle, so the edges meet."""
    with Image.open(path) as opened:
        img = opened.convert("RGBA")
    w = img.width
    strip = max(1, min(strip, w // 4))
    half = w // 2
    rolled = Image.new("RGBA", img.size)
    rolled.paste(img.crop((half, 0, w, img.height)), (0, 0))
    rolled.paste(img.crop((0, 0, half, img.height)), (w - half, 0))
    # 0 takes the rolled picture (whose edges are the middle, which meets), 255 the picture.
    ramp = [255] * w
    for x in range(strip):
        weight = round(255 * x / strip)
        ramp[x] = weight
        ramp[w - 1 - x] = weight
    mask = Image.new("L", (w, 1))
    mask.putdata(ramp)
    return Image.composite(img, rolled, mask.resize(img.size, Image.Resampling.NEAREST))


def split(
    client, graph: dict, data: bytes, filename: str, *, seed: int | None = None, on_node=None
) -> list[bytes]:
    """Run `graph` on the picture (every Load Image takes it) and answer each picture it makes."""
    from comfy_batch import auto_map, find_source_images
    from comfy_batch.client import collect_outputs

    sources = find_source_images(graph)
    if not sources:
        raise Invalid(
            "level.split_needs_picture",
            "that workflow takes no picture; a split needs one with a Load Image node",
        )
    name = client.upload_image(data, filename)
    patched = copy.deepcopy(graph)
    for source in sources:
        patched[source["node"]]["inputs"][source["widget"]] = name
    try:
        mapped = auto_map(graph)
    except (KeyError, ValueError):
        mapped = None  # no sampler to seed: the workflow's own seed stands
    if mapped is not None:
        patched[mapped.seed_node]["inputs"][mapped.seed_widget] = (
            seed if seed is not None else secrets.randbelow(SEED_LIMIT)
        )
    entry = client.await_prompt(client.queue(patched), on_node=on_node)
    found = [o for o in collect_outputs(entry) if o.get("media", "image") == "image"]
    # A workflow that saves its layers also previews them; the saved ones are the answer.
    saved = [o for o in found if o.get("type") == "output"] or found
    if not saved:
        raise Invalid(
            "level.split_made_nothing", "ComfyUI finished but the workflow made no picture"
        )
    return [client.fetch_image(o["filename"], o["subfolder"], o["type"]) for o in saved]


def folder_for(library_root: Path | None, home: Path, area_id: str) -> Path:
    """Where a level's made pictures are kept."""
    return (library_root if library_root else home) / "levels" / UNSAFE_IN_NAMES.sub("_", area_id)


def keep(
    gallery_service,
    folder: Path,
    img: Image.Image,
    *,
    label: str,
    params: dict,
    parent_id: str | None = None,
    op: str = "edit",
    game: Path | None = None,
) -> dict:
    """The picture as a new library entry (a PNG in `folder`), linked to the one it came from
    in `game`'s history (the open game's when None)."""
    stem = UNSAFE_IN_NAMES.sub("_", label).strip("_") or "layer"
    file = write_whole(picture_file.png_bytes(img), folder / f"{stem}-{secrets.token_hex(4)}.png")
    entry = gallery.make_entry({"label": label, "params": params}, file, project_label="levels")
    parent = gallery_service.entry(parent_id) if parent_id else None
    parents = [{**library_node(parent), "role": "made from"}] if parent is not None else []
    return LibraryKeeper(gallery_service).keep(entry, parents, op=op, game=game)


def opened(data: bytes, not_a_picture: Refusal) -> Image.Image:
    """``data`` as an RGBA picture; bytes that are no picture Pillow reads are refused as
    ``not_a_picture`` says."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            return img.convert("RGBA")
    except picture_file.UNREADABLE:
        raise not_a_picture from None


def cover(img: Image.Image) -> float:
    """The share of the picture that is not see-through, 0 to 1."""
    alpha = img.getchannel("A").resize((64, 64), Image.Resampling.BOX)
    return round(sum(1 for a in alpha.get_flattened_data() if a > 16) / (64 * 64), 3)
