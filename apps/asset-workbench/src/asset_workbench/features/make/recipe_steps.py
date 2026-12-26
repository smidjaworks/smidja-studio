"""The recipe steps of the make side (``recipes/steps.py``): describe the pictures a reading
names, write prompts from it into a new generate tab, render that tab, and keep what the person
picks. Registered when this module is imported, which the recipes routes do.

Each step works through the services a route would (``ctx.app`` is the app's state) and on the
studio the run is for, never through the active project: a run goes on while the person looks
at another game.
"""

from __future__ import annotations

import contextlib

from comfy_batch import Unreachable
from sprite_workbench.web.errors import Conflict, Invalid

from ... import media as media_kinds
from ... import model_prompts
from ...backdrops import default_of
from ...recipes.steps import AppServices, StepContext, Stopped, Wait, step
from ...services.describe_service import chosen_pipeline
from .flows import DescribeBody, describe_picture


def _comfy_answers(app: AppServices, host: str | None) -> None:
    """ComfyUI (the saved ``host``, None for the one in use) asked before a step hands it work.
    One that does not answer is ``Unreachable``,
    which holds the run on its line until ComfyUI is back (``recipes/runs.py``) where any other
    failure would end it."""
    # Asked afresh: a resume right after ComfyUI came back must not read the old answer.
    with app.comfy.on(host):
        health = app.comfy.health(force=True)
    if not health["ok"]:
        raise Unreachable(health["error"]["message"])


MAX_PROMPTS = 16
MAX_PER = 8
KINDS = tuple(m.id for m in media_kinds.MEDIA.values() if m.target_model)


@step(
    "describe",
    gives="notes",
    takes={"reading": ("reading",)},
    label="describe the pictures",
    schema={
        "type": "object",
        "properties": {
            "workflow": {
                "type": ["string", "null"],
                "description": "The describe pipeline; the one set up when left out.",
            }
        },
    },
)
def describe(ctx: StepContext, args: dict) -> dict:
    """Each picture the reading names, through the describe pipeline: its name and what was seen."""
    reading = args.get("reading") or {}
    # Every picture is asked the "all details" preset, as the person edited it.
    app, question = ctx.app, ctx.app.describe.question()
    chosen = chosen_pipeline(app.comfy, app.settings, ctx.studio, args.get("workflow") or None)
    host = chosen["host"] if chosen else None
    notes = []
    for picture in reading.get("pictures") or []:
        ctx.check()
        _comfy_answers(app, host)
        body = DescribeBody(
            board=picture["file"],
            question=question,
            shape="labelled",
            detail="normal",
            temperature=0.2,
            workflow=args.get("workflow") or None,
        )
        try:
            # In its turn on the render line; a run stopped meanwhile takes it off, or stops it.
            said = describe_picture(
                body,
                ctx.studio,
                app.comfy,
                app.gallery,
                app.settings,
                app.describe,
                app.progress,
                ctx.job_for("describe"),
                gave_up=ctx.stopped,
            )
        except Conflict:
            ctx.check()  # the run's own stop, not a failure of the step
            raise
        text = "; ".join(f"{i['label']}: {i['text']}" for i in said["items"])
        notes.append({"name": picture["name"], "text": text})
    return {"notes": notes}


def _idea(reading: dict, notes: list[dict]) -> str:
    """What the writer is given: the board as read, the pictures as described, the palette."""
    parts = [f"Subject: {reading['subject']}"] if reading.get("subject") else []
    parts.append(reading.get("text") or "")
    if notes:
        parts.append(
            "Reference pictures:\n" + "\n".join(f"- {n['name']}: {n['text']}" for n in notes)
        )
    if reading.get("colours"):
        parts.append("Palette: " + ", ".join(reading["colours"]))
    return "\n\n".join(p for p in parts if p)


@step(
    "write_prompts",
    gives="prompts",
    takes={"reading": ("reading",), "notes": ("notes",)},
    label="write prompts",
    schema={
        "type": "object",
        "properties": {
            "kind": {
                "type": "string",
                "enum": list(KINDS),
                "default": "image",
                "description": "What the prompts are for: a picture, a clip or a track.",
            },
            "count": {"type": "integer", "minimum": 1, "maximum": MAX_PROMPTS, "default": 4},
            "rules": {"type": ["string", "null"], "description": "Rules every prompt follows."},
        },
        "required": ["kind", "count"],
    },
)
def write_prompts(ctx: StepContext, args: dict) -> dict:
    """The writer's prompts from the reading, into a new generate tab named after the run; the
    tab is closed again when the writing fails or the run is stopped."""
    reading = args.get("reading") or {}
    notes = (args.get("notes") or {}).get("notes") or []
    kind = args["kind"]
    if kind not in KINDS:
        raise Invalid(
            "recipe.kind_unknown", "kind must be one of {allowed}", allowed=", ".join(KINDS)
        )
    count = int(args["count"])
    if not 1 <= count <= MAX_PROMPTS:
        raise Invalid("recipe.count_range", "count must be between 1 and {max}", max=MAX_PROMPTS)
    app, studio = ctx.app, ctx.studio
    defaults = app.llm.defaults()
    target = media_kinds.of(kind).target_model or defaults["target_model"]
    # Beside the tab the person is on, which stays the active one: their edits are saved there.
    tab = studio.tabs.add(name=ctx.name)
    try:
        with studio.tabs.using(tab), app.llm.explaining():
            result = studio.prompts.generate(
                app.llm.completer(use="prompts.write"),
                anchor=None,
                idea=_idea(reading, notes),
                count=count,
                target_model=target,
                axes=[],
                rules=args.get("rules") or None,
                model=defaults["model"],
                base_url=defaults["base_url"],
                temperature=0.9,
                prompts=model_prompts.render,
                should_stop=ctx.stopped,
            )
            studio.prompts.save()
        if ctx.stopped():
            raise Stopped()
    except BaseException:
        # A step that failed or was stopped leaves no empty tab behind (a retry makes its own).
        with contextlib.suppress(KeyError, ValueError):
            studio.tabs.close(tab)
        raise
    prompts = [{"label": p["label"], "prompt": p["prompt"]} for p in result["prompts"]]
    return {"tab": tab, "kind": kind, "prompts": prompts, "target_model": target}


