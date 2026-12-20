"""The recipe steps of the build side (``recipes/steps.py``): a kept clip into a frame set, the
frames that stand out picked, the background removed, the sheet packed and an animation made of
it. Each is what the build pages do, through the same services (the studio, the build flow),
with the knobs a page would send. Registered when this module is imported, which the build
routes do."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from sprite_workbench.web.errors import Invalid

from ... import frameset
from ...recipes.steps import StepContext, Stopped, step

if TYPE_CHECKING:
    from sprite_workbench import Workbench

MAX_FRAMES = 240
MAX_KEEP = 64
METHODS = ("smooth", "hard", "chroma")
MODES = ("grid", "rows", "columns", "packed")


def _set_name(ctx: StepContext, asked: str | None) -> str:
    """The set's name: the one asked, else the run's, as a set name can hold it, and free (a
    second run on the same clip makes ``<name>-2``)."""
    wanted = frameset.slug((asked or "").strip() or ctx.name, room=60)
    return frameset.free_name(ctx.studio.folder, wanted)


def _bench(ctx: StepContext, name: str) -> Workbench:
    """The build stages of a set (the studio keeps one per set)."""
    return cast("Workbench", ctx.studio.bench(name))


def _entry(ctx: StepContext, made: dict) -> str | None:
    """The library entry of what a save made: its copy in the library, else the file itself. The
    run's game's library, asked by its folder: a run goes on outside any request (ADR 0009)."""
    library = ctx.app.gallery.pinned(ctx.studio.folder)
    for key in ("library_copy", "output"):
        if made.get(key):
            found = library.id_of(made[key])
            if found:
                return found
    return None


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
        },
    },
)
def extract(ctx: StepContext, args: dict) -> dict:
    """The first kept clip decoded into a frame set (the set the person has open stays open)."""
    kept = args.get("kept") or {}
    on = args.get("on") or {}
    render = on.get("render") or next(iter(kept.get("kept") or []), None)
    if not render:
        raise Invalid("recipe.no_clip", "there is no kept clip to extract frames from")
    built = ctx.studio.import_render(
        render,
        _set_name(ctx, args.get("name")),
        max_frames=int(args.get("max_frames") or 48),
        should_stop=ctx.stopped,
        opens=False,
    )
    if ctx.stopped():
        raise Stopped()
    return {"set": built["name"], "frames": len(built["frames"]), "render": render}


def _spaced(indices: list[int], keep: int) -> list[int]:
    if len(indices) <= keep:
        return indices
    step_by = len(indices) / keep
    return [indices[int(i * step_by)] for i in range(keep)]


@step(
    "pick",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="pick the frames that stand out",
    schema={
        "type": "object",
        "properties": {
            "keep": {"type": "integer", "minimum": 1, "maximum": MAX_KEEP, "default": 12},
        },
    },
)
def pick(ctx: StepContext, args: dict) -> dict:
    """The set's frames the pick page would suggest (one per run of alike frames), at most
    ``keep`` of them spread over the clip, saved as the set's picks."""
    name = (args.get("frameset") or {}).get("set")
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to pick from")
    keep = int(args.get("keep") or 12)
    bench = _bench(ctx, name)
    frames = bench.pick.payload()["frames"]
    suggested = [f["index"] for f in frames if f["suggested"]] or [f["index"] for f in frames]
    indices = _spaced(suggested, keep)
    ctx.check()
    saved = ctx.app.build_flow.pick(bench, indices)
    return {"set": name, "indices": indices, "frames": saved["written"]}


@step(
    "remove_bg",
    gives="frameset",
    takes={"frameset": ("frameset",)},
    label="remove the background",
    schema={
        "type": "object",
        "properties": {
            "method": {"type": "string", "enum": list(METHODS), "default": "smooth"},
        },
    },
)
def remove_bg(ctx: StepContext, args: dict) -> dict:
    """The picked frames with their background removed, as the set's next version (A1)."""
    name = (args.get("frameset") or {}).get("set")
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to key")
    method = args.get("method") or "smooth"
    if method not in METHODS:
        raise Invalid(
            "recipe.method_unknown", "method must be one of {allowed}", allowed=", ".join(METHODS)
        )
    ctx.check()
    # On the set named, never the one the person has open, which stays open.
    built = ctx.studio.derive("remove-background", key={"method": method}, source=name, opens=False)
    version = built["version"]
    return {"set": name, "frames": version["count"], "version": version["n"]}


@step(
    "pack",
    gives="sheet",
    takes={"frameset": ("frameset",)},
    label="pack the sheet",
    schema={
        "type": "object",
        "properties": {
            "mode": {"type": "string", "enum": list(MODES), "default": "grid"},
            "padding": {"type": "integer", "minimum": 0, "maximum": 64, "default": 2},
            "trim": {"type": "boolean", "default": False},
        },
    },
)
def pack(ctx: StepContext, args: dict) -> dict:
    """The set's frames packed into a sheet with its atlas, kept in the library."""
    name = (args.get("frameset") or {}).get("set")
    if not name:
        raise Invalid("recipe.no_frameset", "there is no frame set to pack")
    knobs = {
        "mode": args.get("mode") or "grid",
        "padding": int(args.get("padding") or 0),
        "trim": bool(args.get("trim")),
    }
    ctx.check()
    bench = _bench(ctx, name)
    made = ctx.app.build_flow.pack(bench, knobs, overwrite=True)
    return {
        "set": name,
        "sheet": made["output"],
        "atlas": made["atlas"],
        "entry": _entry(ctx, made),
    }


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
    anim = (args.get("name") or "walk").strip() or "walk"
    ctx.check()
    bench = _bench(ctx, name)
    flow = ctx.app.build_flow
    stored = flow.animate(bench, anim, {"fps": int(args.get("fps") or 8)})
    exported = flow.export_animation(
        bench, stored["name"], {"format": args.get("format") or "gif"}, overwrite=True
    )
    return {
        "set": name,
        "name": stored["name"],
        "file": exported["output"],
        "entry": _entry(ctx, exported),
    }
