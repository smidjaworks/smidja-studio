"""Encoding the animation and writing the manifest beside it.

The only module here that touches the filesystem. By the time it is called
every decision has been made -- the frames are loaded and sized, the durations
are settled -- so what is left is the awkwardness of three formats that
disagree about colour, alpha and time.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Sequence
from pathlib import Path

from PIL import Image, PngImagePlugin

from .frames import (
    Frame,
    boomerang_frames,
    flatten,
    load,
    repeat_frames,
    resize_frames,
    reverse_frames,
    target_size,
)
from .images import find_images
from .seam import loop_seam
from .sheet import cut_frames, find_animation, is_sheet, read_atlas
from .timing import Hold, Repeat, frame_durations, quantize_gif, timeline

FORMATS = ("gif", "apng", "webp")

# An .apng suffix is not a real thing as far as most software is concerned, but
# people do write it, and it says exactly what they meant.
SUFFIX_FORMATS = {".gif": "gif", ".png": "apng", ".apng": "apng", ".webp": "webp"}
DEFAULT_SUFFIX = {"gif": ".gif", "apng": ".png", "webp": ".webp"}

DEFAULT_COLORS = 256
DEFAULT_QUALITY = 80

# WebP stores a dimension in fourteen bits.
WEBP_MAX_SIDE = 16383

# GIF transparency is one bit, so every pixel has to pick a side.
ALPHA_CUTOFF = 128

# How many frames the shared palette is worked out from. A 124 frame folder at
# 640x640 is a 150MB strip, and the hundredth frame teaches the quantiser
# nothing the first sixty-four did not.
PALETTE_SAMPLE_FRAMES = 64

# How many distinct colours the palette is counted from before the strip is
# sampled down: a list that size stays a few megabytes.
PALETTE_DISTINCT_COLOURS = 1 << 18


def resolve_format(output: Path, fmt: str | None = None) -> str:
    """Decide which of the three formats to write.

    The suffix is the usual answer. ``--format`` fills in when the suffix has
    nothing to say, and contradicting it is an error rather than an override: a
    .gif asked to hold WebP is a typo in one place or the other, and guessing
    which would be rude.
    """
    from_suffix = SUFFIX_FORMATS.get(output.suffix.lower())
    if fmt is None:
        if from_suffix is None:
            raise ValueError(f"cannot tell the format from {output.name}; pass --format")
        return from_suffix
    if fmt not in FORMATS:
        raise ValueError(f"format must be one of {', '.join(FORMATS)}")
    if from_suffix is not None and from_suffix != fmt:
        raise ValueError(
            f"--format {fmt} and the {output.suffix} suffix disagree; one of them is a typo"
        )
    return fmt


def shared_palette(
    images: Sequence[Image.Image], colors: int, *, opaque_only: bool = True
) -> Image.Image:
    """Work out one palette for the whole animation.

    Quantising each frame on its own gives every frame its own idea of the
    colours and the result visibly shimmers. Stacking them into a single tall
    image and quantising that once gives them all the same palette to answer
    to. Only the pixels that will be drawn are counted (alpha at or above
    ``ALPHA_CUTOFF``, the side GIF transparency puts them on): the colour
    hiding under a transparent hole never takes a slot, and a transparent edge
    does not drag a fringe of matte colour into the palette.

    Long animations are sampled evenly rather than read whole, which keeps the
    strip a sane size without changing the colours it finds.
    """
    step = max(1, -(-len(images) // PALETTE_SAMPLE_FRAMES))
    sample = list(images[::step])

    width, height = images[0].size
    strip = Image.new("RGBA", (width, height * len(sample)))
    for index, image in enumerate(sample):
        strip.paste(image.convert("RGBA"), (0, index * height))
    pixels = _drawn_pixels(strip) if opaque_only else strip.convert("RGB")
    return pixels.quantize(colors=colors, method=Image.Quantize.MEDIANCUT)


def _drawn_pixels(strip: Image.Image) -> Image.Image:
    """The pixels of ``strip`` that are drawn, as one RGB row in no order.

    Counted by colour rather than pixel by pixel, so it stays in C; a strip of
    more than ``PALETTE_DISTINCT_COLOURS`` colours is halved until it has fewer,
    a sample that teaches the quantiser the same colours.
    """
    counts = strip.getcolors(PALETTE_DISTINCT_COLOURS)
    while counts is None:
        strip = strip.resize(
            (max(1, strip.width // 2), max(1, strip.height // 2)), Image.Resampling.NEAREST
        )
        counts = strip.getcolors(PALETTE_DISTINCT_COLOURS)
    drawn = b"".join(
        bytes(colour[:3]) * count
        for count, colour in counts
        if isinstance(colour, tuple) and colour[3] >= ALPHA_CUTOFF  # RGBA: always a tuple
    )
    if not drawn:  # nothing is drawn at all: any palette will do
        return Image.new("RGB", (1, 1))
    return Image.frombytes("RGB", (len(drawn) // 3, 1), drawn)


def gif_loop(plays: int) -> dict[str, int]:
    """Pillow's ``loop`` for a GIF that plays ``plays`` times (0 for forever).

    APNG and WebP count plays; a GIF's NETSCAPE block counts repeats after the
    first, and a GIF without one plays once. So once is no block at all, and
    three plays are two repeats.
    """
    if plays == 1:
        return {}
    return {"loop": max(0, plays - 1)}


def to_palette(
    images: Sequence[Image.Image],
    *,
    colors: int = DEFAULT_COLORS,
    dither: bool = True,
    transparent: bool = True,
) -> tuple[list[Image.Image], int | None]:
    """Convert RGBA frames to palette frames that all share one palette.

    When transparency is wanted the last slot is held back for it, which is why
    the quantiser is only offered ``colors - 1`` of them.
    """
    if not 2 <= colors <= 256:
        raise ValueError(f"colors must be between 2 and 256, not {colors}")

    mode = Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
    slots = colors - 1 if transparent else colors
    master = shared_palette(images, slots, opaque_only=transparent)
    palette = master.getpalette()
    if palette is None:
        raise ValueError("the shared palette came back without colours")
    table = palette[: slots * 3]
    # A lookup per alpha level: under the cutoff is the transparent slot.
    see_through = [255 if alpha < ALPHA_CUTOFF else 0 for alpha in range(256)]

    converted = []
    for image in images:
        frame = image.convert("RGB").quantize(palette=master, dither=mode)
        if transparent:
            frame.putpalette([*table, 0, 0, 0])
            stencil = image.getchannel("A").point(see_through)
            frame.paste(slots, mask=stencil.convert("1"))
        converted.append(frame)

    return converted, (slots if transparent else None)


def encode(
    images: Sequence[Image.Image],
    output: str | Path,
    *,
    fmt: str,
    durations: Sequence[int],
    loop: int = 0,
    colors: int = DEFAULT_COLORS,
    dither: bool = True,
    transparent: bool = True,
    lossless: bool = True,
    quality: int = DEFAULT_QUALITY,
) -> None:
    """Write the animation. Frames arrive RGBA and already the right size.

    ``loop`` is how many times it plays, ``0`` for forever, in every format.
    """
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    delays = list(durations)

    if fmt == "gif":
        palette_frames, transparency = to_palette(
            images, colors=colors, dither=dither, transparent=transparent
        )
        extra: dict = {}
        if transparency is not None:
            # Clear each frame before drawing the next, or a sprite that moves
            # leaves a trail of itself behind.
            extra = {"transparency": transparency, "disposal": 2}
        palette_frames[0].save(
            output,
            format="GIF",
            save_all=True,
            append_images=palette_frames[1:],
            duration=delays,
            **gif_loop(loop),
            # Pillow's optimiser renumbers palettes frame by frame, which is
            # the shimmer the shared palette was built to prevent. --colors is
            # the size lever here instead.
            #
            # Pillow still repeats the table in every frame after the first
            # rather than leaning on the global one. It writes the same bytes
            # each time, so the colours hold; it costs 768 bytes a frame, and
            # the alternative -- handing it the palette to make global -- has
            # it renumber indices and lose track of the transparent one.
            optimize=False,
            **extra,
        )
        return

    if fmt == "apng":
        images[0].save(
            output,
            format="PNG",
            save_all=True,
            append_images=list(images[1:]),
            duration=delays,
            loop=loop,
            default_image=False,
            disposal=PngImagePlugin.Disposal.OP_BACKGROUND,
            blend=PngImagePlugin.Blend.OP_SOURCE,
        )
        return

    images[0].save(
        output,
        format="WEBP",
        save_all=True,
        append_images=list(images[1:]),
        duration=delays,
        loop=loop,
        lossless=lossless,
        quality=quality,
    )


def stored_frame_count(path: str | Path) -> int:
    """How many frames the written file actually holds.

    Worth asking. Pillow drops any GIF frame identical to the one before it and
    adds its delay to that one instead, so a folder with a repeated image comes
    out shorter than it went in.
    """
    with Image.open(path) as opened:
        return getattr(opened, "n_frames", 1)


def _folder_seen_from(folder: Path, here: Path) -> str:
    """``folder`` as a path from ``here``: relative, or absolute on another drive. The same as
    sprite-packer's ``paths.folder_seen_from``, kept here since tools stand alone."""
    try:
        return Path(os.path.relpath(folder.resolve(), here.resolve())).as_posix()
    except ValueError:
        return folder.resolve().as_posix()


