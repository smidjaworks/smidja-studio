"""The recipe steps of the build side (``recipes/steps.py``): a kept clip or a picture into a frame
set, the frames that stand out picked or named in the order they play, the background removed, the
strays cleaned, each frame cut at its own place, one size with the feet on one line (or one box and
one exact size), laid on a room's floor or wall, the sheet packed and an animation made of it. Each
is what the build pages do, through ``sprite_work.py``, which the agent tools go through too, with
the knobs a page would send. Registered when this module is imported, which the build routes do."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

from background_remover import SAMPLE_FROM
from sprite_workbench.web.errors import Invalid

from ...recipes.steps import StepContext, Stopped, step
from ...sprite_args import clean_knobs, crop_knobs, place_of, resize_knobs, size_of, warp_knobs
from . import sprite_work
from .sprite_work import ANCHORS, KEY_METHODS, MAX_FRAMES, MAX_KEEP, PACK_MODES, WAYS

_SPAN = {"type": ["number", "null"], "minimum": 0}
_TOLERANCE = {"type": ["integer", "null"], "minimum": 0, "maximum": 255}
_COLOR = {"type": ["string", "null"], "description": "Like #00ff00; found when left out."}
_LARGEST = 100_000_000  # a stray's size: every loose piece of any frame
_RESAMPLE = {"type": "string", "enum": ["nearest", "smooth"], "default": "nearest"}
# How far from a shadow's colour a pixel may be, and the largest patch of it that goes.
SHADOW_TOLERANCE = 40
SHADOW_SIZE = 6000
# What of a warp a run may ask; with none of it the step passes the set on.
WARP_ASKS = ("floor", "wall", "wide", "corners", "tile")


def _set_of(args: Mapping[str, object]) -> str | None:
    """The frame set an earlier step handed on."""
    handed = args.get("frameset")
    name = cast("Mapping[str, object]", handed).get("set") if isinstance(handed, dict) else None
    return str(name) if name else None


def _color_of(args: Mapping[str, object]) -> str | None:
    """The one background an earlier step cut the set from, when it was one."""
    handed = args.get("frameset")
    color = cast("Mapping[str, object]", handed).get("color") if isinstance(handed, dict) else None
    return str(color) if color else None


def _whole(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value else None


@step(
    "extract",
    gives="frameset",
    takes={"kept": ("kept",)},
    label="extract the frames",
    schema={
        "type": "object",
        "properties": {
            "name": {
                "type": ["string", "null"],
                "description": "The frame set's name; the run's when left out.",
            },
            "max_frames": {"type": "integer", "minimum": 2, "maximum": MAX_FRAMES, "default": 48},
            "start": {**_SPAN, "description": "Where in the clip to start, in seconds."},
            "end": {**_SPAN, "description": "Where in the clip to stop, in seconds."},
        },
    },
)
def extract(ctx: StepContext, args: dict) -> dict:
    """The first kept clip decoded into a frame set, ``start`` to ``end`` seconds of it (the set
    the person has open stays open)."""
    kept = args.get("kept") or {}
    on = args.get("on") or {}
    render = on.get("render") or next(iter(kept.get("kept") or []), None)
    if not render:
        raise Invalid("recipe.no_clip", "there is no kept clip to extract frames from")
    built = sprite_work.made_set(
        ctx.studio,
        (args.get("name") or "").strip() or ctx.name,
        render_id=render,
        start=args.get("start"),
        end=args.get("end"),
        max_frames=int(args["max_frames"]),
        should_stop=ctx.stopped,
    )
    if ctx.stopped():
        raise Stopped()
    return {"set": built["set"], "frames": built["frames"], "render": render}


@step(
    "one_frame",
    gives="frameset",
    label="a frame set of the picture",
    schema={
        "type": "object",
        "properties": {
            "name": {
                "type": ["string", "null"],
                "description": "The frame set's name; the run's when left out.",
            },
        },
    },
)
def one_frame(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """The picture the run is made on as a frame set of one (the set the person has open stays
    open), for the steps that work on frames."""
    on = cast("Mapping[str, object]", args.get("on") or {})
    render = str(on.get("render") or "")
    if not render:
        raise Invalid("recipe.no_picture", "there is no picture to make a frame set of")
    ctx.studio.generate.picture(render, "only a picture can be cut out")
    name = str(args.get("name") or "").strip() or ctx.name
    built = sprite_work.made_set(ctx.studio, name, render_ids=[render])
    return {"set": built["set"], "frames": built["frames"], "render": render}


@step(
    "sequence",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="put the frames in order",
    schema={
        "type": "object",
        "properties": {
            "frames": {
                "type": ["string", "null"],
                "description": (
                    "The frames by number from 0, in the order they play, as often as they are "
                    "named: 8,10,13,10 or 7-51/2. Every frame as it is when left out."
                ),
            },
        },
    },
)
def sequence(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """The set's frames in the order named, as its next version; with none named the set goes on
    as it is."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to put in order")
    frames = str(args.get("frames") or "").strip()
    ctx.check()
    if not frames:
        return dict(sprite_work.as_it_stands(ctx.studio, name))
    return dict(sprite_work.sequenced(ctx.studio, name, frames))


