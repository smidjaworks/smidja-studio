"""The renders of one project, in line: the line of jobs (``jobs/line.py``) for ComfyUI.

The page only asks (``POST /renders``) and watches (``GET /renders``, and ``GET
/progress/{id}`` for the one running, whose board job has the entry's id). The line is kept in
``render_queue.json``. What is the render line's own:

- a render resumed after a restart makes exactly the images it still had to make (their seeds
  and words were written down as ``items``), as the ``items`` kind;
- a render cut off because ComfyUI stopped answering does not fail: it is held on the line
  (``interrupted``, as a restart leaves it) and the line pauses (``reason`` ``comfy``), so
  **resume**, once ComfyUI is back, waits on the image it was on by its prompt id and picks up
  what ComfyUI made meanwhile, then makes the rest. A describe or a split has nothing to go on
  from: it fails, and the line pauses only when renders wait behind it;
- a job asked for one of the saved ComfyUI hosts, or whose pipeline runs on one, says it
  (``host``) from the moment it is in line, and goes there when its turn comes whichever host is
  in use by then. One that says none goes to the host in use when its turn comes;
- a stopped render answers with the images it had made;
- a voice job (``VOICE_KINDS``) makes takes, not images, on the same graphics card: it waits its
  turn here, goes on after a restart with the takes it had not made, and one the voice server
  failed fails alone, since the renders behind it do not need that server;
- a describe or a split (``CALLED``) waits its turn here with its work, as ``jobs/comfy_turn.py``
  puts it.

What a render *is* -- which images, made how -- is the runner's business (``RenderJobs``),
handed in by :meth:`RenderQueue.bind`; tests drive the line with a fake.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager, nullcontext
from pathlib import Path
from typing import cast

from comfy_batch import Unreachable
from sprite_workbench.web.errors import Missing, Refusal, error_body

from ...jobs.comfy_turn import DESCRIBE, SPLIT
from ...jobs.line import ENDED, MAX_WAITING, RENDER_LINE, STATES, WAIT_S, Filed, Line
from ...jobs.voice_turn import TAKE_KEYS, VOICE_KINDS, take_left, takes_of
from ...services.comfy_service import Failure, comfy_failure

__all__ = ["CALLED", "ENDED", "KINDS", "MAX_WAITING", "STATES", "WAIT_S", "RenderQueue"]

# What the runner knows how to render. ``items`` is a list of exact images (prompt, words,
# seed): what an interrupted render resumes as.
KINDS = ("queue", "retry", "more", "prompts", "items", "edit")
# ComfyUI work that is not a render, put in line with its work (``jobs/comfy_turn.py``): it
# waits its turn like a render, and a restart ends it stopped.
CALLED = (DESCRIBE, SPLIT)
# An item's own status that means it still has to be made.
UNFINISHED = ("queued", "running")
# What an image is, enough to make it again exactly, and the ComfyUI prompt it was queued as: a
# render a restart cut off waits on that prompt again while ComfyUI still has it.
ITEM_KEYS = ("prompt_index", "image_index", "seed", "prompt", "lyrics", "from_id", "prompt_id")


def _made_so_far(entry: dict) -> list[str]:
    """The images a render has made: before a restart (``made``, in its body once resumed) and
    since (its items)."""
    earlier = entry["body"].get("made") or []
    return [*earlier, *(i["image_id"] for i in entry.get("items") or [] if i.get("image_id"))]


def rest_of_edit(
    body: Mapping[str, object], items: Sequence[Mapping[str, object]], without: Iterable[object]
) -> dict[str, object] | None:
    """The body that makes what is left of an edit: the same seeds, and the images numbered
    ``without`` left out. The seeds follow from the first, which its first image has when the body
    asked for none; None when that was never written down."""
    first = body.get("seed")
    if first is None:
        first = next((item.get("seed") for item in items if item.get("image_index") == 0), None)
    if first is None:
        return None
    skipped = cast("list[int]", body.get("skip") or [])
    return {
        **body,
        "seed": first,
        "skip": sorted({*skipped, *cast("Iterable[int]", without)}),
    }


def _why_failed(answer: Mapping[str, object]) -> str:
    """Why the first image a render could not make failed, in the words it failed with; "" when
    none did."""
    told = [
        *cast("list[Mapping[str, object]]", answer.get("failed") or []),
        *cast("list[Mapping[str, object]]", answer.get("retried") or []),
    ]
    return next((str(one["error"]) for one in told if one.get("error")), "")


class RenderQueue(Line):
    """One project's line of renders, backed by render_queue.json in its folder."""

    KINDS = (*KINDS, *VOICE_KINDS, *CALLED)
    CALLED = CALLED
    STATE_FILE = RENDER_LINE
    NOUN = "render"
    DEFAULT_LABEL = "rendering"
    ID_PREFIX = "rq-"
    ITEM_KEYS = ITEM_KEYS

    def __init__(self, folder: Path) -> None:
        super().__init__(folder)
        # The saved ComfyUI host a job's pipeline runs on (None: the one in use), and how what is
        # asked inside goes to one; ``web.deps.bind_lines`` points both at the app's ComfyUI.
        self.host_of: Callable[[str, Mapping[str, object]], str | None] = lambda kind, body: None
        self.on_host: Callable[[str | None], AbstractContextManager[None]] = lambda host: (
            nullcontext()
        )

    def _new(
        self, kind: str, body: dict[str, object], label: str, entry_id: str | None, filed: Filed
    ) -> dict[str, object]:
        entry = super()._new(kind, body, label, entry_id, filed)
        host = filed.get("host") or self.host_of(kind, body)
        return {**entry, "host": host} if host else entry

    @contextmanager
    def around(self, entry: Mapping[str, object]) -> Iterator[None]:
        with super().around(entry), self.on_host(cast("str | None", entry.get("host"))):
            yield

    def item_keys(self, kind: str) -> tuple[str, ...]:
        return TAKE_KEYS if kind in VOICE_KINDS else super().item_keys(kind)

    def pictures_of(self, entry: Mapping[str, object]) -> list[str]:
        """The images a render has made so far, before a restart and since; a describe, a split
        or a voice job makes none."""
        if entry.get("kind") in (*CALLED, *VOICE_KINDS):
            return []
        return _made_so_far(dict(entry))

    def resume_as(self, entry: dict) -> dict | None:
        """An interrupted render back in line, as exactly the images it had still to make. What
        it had made goes with it (``made``), so its answer still names every image of it."""
        if entry["kind"] in VOICE_KINDS:
            return take_left(entry)
        plan, items, body = entry.get("plan"), entry.get("items"), entry["body"]
        is_edit = entry["kind"] == "edit"
        if not items or not (plan or is_edit):
            # With nothing written it never got as far as its first image: it runs as asked.
            return None
        left = [i for i in items if i.get("status") in UNFINISHED]
        made = _made_so_far(entry)
        if not left:
            return {"run_image_ids": made}
        earlier = {"made": made} if made else {}
        if is_edit:
            # An edit makes its images again from its own body: with the seed it drew, and
            # without the ones that ended (made or failed) before the restart.
            ended = [i["image_index"] for i in items if i.get("status") not in UNFINISHED]
            rest = rest_of_edit(body, items, ended)
            if rest is None:
                return None  # its seeds were never written down: it is asked again whole
            entry["body"] = {**rest, **earlier}
        else:
            entry["kind"] = "items"
            entry["body"] = {
                **(plan or {}),
                "items": [{k: i.get(k) for k in ITEM_KEYS if i.get(k) is not None} for i in left],
                **earlier,
            }
        entry["items"] = []
        return None

    def _end(
        self, entry: dict, state: str, *, result: dict | None = None, error: str | None = None
    ) -> None:
        if state == "stopped" and result is None and entry["kind"] in VOICE_KINDS:
            result = {"takes": [one["take"] for one in takes_of(entry)], "stopped": True}
        elif state == "stopped" and result is None and _made_so_far(entry):
            # Stopped while a restart held it: what it made before the restart is still its own.
            result = self.summary({"run_image_ids": _made_so_far(entry), "stopped": True})
        super()._end(entry, state, result=result, error=error)

    def summary(self, answer: dict) -> dict:
        """What the file keeps of a render's answer: enough to say how it went."""
        if "takes" in answer:
            return {"takes": answer["takes"], "stopped": bool(answer.get("stopped"))}
        why = _why_failed(answer)
        return {
            "run_image_ids": list(answer.get("run_image_ids") or []),
            "failed": len(answer.get("failed") or [])
            or sum(1 for o in answer.get("retried") or [] if o.get("error")),
            **({"why": why} if why else {}),
            "stopped": bool(answer.get("stopped")),
            "aborted": answer.get("aborted", 0),
            "not_rendered": answer.get("not_rendered", 0),
            # Overrides the preset could not take, named node.widget.
            "skipped": list(answer.get("skipped") or []),
            # An edit aimed at a character: the picture it was given.
            **({"portrait_of": answer["portrait_of"]} if answer.get("portrait_of") else {}),
        }

    def images_of(self, entry_ids: list[str]) -> set[str]:
        """The images the renders ``entry_ids`` made (any case), as their entries keep them, so
        a restart loses none: what an ended one answered, and what a running or cut-off one has
        made so far. A job the line no longer lists (dropped with the oldest ended ones) made
        none it can name."""
        wanted = {entry_id.casefold() for entry_id in entry_ids}
        found: set[str] = set()
        with self._lock:
            for entry in self.entries:
                if entry["id"].casefold() not in wanted:
                    continue
                found.update((entry.get("result") or {}).get("run_image_ids") or [])
                found.update(_made_so_far(entry))
        return found

    def stopped_answer(self, entry: dict | None) -> dict:
        made = ((entry or {}).get("result") or {}).get("run_image_ids") or []
        return {"run_image_ids": list(made), "failed": [], "skipped": [], "stopped": True}

    def failure_of(self, error: BaseException) -> Failure | None:
        if isinstance(error, Missing) and error.code == "settings.host_unknown":
            return cast(
                "Failure",
                error_body(
                    "comfy.host_gone",
                    "the ComfyUI host it was put in line for is no longer saved",
                ),
            )
        if isinstance(error, Refusal) and error.code.startswith(("voice.", "sound.")):
            return cast("Failure", error.body())
        # ComfyUI forgot the render it waited on, or never came back: said in the page's words.
        return comfy_failure(error)

    def keeps_job(self, entry: Mapping[str, object], error: BaseException) -> str | None:
        # ComfyUI not answering is no fault of the render's, and it may still be making the
        # image: held, to wait on that image again on resume (its prompt id is in ``items``).
        # A called job's work went when it ran, so it cannot be run again: it fails.
        if isinstance(error, Unreachable) and entry["kind"] not in CALLED:
            return "comfy"
        return None

    def holds_line(self, error: BaseException) -> str | None:
        # ComfyUI stopped answering: what waits would fail the same way, so the line holds it
        # until the person resumes, once ComfyUI is back.
        return "comfy" if isinstance(error, Unreachable) else None