def build_manifest(
    folder: Path,
    output: Path,
    played: Sequence[Frame],
    requested: Sequence[int],
    effective: Sequence[int],
    *,
    fmt: str,
    size: tuple[int, int],
    loop: int,
    found: int,
    stored: int | None,
    settings: dict,
) -> dict:
    """The record of what was built, written beside the animation as JSON. ``source.dir``
    names the folder from the animation's own folder, so the record names no drive or home
    folder (absolute only when no relative path reaches it: another drive)."""
    starts = timeline(effective)
    return {
        "animation": {
            "file": output.name,
            "format": fmt,
            "width": size[0],
            "height": size[1],
            "frames": len(played),
            "stored_frames": stored,
            "duration_ms": sum(effective),
            "loop": loop,
        },
        "source": {"dir": _folder_seen_from(folder, output.parent), "count": found},
        "settings": settings,
        "frames": [
            {
                "name": frame.name,
                "file": frame.path.name,
                "index": index,
                "source_index": frame.source_index,
                "duration_ms": requested[index],
                "effective_ms": effective[index],
                "start_ms": starts[index],
            }
            for index, frame in enumerate(played)
        ],
    }


def _read_sheet(
    folder: Path,
    animation: str | None,
    on_progress: Callable[[int, int], None] | None,
    *,
    timed: bool,
) -> tuple[list[Frame], dict | None]:
    """The frames cut out of a packed sheet, and the named animation (if any)."""
    atlas = read_atlas(folder)
    loaded = cut_frames(folder, atlas)
    if not loaded:
        raise ValueError(f"{folder} has no frames in its atlas")
    if on_progress:
        on_progress(len(loaded), len(loaded))
    if animation is None:
        return loaded, None
    named = find_animation(atlas, animation)
    if timed:
        raise ValueError(
            f"{animation!r} carries its own frames and timing; "
            "drop fps, duration, durations, hold and repeat"
        )
    return loaded, named