def _pipeline(ctx: StepContext, tab: str, kind: str, asked: str | None) -> str:
    """The preset the render uses: the one asked, else the tab's, else the first of the kind."""
    studio = ctx.studio
    if asked:
        return asked
    with studio.tabs.using(tab):
        if studio.pipeline:
            return studio.pipeline
    for workflow in ctx.app.comfy.workflows(studio.folder):
        if workflow.get("type") == kind:
            return workflow["ref"]
    raise Invalid(
        "recipe.no_pipeline", "no {kind} pipeline is set up; add one in game › pipelines", kind=kind
    )


def _rendered_before(ctx: StepContext, job: str) -> dict | None:
    """What the step's render made, when it ended done before the run could take its answer
    (a restart in between): the render line still lists it, so it is not made twice."""
    renders = ctx.studio.renders
    if not renders.has(job):
        return None
    entry = renders.get(job)
    return (entry.get("result") or None) if entry["state"] == "done" else None


@step(
    "render",
    gives="renders",
    takes={"prompts": ("prompts",)},
    label="render",
    schema={
        "type": "object",
        "properties": {
            "pipeline": {
                "type": ["string", "null"],
                "description": "The ComfyUI preset (its ref); the tab's, or the first of the kind, when left out.",
            },
            "per": {"type": "integer", "minimum": 1, "maximum": MAX_PER, "default": 1},
        },
    },
)
def render(ctx: StepContext, args: dict) -> dict:
    """The prompts' tab rendered through the render line; the renders it made. ComfyUI not
    answering, before the render or under it, holds the run instead of failing it."""
    prompts = args.get("prompts") or {}
    tab = prompts.get("tab")
    if not tab:
        raise Invalid("recipe.no_prompts", "there are no prompts to render")
    per = int(args["per"])
    if not 1 <= per <= MAX_PER:
        raise Invalid("recipe.per_range", "per must be between 1 and {max}", max=MAX_PER)
    studio, app = ctx.studio, ctx.app
    ref = _pipeline(ctx, tab, prompts.get("kind") or "image", args.get("pipeline"))
    # A clip or a track is asked for no background: a clip has its start picture's.
    is_image = (prompts.get("kind") or "image") == "image"
    backdrop = {"backdrop": default_of(app.settings.get())} if is_image else {}
    _comfy_answers(app, studio.renders.host_of("queue", {"workflow": ref}))
    job = ctx.job_for("render")
    made = _rendered_before(ctx, job)
    if made is None:
        with studio.tabs.using(tab):
            studio.tabs.tab(tab).pipeline = ref
            entry = studio.renders.submit(
                "queue",
                {"workflow": ref, "images_per_prompt": per, **backdrop},
                f"{ctx.name} · render"[:80],
                entry_id=job,
            )
            # A run stopped while it renders stops the render too.
            made = studio.renders.wait(str(entry["id"]), gave_up=ctx.stopped, stops=True)
    if made.get("stopped") or ctx.stopped():
        raise Stopped()
    return {"tab": tab, "ids": list(made.get("run_image_ids") or []), "pipeline": ref}


@step(
    "keep",
    gives="kept",
    takes={"renders": ("renders",)},
    stops=True,
    label="you keep what fits",
    schema={"type": "object", "properties": {}},
)
def keep(ctx: StepContext, args: dict) -> dict | Wait:
    """Stops for the person: they keep renders in assets (or hand the ids back with go on); the
    step answers with the ones kept."""
    renders = args.get("renders") or {}
    ids = list(renders.get("ids") or [])
    if ctx.given is None:
        detail = {"renders": ids, "tab": renders.get("tab")}
        return Wait("keep what fits", detail, code="recipe.wait.keep")
    chosen = ctx.given.get("kept")
    if not isinstance(chosen, list):
        kept = ctx.app.gallery.kept_renders(ctx.studio.folder)
        chosen = [i for i in ids if i in kept]
    return {"kept": [i for i in chosen if i in ids], "tab": renders.get("tab")}