@step(
    "pick",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="pick the frames that stand out",
    schema={
        "type": "object",
        "properties": {
            "keep": {"type": "integer", "minimum": 1, "maximum": MAX_KEEP, "default": 12},
            "way": {"type": "string", "enum": list(WAYS), "default": "spread"},
            "loop": {"type": "boolean", "default": False},
        },
    },
)
def pick(ctx: StepContext, args: dict) -> dict:
    """The set's frames the pick page would suggest, at most ``keep`` of them, saved as the
    set's picks: one per run of alike frames spread over the clip, or (``way: poses``) the ones
    that say the movement best, from one round of it with ``loop``."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to pick from")
    return dict(
        sprite_work.picked(
            ctx.studio,
            ctx.app.build_flow,
            name,
            keep=int(args["keep"]),
            way=str(args["way"]),
            loop=bool(args["loop"]),
            check=ctx.check,
        )
    )


@step(
    "remove_bg",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="remove the background",
    schema={
        "type": "object",
        "properties": {
            "method": {"type": "string", "enum": list(KEY_METHODS), "default": "smooth"},
            "everywhere": {
                "type": "boolean",
                "default": False,
                "description": (
                    "Take the background out of enclosed gaps too, not only from the edge in. For "
                    "a background far from the sprite's own colours, like magenta."
                ),
            },
            "tolerance": {
                **_TOLERANCE,
                "description": "How far from the background's colour a pixel may be and still go.",
            },
            "color": {
                **_COLOR,
                "description": (
                    "The background's colour, like #00ff00; found on the frames' edges when "
                    "left out."
                ),
            },
            "one_color": {
                "type": "boolean",
                "default": False,
                "description": (
                    "Find one colour for the whole set, not one for each frame, and clean "
                    "with it too."
                ),
            },
            "every": {
                "type": "integer",
                "minimum": 1,
                "maximum": 256,
                "default": sprite_work.EDGE_EVERY,
                "description": "That one colour is read at every so many pixels of the edge.",
            },
            "sample_from": {
                "type": "string",
                "enum": list(SAMPLE_FROM),
                "default": SAMPLE_FROM[0],
                "description": (
                    "The edges a colour that is not named is read from: all, or the top alone, "
                    "for a picture that stands on the lower edge."
                ),
            },
            "halo_width": {
                "type": ["integer", "null"],
                "minimum": 0,
                "maximum": 64,
                "description": (
                    "With halo: how many rows of pixels along the cut may be repainted; 2 when "
                    "left out."
                ),
            },
            "halo_tolerance": {
                "type": ["integer", "null"],
                "minimum": 0,
                "maximum": 255,
                "description": (
                    "With halo: how near the background's colour one of them has to be to count "
                    "as its rim; 128 when left out."
                ),
            },
        },
    },
)
def remove_bg(ctx: StepContext, args: dict) -> dict:
    """The picked frames with their background removed, as the set's next version (A1)."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to key")
    ctx.check()
    key = {"method": args.get("method") or "smooth", "everywhere": bool(args.get("everywhere"))}
    more = (
        *("tolerance", "color", "one_color", "every"),
        *("sample_from", "halo_width", "halo_tolerance"),
    )
    named = {knob: args[knob] for knob in more if args.get(knob) is not None}
    return dict(sprite_work.keyed(ctx.studio, name, key | named))


