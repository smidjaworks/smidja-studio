"""The recipe steps of the build side (``recipes/steps.py``): a kept clip into a frame set, the
frames that stand out picked, the background removed, the strays cleaned, one size with the feet
on one line, the sheet packed and an animation made of it. Each is what the build pages do,
through ``sprite_work.py``, which the agent tools go through too, with the knobs a page would
send. Registered when this module is imported, which the build routes do."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

from sprite_workbench.web.errors import Invalid

from ...recipes.steps import StepContext, Stopped, step
from . import sprite_work
from .sprite_work import ANCHORS, KEY_METHODS, MAX_FRAMES, MAX_KEEP, PACK_MODES, WAYS

_SPAN = {"type": ["number", "null"], "minimum": 0}


def _set_of(args: Mapping[str, object]) -> str | None:
    """The frame set an earlier step handed on."""
    handed = args.get("frameset")
    name = cast("Mapping[str, object]", handed).get("set") if isinstance(handed, dict) else None
    return str(name) if name else None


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
        max_frames=int(args.get("max_frames") or 48),
        should_stop=ctx.stopped,
    )
    if ctx.stopped():
        raise Stopped()
    return {"set": built["set"], "frames": built["frames"], "render": render}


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
            keep=int(args.get("keep") or 12),
            way=str(args.get("way") or "spread"),
            loop=bool(args.get("loop")),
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
    return dict(sprite_work.keyed(ctx.studio, name, key))


@step(
    "clean",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="clean the stray pixels",
    schema={
        "type": "object",
        "properties": {
            "speck_size": {
                "type": "integer",
                "minimum": 1,
                "maximum": 256,
                "description": "Specks and holes of this many pixels or fewer go.",
            },
            "leftover": {"type": "boolean", "default": True},
        },
    },
)
def clean(ctx: StepContext, args: dict[str, object]) -> dict[str, object]:
    """The strays a background removal leaves taken out of every frame, as the set's next
    version; a set with none goes on as it is."""
    name = _set_of(args)
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to clean")
    knobs: dict[str, object] = {"leftover": args.get("leftover", True) is not False}
    speck = _whole(args.get("speck_size"))
    if speck:
        knobs["speck_size"] = speck
    ctx.check()
    return dict(sprite_work.cleaned(ctx.studio, name, knobs))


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
            anchor=str(args.get("anchor") or "feet"),
        )
    )


@step(
    "pack",
    gives="sheet",
    takes={"frameset": ("frameset",)},
    label="pack the sheet",
    schema={
        "type": "object",
        "properties": {
            "mode": {"type": "string", "enum": list(PACK_MODES), "default": "grid"},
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
    knobs = {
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
            (args.get("name") or "walk").strip() or "walk",
            fps=int(args.get("fps") or 8),
            loop=args.get("loop", True) is not False,
            fmt=args.get("format") or "gif",
        )
    )
