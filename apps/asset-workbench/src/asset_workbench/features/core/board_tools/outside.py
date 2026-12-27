"""The tools only an agent from outside is offered, over workbench-mcp, never the board's chat
(``mcp_only`` in workbench-api's ``tools.yaml``; docs/spec/agent-tools.md).

Each needs the part ``agent`` (:data:`~.workbench.AGENT`), which only ``/agent/tools`` gives a
caller. What they do is other areas': a render of a new prompt and the pipelines are the make
area's (``RenderAsker``), a set's frames and versions the frames area's (``SpriteMaker``), keeping
the gallery's (:class:`Keeper`); the routes hand each in from ``web/deps``.

- ``list_pipelines``, ``generate``, ``stop_render``, ``keep_pictures``: something new rendered,
  followed with ``list_renders``, stopped, and kept in the library.
- ``view_frames``, ``set_frame_version``: a set's frames seen, and an earlier version gone back to.
"""

from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence
from io import BytesIO
from pathlib import Path
from typing import Protocol, cast

from contact_sheet import Tile, compose, sheet_size
from sprite_workbench.web.errors import Invalid
from workbench_agent import Image as ToolImage
from workbench_agent import JsonObject

from ....agent_tools import Answer, Caller
from ....studio import Studio
from .. import board_pictures
from .pauses import paused_said
from .renders import RenderAsker, made_of, place_in_line
from .sprites import SpriteMaker
from .workbench import KEEPS, RENDERS, SPRITES, Live, boards_of

# The most frames one look shows, and the side of each one's square when none is asked.
MAX_SHOWN = 48
FRAME_SIDE = 160
# The widest look, in pixels: what a model is sent is not shrunk under it.
LOOK_WIDTH = 1536
MAX_COLUMNS = 8


class Keeper(Protocol):
    """What keeps renders in the library, as the assets place does (the gallery's
    ``AssetsService``)."""

    def set_state(self, studio: Studio, ids: list[str], state: str) -> dict[str, object]: ...


def _live(caller: Caller) -> Live:
    return cast("Live", boards_of(caller))


# ---- renders ---------------------------------------------------------------------------------


def list_pipelines(args: JsonObject, caller: Caller) -> Answer:
    listed = cast("RenderAsker", caller.part(RENDERS)).pipelines()
    rows = cast("list[Mapping[str, object]]", listed["pipelines"])
    text = "\n".join(_pipeline_line(row, listed.get("chosen")) for row in rows)
    text = text or "the game has no pipelines"
    hosts = cast("list[Mapping[str, object]]", listed.get("hosts") or [])
    if hosts:
        text += "\nComfyUI hosts: " + ", ".join(_host_said(host) for host in hosts)
    answer: JsonObject = dict(listed)
    if args.get("pipeline"):
        own = cast("RenderAsker", caller.part(RENDERS)).settings(str(args["pipeline"]))
        answer["settings_of"], answer["settings"] = own["ref"], own["settings"]
        settings = cast("list[Mapping[str, object]]", own["settings"])
        text += f"\nsettings of {own['ref']}, for generate:\n"
        text += "\n".join(_setting_line(setting) for setting in settings)
    return Answer(answer, text=text)


def _setting_line(setting: Mapping[str, object]) -> str:
    label, node = setting["label"], setting.get("node")
    said = f"{setting['setting']} ({label}{f' of {node}' if node else ''}): {setting['value']!r}"
    if "length" in setting:
        said += f" (cut: {setting['length']} characters)"
    options = cast("list[object] | None", setting.get("options"))
    if options is not None:
        said += ", one of " + ", ".join(map(str, options))
    elif "min" in setting and "max" in setting:
        said += f", {setting['min']} to {setting['max']}"
    return said


def _host_said(host: Mapping[str, object]) -> str:
    said = [
        *(["in use"] if host["in_use"] else []),
        *([] if host["answers"] else ["not answering"]),
    ]
    return f"{host['name']}" + (f" ({', '.join(said)})" if said else "")