@step(
    "clean",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="clean the stray pixels",
    schema={
        "type": "object",
        "properties": {
            "speck_size": {
                "type": ["integer", "null"],
                "minimum": 1,
                "maximum": _LARGEST,
                "description": (
                    "Specks and holes of this many pixels or fewer go. Over 4096 every loose "
                    "piece goes, and holes keep their own size."
                ),
            },
            "hole_size": {
                "type": ["integer", "null"],
                "minimum": 1,
                "maximum": _LARGEST,
                "description": "Holes of this many pixels or fewer are filled.",
            },
            "leftover": {"type": "boolean", "default": True},
            "leftover_size": {
                "type": ["integer", "null"],
                "minimum": 1,
                "maximum": _LARGEST,
                "description": "The largest patch of background that goes, in pixels.",
            },
            "tolerance": {
                **_TOLERANCE,
                "description": "How far from the background's colour a leftover may be.",
            },
            "enclosed": {
                "type": "boolean",
                "default": False,
                "description": "Take background out of gaps inside the sprite too.",
            },
            "background": {
                **_COLOR,
                "description": (
                    "The colour to clean; when left out the one that was removed, or what each "
                    "frame stood on."
                ),
            },
        },
    },
)
def clean(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """The strays a background removal leaves taken out of every frame, as the set's next
    version; a set with none goes on as it is."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to clean")
    ctx.check()
    removed = _color_of(args)
    said = {
        "leftover": args.get("leftover", True) is not False,
        "background": args.get("background") or removed,
    }
    done = sprite_work.cleaned(ctx.studio, name, clean_knobs({**args, **said}))
    return {**done, **({"color": removed} if removed else {})}


@step(
    "shadow",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="take a shadow out",
    schema={
        "type": "object",
        "properties": {
            "color": {
                **_COLOR,
                "description": "The shadow's colour, like #085d00; no shadow when left out.",
            },
            "tolerance": {**_TOLERANCE, "default": SHADOW_TOLERANCE},
            "leftover_size": {
                "type": "integer",
                "minimum": 1,
                "maximum": _LARGEST,
                "default": SHADOW_SIZE,
                "description": "The largest patch of it that goes, in pixels.",
            },
        },
    },
)
def shadow(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """What a drawn shadow left on the cut's edge taken out by its colour, as the set's next
    version; with no colour named the set goes on as it is."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to clean")
    ctx.check()
    if not args.get("color"):
        return dict(sprite_work.as_it_stands(ctx.studio, name))
    knobs = clean_knobs(
        {
            "background": args["color"],
            "tolerance": args["tolerance"]
            if args.get("tolerance") is not None
            else SHADOW_TOLERANCE,
            "leftover_size": _whole(args.get("leftover_size")) or SHADOW_SIZE,
            "speck_size": _LARGEST,
        }
    )
    return dict(sprite_work.cleaned(ctx.studio, name, knobs))