def _read_folder(
    folder: Path,
    animation: str | None,
    recursive: bool,
    sort: str,
    on_progress: Callable[[int, int], None] | None,
) -> list[Frame]:
    """The frames loaded from the images in a folder."""
    if animation is not None:
        raise ValueError("an animation is named inside a sheet; give the sheet, not a folder")
    paths = find_images(folder, recursive=recursive, sort=sort)
    if not paths:
        raise ValueError(f"no images in {folder}")
    loaded = []
    for index, path in enumerate(paths):
        loaded.append(load(path, index))
        if on_progress:
            on_progress(index + 1, len(paths))
    return loaded


def _check_same_size(loaded: Sequence[Frame], resize: tuple[int, int] | None) -> None:
    sizes = {frame.size for frame in loaded}
    if len(sizes) > 1 and resize is None:
        shapes = ", ".join(f"{width}x{height}" for width, height in sorted(sizes))
        raise ValueError(
            f"the frames are not all the same size ({shapes}); pass --resize WxH to settle it"
        )


def _check_webp_side(fmt: str, size: tuple[int, int]) -> None:
    if fmt == "webp" and max(size) > WEBP_MAX_SIDE:
        raise ValueError(
            f"webp cannot store a side longer than {WEBP_MAX_SIDE}px, "
            f"and this is {size[0]}x{size[1]}"
        )


def _arranged(
    loaded: list[Frame],
    spans: list[int],
    repeats: Sequence[Repeat],
    reverse: bool,
    boomerang: bool,
) -> tuple[list[Frame], list[int]]:
    """The frames and their spans after repeats, reverse and boomerang."""
    if repeats:
        loaded, spans = repeat_frames(loaded, spans, repeats)
    if reverse:
        loaded, spans = reverse_frames(loaded, spans)
    if boomerang:
        loaded, spans = boomerang_frames(loaded, spans)
    return loaded, spans


def refuse_a_picture_read(output: Path, source: Path, *, recursive: bool = False) -> None:
    """The animation never replaces a picture it is built from, whatever was forced: one kept in
    the folder of its frames would be a frame of itself."""
    read = [source] if is_sheet(source) else find_images(source, recursive=recursive)
    if output.is_file() and any(output.samefile(path) for path in read):
        raise ValueError(
            f"the animation would replace {output}, a picture it is built from; pick another output"
        )