def _pipeline_line(row: Mapping[str, object], chosen: object) -> str:
    needs = cast("list[str]", row["needs"])
    said = f"{row['ref']}: makes {row['makes']}"
    said += f", needs a picture ({', '.join(needs)})" if needs else ", from words alone"
    if row.get("host"):
        said += f", runs on {row['host']}"
    if row["ref"] == chosen:
        said += ", generate's choice"
    if row.get("missing"):
        said += f"; cannot run, missing {', '.join(cast('list[str]', row['missing']))}"
    if row.get("unset"):
        said += f"; cannot run, nothing given to {', '.join(cast('list[str]', row['unset']))}"
    return said


def generate(args: JsonObject, caller: Caller) -> Answer:
    asker = cast("RenderAsker", caller.part(RENDERS))
    entry = asker.fresh(
        prompt=str(args["prompt"]),
        pipeline=cast("str | None", args.get("pipeline")),
        count=cast("int", args.get("count") or 1),
        seed=cast("int | None", args.get("seed")),
        size=cast("str | None", args.get("size")),
        lyrics=cast("str | None", args.get("lyrics")),
        backdrop=cast("str | None", args.get("backdrop")),
        host=cast("str | None", args.get("host")),
        settings=cast("Mapping[str, object] | None", args.get("settings")),
    )
    body = cast("Mapping[str, object]", entry["body"])
    items = cast("list[Mapping[str, object]]", body["items"])
    job_id = str(entry["id"])
    place = place_in_line(_live(caller).studio, job_id)
    queued: JsonObject = {
        "job_id": job_id,
        "label": str(entry.get("label") or ""),
        "state": str(entry.get("state") or "waiting"),
        **place,
        "images": len(items),
        "pipeline": str(body["workflow"]),
        "seed": items[0]["seed"],
    }
    text = (
        f"queued job {job_id}: {len(items)} with {queued['pipeline']} from seed {queued['seed']}, "
        f"{place['ahead']} ahead of it{paused_said(place)}; list_renders follows it"
    )
    return Answer(queued, text=text)


def stop_render(args: JsonObject, caller: Caller) -> Answer:
    line = _live(caller).studio.renders
    job_id = str(args["job_id"])
    before = str(line.get(job_id)["state"])
    stopped = line.stop_entry(job_id, now=not args.get("after_this"))
    state, label = str(stopped["state"]), str(stopped.get("label") or "")
    if state == "running":
        said = f"job {job_id} ({label}) is coming to a stop"
    elif state == before:
        said = f"job {job_id} ({label}) had ended already: {state}"
    else:
        said = f"stopped job {job_id} ({label})"
    stopped_now = state != before or state == "running"
    done: JsonObject = {"job_id": job_id, "label": label, "state": state, "stopped": stopped_now}
    return Answer(done, text=said)


def retry_render(args: JsonObject, caller: Caller) -> Answer:
    """Only what an ended job did not make is put in line again."""
    entry = cast("RenderAsker", caller.part(RENDERS)).retry(
        str(args["job_id"]), cast("str | None", args.get("host"))
    )
    job_id, state = str(entry["id"]), str(entry.get("state") or "waiting")
    place = place_in_line(_live(caller).studio, job_id)
    label = str(entry.get("label") or "")
    text = f"queued job {job_id} for what {args['job_id']} did not make, "
    text += f"{place['ahead']} ahead of it{paused_said(place)}"
    return Answer({"job_id": job_id, "label": label, "state": state, **place}, text=text)


def keep_pictures(args: JsonObject, caller: Caller) -> Answer:
    live = _live(caller)
    ids = list(dict.fromkeys(cast("list[str]", args["render_ids"])))
    for render_id in ids:
        live.studio.generate.image(render_id)  # one the game has not is refused before any is kept
    state = str(args.get("state") or "kept")
    answer = cast("Keeper", caller.part(KEEPS)).set_state(live.studio, ids, state)
    if state != "kept":
        changed = len(cast("list[str]", answer["changed"]))
        where = "put aside" if state == "dropped" else "back to review"
        moved: JsonObject = {"kept": [], "new": 0, "state": state, "changed": changed}
        return Answer(moved, text=f"{changed} {where}")
    refused = cast("list[str]", answer.get("failed") or [])
    entries = board_pictures.kept_as(live.studio, live.gallery)
    kept = made_of([i for i in ids if i not in refused], entries)
    new = len(cast("list[str]", answer["changed"]))
    text = f"kept {new} of {len(ids)} now: " + ", ".join(
        f"{row['render_id']} as library {row.get('library_id', '?')}" for row in kept
    )
    done: JsonObject = {"kept": kept, "new": new}
    if refused:
        why = "; ".join(cast("list[str]", answer.get("notes") or []))
        done |= {"refused": refused, "why": why}
        text += f"; not kept: {', '.join(refused)} ({why})"
    return Answer(done, text=text)