@step(
    "place",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="cut each frame at its place",
    schema={
        "type": "object",
        "properties": {
            "size": {"type": ["string", "null"], "description": "The box's size, like 544x575."},
            "at": {
                "type": ["string", "null"],
                "description": (
                    "The box's corner in each frame, with a space between them: 0,383 0,357 "
                    "0,257. One place serves every frame."
                ),
            },
        },
    },
)
def place(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """Every frame cut to a box of one size at its own place, as the set's next version; with
    no size and no places the set goes on as it is."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to cut")
    ctx.check()
    size, at = str(args.get("size") or "").strip(), str(args.get("at") or "").split()
    if not size and not at:
        return dict(sprite_work.as_it_stands(ctx.studio, name))
    if not size or not at:
        raise Invalid("recipe.place_half", "a place needs both the box's size and where it goes")
    places = [place_of(corner) for corner in at]
    return dict(sprite_work.placed(ctx.studio, name, size_of(size), places))


@step(
    "size",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="one size, feet on one line",
    schema={
        "type": "object",
        "properties": {
            "height": {
                "type": ["integer", "null"],
                "minimum": 1,
                "maximum": 4096,
                "description": "The character's height in pixels; the set's median when left out.",
            },
            "anchor": {"type": "string", "enum": list(ANCHORS), "default": "feet"},
        },
    },
)
def size(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """Every frame's character at one height with its feet on one line, as the set's next
    version: the sheet then plays steady."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to size")
    ctx.check()
    return dict(
        sprite_work.sized(
            ctx.studio,
            name,
            height=_whole(args.get("height")),
            anchor=str(args["anchor"]),
        )
    )