def write_animation(
    folder: str | Path,
    output: str | Path,
    *,
    fmt: str | None = None,
    fps: float | None = None,
    duration: int | None = None,
    durations: Sequence[int] | None = None,
    holds: Sequence[Hold] = (),
    repeats: Sequence[Repeat] = (),
    loop: int = 0,
    reverse: bool = False,
    boomerang: bool = False,
    scale: float | None = None,
    resize: tuple[int, int] | None = None,
    resample: str = "nearest",
    background: tuple[int, int, int, int] | None = None,
    colors: int = DEFAULT_COLORS,
    dither: bool = True,
    lossless: bool = True,
    quality: int = DEFAULT_QUALITY,
    recursive: bool = False,
    sort: str = "natural",
    dry_run: bool = False,
    on_progress: Callable[[int, int], None] | None = None,
    animation: str | None = None,
) -> dict:
    """Build an animation out of ``folder`` and write it to ``output``.

    ``folder`` may instead be a packed sheet with its atlas beside it (see
    :mod:`animation_builder.sheet`): its frames are cut out of it, in atlas
    order. ``animation`` then names one of the animations the atlas carries,
    which says which frames play, for how long and how often it loops, so the
    timing knobs are refused beside it; reverse and boomerang still apply.

    Returns the manifest either way: a dry run does all of the reading and all
    of the arithmetic and stops just short of the encoder.
    """
    folder = Path(folder)
    output = Path(output)
    fmt = resolve_format(output, fmt)
    refuse_a_picture_read(output, folder, recursive=recursive)

    named = None
    if is_sheet(folder):
        loaded, named = _read_sheet(
            folder,
            animation,
            on_progress,
            timed=bool(
                fps is not None or duration is not None or durations is not None or holds or repeats
            ),
        )
        if named is not None:
            loop = int(named.get("loop", 0))
    else:
        loaded = _read_folder(folder, animation, recursive, sort, on_progress)

    found = len(loaded)
    _check_same_size(loaded, resize)
    size = target_size(loaded[0].size, scale=scale, resize=resize)
    _check_webp_side(fmt, size)

    loaded = resize_frames(loaded, size, resample=resample)
    if background is not None:
        loaded = flatten(loaded, background)

    if named is not None:
        loaded = [loaded[index] for index in named["frames"]]
        spans = [round(ms) for ms in named["durations"]]
    else:
        spans = frame_durations(
            len(loaded), fps=fps, duration=duration, durations=durations, holds=holds
        )
    loaded, spans = _arranged(loaded, spans, repeats, reverse, boomerang)

    # GIF counts in hundredths of a second. Rounding here rather than letting
    # the encoder floor it keeps the file and the manifest in agreement.
    effective = quantize_gif(spans) if fmt == "gif" else list(spans)
    transparent = background is None

    stored = None
    if not dry_run:
        encode(
            [frame.image for frame in loaded],
            output,
            fmt=fmt,
            durations=effective,
            loop=loop,
            colors=colors,
            dither=dither,
            transparent=transparent,
            lossless=lossless,
            quality=quality,
        )
        stored = stored_frame_count(output)

    manifest = build_manifest(
        folder,
        output,
        loaded,
        spans,
        effective,
        fmt=fmt,
        size=size,
        loop=loop,
        found=found,
        stored=stored,
        settings={
            "fps": fps,
            "duration": duration,
            "durations": list(durations) if durations is not None else None,
            "holds": [_hold_text(hold) for hold in holds],
            "repeats": [_repeat_text(repeat) for repeat in repeats],
            "sort": sort,
            "recursive": recursive,
            "reverse": reverse,
            "boomerang": boomerang,
            "scale": scale,
            "resize": list(resize) if resize is not None else None,
            "resample": resample,
            "background": list(background) if background is not None else None,
            "colors": colors if fmt == "gif" else None,
            "dither": dither if fmt == "gif" else None,
            "lossless": lossless if fmt == "webp" else None,
            "quality": quality if fmt == "webp" else None,
            "loop": loop,
            "dry_run": dry_run,
        },
    )
    if is_sheet(folder):
        manifest["sheet"] = {"file": folder.name, "animation": animation}

    # Does the loop jump where it starts again? Measured on what is played.
    manifest["loop_seam"] = loop_seam(
        [frame.image for frame in loaded], [frame.source_index for frame in loaded]
    )

    if not dry_run:
        sidecar = output.with_suffix(".json")
        sidecar.write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")
    return manifest


def _hold_text(hold: Hold) -> str:
    """Spell a hold back the way it was written on the command line."""
    if hold.start == hold.end:
        target = "last" if hold.start == -1 else str(hold.start)
    else:
        target = f"{hold.start}-{hold.end}"
    return f"{target}={hold.duration}"


def _repeat_text(repeat: Repeat) -> str:
    """Spell a repeat back the way it was written on the command line."""
    if repeat.start == repeat.end:
        target = "last" if repeat.start == -1 else str(repeat.start)
    else:
        target = f"{repeat.start}-{repeat.end}"
    return f"{target}={repeat.times}"