# ---- frame sets ------------------------------------------------------------------------------


class _Numbered(Tile):
    """A frame on the look, captioned with its place in the set (kept as the tile's seed)."""

    @property
    def name(self) -> str:
        return str(self.seed)


def _shown(count: int, asked: Sequence[int] | None, name: str) -> list[int]:
    """The frames a look shows: those asked, else every one, spread over the set past the most."""
    if asked is None:
        if count <= MAX_SHOWN:
            return list(range(count))
        return [i * count // MAX_SHOWN for i in range(MAX_SHOWN)]
    outside = next((i for i in asked if i >= count), None)
    if outside is not None:
        raise Invalid(
            "render.no_such_frame",
            "{set} has {count} frames; there is no frame {number}",
            set=name,
            count=count,
            number=outside + 1,
        )
    return list(dict.fromkeys(asked))


def _columns(count: int, side: int) -> int:
    """As many frames a row as the look is wide enough for."""
    columns = min(count, MAX_COLUMNS)
    while columns > 1 and sheet_size(count, columns=columns, tile=side, caption="name")[0] > (
        LOOK_WIDTH
    ):
        columns -= 1
    return columns


def view_frames(args: JsonObject, caller: Caller) -> Answer:
    name = str(args["set"])
    maker = cast("SpriteMaker", caller.part(SPRITES))
    version, files = maker.frames_of(name, cast("int | None", args.get("version")))
    shown = _shown(len(files), cast("list[int] | None", args.get("indices")), name)
    if not shown:
        raise Invalid("frameset.no_images", "there are no images to build a set from")
    side = cast("int", args.get("size") or FRAME_SIDE)
    tiles: list[Tile] = [_Numbered(Path(files[i]), seed=i) for i in shown]
    look = compose(tiles, columns=_columns(len(tiles), side), tile=side, caption="name")
    out = BytesIO()
    look.save(out, "PNG")
    image: ToolImage = {
        "data": base64.b64encode(out.getvalue()).decode("ascii"),
        "mime": "image/png",
    }
    seen: JsonObject = {
        "set": name,
        "version": version,
        "frames": len(files),
        "shown": shown,
        "width": look.width,
        "height": look.height,
    }
    all_of = "" if len(shown) == len(files) else f", {len(shown)} of them shown"
    return Answer(seen, text=f"{name} version {version}: {len(files)} frames{all_of}", image=image)


def set_frame_version(args: JsonObject, caller: Caller) -> Answer:
    maker = cast("SpriteMaker", caller.part(SPRITES))
    made = maker.make_current(str(args["set"]), cast("int", args["version"]))
    text = f"{made['set']} is at version {made['version']} now, {made['frames']} frames"
    return Answer(dict(made), text=text)


def change_frame_set(args: JsonObject, caller: Caller) -> Answer:
    """A set copied, mirrored or recoloured into a new one, or renamed; the person's stays open."""
    maker = cast("SpriteMaker", caller.part(SPRITES))
    name, action = str(args["set"]), str(args["action"])
    need = "look" if action == "recolour" else "to"
    if need not in args:
        raise Invalid(
            "agent.bad_args",
            "{tool}: {why}",
            tool="change_frame_set",
            why=f"to {action} a set, say {need}",
        )
    if action == "recolour":
        made = maker.recoloured(name, cast("Mapping[str, object]", args["look"]))
    elif action == "rename":
        made = maker.renamed(name, str(args["to"]))
    else:
        flip = str(args.get("flip") or "horizontal") if action == "mirror" else None
        made = maker.copied(name, str(args["to"]), flip)
    done = {"copy": "copied", "mirror": "mirrored", "recolour": "recoloured", "rename": "renamed"}
    text = f"{name} {done[action]}: {made['set']}, {made['frames']} frames"
    return Answer({**made, "from": name}, text=text)