@step(
    "cell",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="one box, one exact size",
    schema={
        "type": "object",
        "properties": {
            "crop": {
                "type": ["string", "null"],
                "description": (
                    "The box every frame is cut to: X,Y,W,H, or character for the box round it "
                    "in all the frames. Nothing is cut when left out."
                ),
            },
            "room": {
                "type": ["integer", "null"],
                "minimum": 0,
                "maximum": 512,
                "description": "Pixels left round the character.",
            },
            "after": {
                "type": "string",
                "enum": ["keep", "fit", "centre"],
                "default": "keep",
                "description": (
                    "After a cut the frames keep the box's size, are scaled back to the size "
                    "they had (fit), or hold the box in their middle (centre)."
                ),
            },
            "to": {
                "type": ["string", "null"],
                "description": "The size every frame then gets, like 184x184; its own without.",
            },
            "width": {
                "type": ["integer", "null"],
                "minimum": 1,
                "maximum": 4096,
                "description": "Instead of a size, a width; the height follows.",
            },
            "height": {
                "type": ["integer", "null"],
                "minimum": 1,
                "maximum": 4096,
                "description": "Or a height; the width follows.",
            },
            "fit": {
                "type": ["string", "null"],
                "enum": ["pad", "crop", "stretch", None],
                "description": (
                    "How the frames meet a size of another shape: held inside it (pad), filling "
                    "it and cut (crop), or stretched to it (stretch); pad when left out. It is "
                    "for a size: a width or a height alone changes no shape."
                ),
            },
            "resample": _RESAMPLE,
        },
    },
)
def cell(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """Every frame cut to one box and brought to one exact size, nothing trimmed and no figure
    measured, each as the set's next version; with neither asked the set goes on as it is."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to size")
    width, height = _whole(args.get("width")), _whole(args.get("height"))
    if sum(bool(way) for way in (args.get("to"), width, height)) > 1:
        raise Invalid(
            "recipe.cell_twice", "give the frames' size, their width or their height, one of them"
        )
    ctx.check()
    resample = str(args.get("resample") or "nearest")
    done: Mapping[str, object] = sprite_work.as_it_stands(ctx.studio, name)
    if args.get("crop"):
        done = sprite_work.cropped(ctx.studio, name, crop_knobs(args))
    if width or height:
        done = sprite_work.followed(ctx.studio, name, width=width, height=height, resample=resample)
    elif args.get("to"):
        knobs = resize_knobs(
            {"to": args["to"], "no_trim": True, "resample": resample, "fit": args.get("fit")}
        )
        done = sprite_work.resized(ctx.studio, name, knobs)
    return dict(done)


@step(
    "warp",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="put it in perspective",
    schema={
        "type": "object",
        "properties": {
            "floor": {
                "type": ["string", "null"],
                "description": (
                    "Lay it on the floor over this many tiles, along the right wall and along "
                    "the left one, like 3x2."
                ),
            },
            "wall": {
                "type": ["string", "null"],
                "enum": ["left", "right", None],
                "description": "Hang it on this wall instead.",
            },
            "wide": {
                "type": ["number", "null"],
                "minimum": 0.1,
                "maximum": 256,
                "description": "On a wall: how many tiles wide; the height follows.",
            },
            "corners": {
                "type": ["string", "null"],
                "description": (
                    "Or where its four corners go, clockwise from the top left, with a space "
                    "between them: 0,20 90,0 90,60 0,88."
                ),
            },
            "tile": {
                "type": ["string", "null"],
                "description": "One tile of the floor on the screen, like 120x60.",
            },
            "resample": _RESAMPLE,
        },
    },
)
def warp(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """Every frame laid on the floor or a wall of an isometric room or pulled to four corners, as
    the set's next version; with none of it asked the set goes on as it is."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to lay")
    ctx.check()
    asked = {knob: args[knob] for knob in WARP_ASKS if args.get(knob)}
    if not asked:
        return dict(sprite_work.as_it_stands(ctx.studio, name))
    if asked.get("corners"):
        asked["corners"] = str(asked["corners"]).split()
    asked["resample"] = str(args.get("resample") or "nearest")
    return dict(sprite_work.warped(ctx.studio, name, warp_knobs(asked)))


@step(
    "pack",
    gives="sheet",
    takes={"frameset": ("frameset",)},
    label="pack the sheet",
    schema={
        "type": "object",
        "properties": {
            "mode": {"type": "string", "enum": list(PACK_MODES), "default": "grid"},
            "columns": {
                "type": ["integer", "null"],
                "minimum": 1,
                "maximum": 256,
                "description": "Frames in a row of a grid; as square as it goes when left out.",
            },
            "padding": {"type": "integer", "minimum": 0, "maximum": 64, "default": 2},
            "trim": {"type": "boolean", "default": False},
        },
    },
)
def pack(ctx: StepContext, args: dict) -> dict:
    """The set's frames packed into a sheet with its atlas, kept in the library."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to pack")
    columns = _whole(args.get("columns"))
    knobs = {
        **({"columns": columns} if columns else {}),
        "mode": args.get("mode") or "grid",
        "padding": int(args.get("padding") or 0),
        "trim": bool(args.get("trim")),
    }
    ctx.check()
    gallery = ctx.app.gallery.pinned(ctx.studio.folder)
    return dict(sprite_work.packed(ctx.studio, ctx.app.build_flow, gallery, name, knobs))


@step(
    "animate",
    gives="animation",
    takes={"sheet": ("sheet",)},
    label="make an animation",
    schema={
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "default": "walk",
                "description": "The animation's name on the sheet.",
            },
            "fps": {"type": "integer", "minimum": 1, "maximum": 60, "default": 8},
            "loop": {"type": "boolean", "default": True},
            "format": {"type": "string", "enum": ["gif", "webp", "apng"], "default": "gif"},
        },
    },
)
def animate(ctx: StepContext, args: dict) -> dict:
    """An animation of every frame on the sheet, stored in its atlas and kept as a preview file."""
    sheet = args.get("sheet") or {}
    name = sheet.get("set")
    if not name:
        raise Invalid("recipe.no_sheet", "there is no sheet to animate")
    ctx.check()
    gallery = ctx.app.gallery.pinned(ctx.studio.folder)
    return dict(
        sprite_work.animated(
            ctx.studio,
            ctx.app.build_flow,
            gallery,
            name,
            args["name"].strip(),
            fps=int(args["fps"]),
            loop=bool(args["loop"]),
            fmt=args["format"],
        )
    )
