"""The render tools: what a model (an MCP agent, the board's chat) may do with the open game's
render line (docs/spec/agent-tools.md).

``queue_render`` puts one render on the line and answers at once with the job's id and its place,
never waiting for it: an asset made **again** (as it was made, with another seed or other words,
as the assets place's *again* does) or a picture **edited** with a pipeline and an instruction (as
*edit…* does). What builds the job is the make area's (``features/make/render_asks.py``): the
routes take it from ``web/deps`` and hand it in as the caller's part ``renders``
(:class:`RenderAsker`), so this area never imports that one. ``list_renders`` reads the line:
each job's state, how far it is and what it made, so a model follows what it queued.

A render is real work (ComfyUI's time), so a proposed turn (ask first, or a line with the web) is
not offered ``queue_render``, and a call is refused; listing only reads, so it lists there too.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import NotRequired, Protocol, TypedDict, cast

from sprite_workbench.web.errors import Invalid
from workbench_agent import JsonObject

from ....agent_tools import Answer, Caller
from ....studio import Studio
from .. import board_pictures
from .pauses import Pause, pause_of, paused_said
from .workbench import RENDERS, Scratch, boards_of

# The tool a proposed turn is not offered.
QUEUES = "queue_render"
# What only one way takes: an again's other words, an edit's instruction, pipeline and pictures.
ONLY = {
    "prompt": "again",
    "instruction": "edit",
    "pipeline": "edit",
    "seeds": "edit",
    "backdrop": "edit",
    "slots": "edit",
    "canvas": "edit",
    "seconds": "edit",
}
# What is still the line's to do, in the order it does it.
AHEAD = ("running", "interrupted", "waiting")
# How many jobs list_renders lists when not told.
LISTED = 20


class RenderAsker(Protocol):
    """What puts a render on the open game's render line, as the page asks it; answers the line's
    entry for it."""

    def again(
        self,
        *,
        render: str | None,
        library: str | None,
        prompt: str | None,
        seed: int | None,
        host: str | None = None,
    ) -> dict[str, object]: ...

    def edit(
        self,
        *,
        render: str | None,
        library: str | None,
        instruction: str,
        pipeline: str | None,
        seeds: int | None,
        seed: int | None,
        backdrop: str | None = None,
        slots: Mapping[str, str] | None = None,
        canvas: Mapping[str, object] | None = None,
        seconds: float | None = None,
        host: str | None = None,
    ) -> dict[str, object]: ...

    def fresh(
        self,
        *,
        prompt: str,
        pipeline: str | None,
        count: int,
        seed: int | None,
        size: str | None,
        lyrics: str | None,
        backdrop: str | None = None,
        host: str | None = None,
        settings: Mapping[str, object] | None = None,
    ) -> dict[str, object]: ...

    def pipelines(self) -> Mapping[str, object]: ...

    def settings(self, asked: str) -> Mapping[str, object]: ...

    def host_names(self) -> Mapping[str, str]: ...

    def retry(self, job_id: str, host: str | None = None) -> dict[str, object]: ...


class Made(TypedDict):
    """A picture, clip or track a job made: its render id, and its library id once kept."""

    render_id: str
    library_id: NotRequired[str]


class Progress(TypedDict):
    done: int
    total: int


class Job(TypedDict):
    """One job of the render line as list_renders says it."""

    id: str
    kind: str
    label: str
    state: str
    asked_at: NotRequired[str]
    ended_at: NotRequired[str]
    pipeline: NotRequired[str]
    host: NotRequired[str]
    words: NotRequired[str]
    progress: NotRequired[Progress]
    failed: NotRequired[int]
    error: NotRequired[str]
    made: list[Made]


class Place(Pause):
    ahead: int


class Queued(Place):
    job_id: str
    way: str
    label: str
    state: str
    images: int
    pipeline: NotRequired[str]


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _number(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _object(value: object) -> Mapping[str, object] | None:
    return cast("Mapping[str, object]", value) if isinstance(value, dict) else None


def _body(entry: Mapping[str, object]) -> Mapping[str, object]:
    body = entry.get("body")
    return cast("Mapping[str, object]", body) if isinstance(body, dict) else {}


def _checked(args: JsonObject) -> str:
    """The way asked, once nothing given is for the other way and an edit has its instruction."""
    way = str(args["way"])
    for arg, belongs in ONLY.items():
        if arg in args and belongs != way:
            raise Invalid(
                "render.arg_not_for_way",
                "{arg} is for {way} only; leave it out, or ask that way",
                arg=arg,
                way=belongs,
            )
    if way == "edit" and not _text(args.get("instruction")):
        raise Invalid(
            "render.instruction_needed", "an edit needs an instruction: what should change"
        )
    if "prompt" in args and not _text(args["prompt"]):
        raise Invalid(
            "render.prompt_blank",
            "a prompt of only spaces says nothing; leave prompt out to keep its own words",
        )
    return way


def _asked(asker: RenderAsker, way: str, args: JsonObject) -> dict[str, object]:
    render, library = _text(args.get("render_id")), _text(args.get("library_id"))
    seed, host = _number(args.get("seed")), _text(args.get("host"))
    if way == "again":
        prompt = _text(args.get("prompt"))
        return asker.again(render=render, library=library, prompt=prompt, seed=seed, host=host)
    return asker.edit(
        render=render,
        library=library,
        instruction=str(args["instruction"]),
        pipeline=_text(args.get("pipeline")),
        seeds=_number(args.get("seeds")),
        seed=seed,
        backdrop=_text(args.get("backdrop")),
        slots=cast("Mapping[str, str] | None", _object(args.get("slots"))),
        canvas=_object(args.get("canvas")),
        seconds=cast("float | None", args.get("seconds")),
        host=host,
    )


def place_in_line(studio: Studio, job_id: str) -> Place:
    """Where ``job_id`` is on the line: how many jobs go before it (the one running, then one a
    restart cut off, then those waiting, each in the line's order), and whether the line is
    paused, read at the same moment."""
    line = studio.renders.state()
    entries = cast("list[dict[str, object]]", line["entries"])
    order = [str(e["id"]) for state in AHEAD for e in entries if e.get("state") == state]
    return {"ahead": order.index(job_id) if job_id in order else 0, **pause_of(line)}


def _queued(entry: Mapping[str, object], way: str, studio: Studio) -> Queued:
    body = _body(entry)
    job_id = str(entry["id"])
    queued: Queued = {
        "job_id": job_id,
        "way": way,
        "label": str(entry.get("label") or ""),
        "state": str(entry.get("state") or "waiting"),
        "images": _number(body.get("seeds")) or 1,
        **place_in_line(studio, job_id),
    }
    if _text(body.get("workflow")):
        queued["pipeline"] = str(body["workflow"])
    return queued


def queue_render(args: JsonObject, caller: Caller) -> Answer:
    boards = boards_of(caller)
    if isinstance(boards, Scratch):
        raise Invalid(
            "render.ask_first",
            "a render is real work, and this turn only proposes; "
            "ask for it in a line without the web, with ask first off",
        )
    way = _checked(args)
    asker = cast("RenderAsker", caller.part(RENDERS))
    queued = _queued(_asked(asker, way, args), way, boards.studio)
    images = queued["images"]
    text = (
        f"queued {way} job {queued['job_id']} ({queued['label']}): "
        f"{images} {'image' if images == 1 else 'images'}"
        + (f" with {queued['pipeline']}" if "pipeline" in queued else "")
        + f", {queued['ahead']} ahead of it{paused_said(queued)}; list_renders follows it, "
        "and what it makes waits in assets for the person to keep"
    )
    return Answer(dict(queued), text=text)


# ---- the line, read --------------------------------------------------------------------------


def _progress(entry: Mapping[str, object]) -> Progress | None:
    """How many of its images a running job has made, as its items say, with those it made before
    a restart (a resumed job's ``made``: its items are only what was left); None before it
    knows."""
    items = entry.get("items")
    if entry.get("state") != "running" or not isinstance(items, list) or not items:
        return None
    rows = cast("list[object]", items)
    earlier = _body(entry).get("made")
    before = len(cast("list[object]", earlier)) if isinstance(earlier, list) else 0
    done = sum(1 for i in rows if isinstance(i, dict) and i.get("status") == "done")
    return {"done": before + done, "total": before + len(rows)}


def _made_ids(entry: Mapping[str, object]) -> list[str]:
    result = entry.get("result")
    ended = (
        cast("Mapping[str, object]", result).get("run_image_ids")
        if isinstance(result, dict)
        else None
    )
    made = ended if isinstance(ended, list) and ended else entry.get("pictures")
    return [str(one) for one in cast("list[object]", made)] if isinstance(made, list) else []


def made_of(ids: Sequence[str], kept: Mapping[str, str]) -> list[Made]:
    """Each render id with the library id it was kept as, when it was."""
    rows: list[Made] = []
    for render_id in ids:
        row: Made = {"render_id": render_id}
        if render_id in kept:
            row["library_id"] = kept[render_id]
        rows.append(row)
    return rows


def _words(entry: Mapping[str, object]) -> str | None:
    """What it renders, when the job says: an again's words, an edit's instruction, the prompt of
    exact images (``generate``)."""
    again = entry.get("again")
    if isinstance(again, dict):
        said = _text(cast("Mapping[str, object]", again).get("words"))
        if said:
            return said
    body = _body(entry)
    items = body.get("items")
    if isinstance(items, list) and items and isinstance(items[0], dict):
        return _text(cast("Mapping[str, object]", items[0]).get("prompt"))
    return _text(body.get("instruction"))


def _failed(entry: Mapping[str, object]) -> int:
    """How many of an ended job's pictures failed."""
    return _number((_object(entry.get("result")) or {}).get("failed")) or 0


def _state(entry: Mapping[str, object]) -> str:
    """The job's state as a model is told it. The line calls a job done once every picture was
    tried; one that tried and made none failed."""
    state = str(entry.get("state") or "")
    return "failed" if state == "done" and _failed(entry) and not _made_ids(entry) else state


def _error(entry: Mapping[str, object]) -> str | None:
    """Why the job failed, or why the first of its pictures that failed did."""
    return _text(entry.get("error")) or _text((_object(entry.get("result")) or {}).get("why"))


def _job(entry: Mapping[str, object], kept: Mapping[str, str], hosts: Mapping[str, str]) -> Job:
    job: Job = {
        "id": str(entry["id"]),
        "kind": str(entry.get("kind") or ""),
        "label": str(entry.get("label") or ""),
        "state": _state(entry),
        "made": made_of(_made_ids(entry), kept),
    }
    asked, ended = (_text(entry.get(key)) for key in ("asked_at", "ended_at"))
    failed, error = _failed(entry), _error(entry)
    if asked:
        job["asked_at"] = asked
    if ended:
        job["ended_at"] = ended
    if failed:
        job["failed"] = failed
    if error:
        job["error"] = error
    pipeline, words, progress = _text(_body(entry).get("workflow")), _words(entry), _progress(entry)
    if pipeline:
        job["pipeline"] = pipeline
    if host := _text(entry.get("host")):
        job["host"] = hosts.get(host, host)
    if words:
        job["words"] = _cut(words)
    if progress:
        job["progress"] = progress
    return job


def _cut(words: str) -> str:
    start = board_pictures.PROMPT_START
    return words if len(words) <= start else words[: start - 1] + "…"


def _job_line(job: Job) -> str:
    said = f"{job['id']}: {job['label']} ({job['kind']}, {job['state']}"
    if "progress" in job:
        said += f", {job['progress']['done']} of {job['progress']['total']}"
    if "host" in job:
        said += f", on {job['host']}"
    said += ")"
    if job["made"]:
        said += " made " + ", ".join(
            m["render_id"] + (f" (kept {m['library_id']})" if "library_id" in m else "")
            for m in job["made"]
        )
    if "failed" in job:
        said += f"; {job['failed']} of {job['failed'] + len(job['made'])} failed"
        said += f": {job['error']}" if "error" in job else ""
        said += "; retry_render makes only those again"
    elif "error" in job:
        said += f"; failed: {job['error']}"
    return said


def list_renders(args: JsonObject, caller: Caller) -> Answer:
    boards = boards_of(caller)
    live = boards.live if isinstance(boards, Scratch) else boards
    line = live.studio.renders.state()
    entries = cast("list[dict[str, object]]", line["entries"])
    wanted, asked = _text(args.get("state")), _text(args.get("job_id"))
    if asked:
        live.studio.renders.get(asked)  # refused when the line has no such job
    rows = [
        e
        for e in reversed(entries)
        if (not asked or e["id"] == asked) and (not wanted or _state(e) == wanted)
    ]
    offset = _number(args.get("offset")) or 0
    shown = rows[offset : offset + (_number(args.get("limit")) or LISTED)]
    kept = board_pictures.kept_as(live.studio, live.gallery) if shown else {}
    # Without what queues renders the line is read all the same, its hosts by their ids.
    asker = cast("RenderAsker | None", caller.parts.get(RENDERS))
    hosts = asker.host_names() if asker else {}
    jobs = [_job(e, kept, hosts) for e in shown]
    listed: JsonObject = {
        "paused": bool(line["paused"]),
        "jobs": jobs,
        "total": len(rows),
        "offset": offset,
        "more": offset + len(shown) < len(rows),
    }
    if line.get("reason"):
        listed["reason"] = str(line["reason"])
    head = "the line is paused" + (f" ({line['reason']})" if line.get("reason") else "")
    text = "\n".join([head] * bool(line["paused"]) + [_job_line(job) for job in jobs])
    return Answer(listed, text=text or "nothing on the render line")
