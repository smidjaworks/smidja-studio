"""The renders of one project, in line: the line of jobs (``jobs/line.py``) for ComfyUI.

The page only asks (``POST /renders``) and watches (``GET /renders``, and ``GET
/progress/{id}`` for the one running, whose board job has the entry's id). The line is kept in
``render_queue.json``. What is the render line's own:

- a render resumed after a restart makes exactly the images it still had to make (their seeds
  and words were written down as ``items``), as the ``items`` kind;
- a render that failed because ComfyUI stopped answering pauses the line (``reason``
  ``comfy``) when renders wait behind it, since they would only fail the same way;
- a stopped render answers with the images it had made;
- the page's waiting list from before the line was kept on the server is taken in once.

What a render *is* -- which images, made how -- is the runner's business (``RenderJobs``),
handed in by :meth:`RenderQueue.bind`; tests drive the line with a fake.
"""

from __future__ import annotations

from pathlib import Path

from comfy_batch import Unreachable

from ...jobs.line import ENDED, MAX_WAITING, STATES, WAIT_S, Line
from ...projectdir import project_file

__all__ = ["ENDED", "KINDS", "MAX_WAITING", "STATES", "WAIT_S", "RenderQueue"]

# What the runner knows how to render. ``items`` is a list of exact images (prompt, words,
# seed): what an interrupted render resumes as.
KINDS = ("queue", "retry", "more", "prompts", "items", "edit")
# An item's own status that means it still has to be made.
UNFINISHED = ("queued", "running")
# What an image is, enough to make it again exactly.
ITEM_KEYS = ("prompt_index", "image_index", "seed", "prompt", "lyrics", "from_id")


class RenderQueue(Line):
    """One project's line of renders, backed by render_queue.json in its folder."""

    KINDS = KINDS
    STATE_FILE = "queue"
    NOUN = "render"
    DEFAULT_LABEL = "rendering"
    ID_PREFIX = "rq-"
    ITEM_KEYS = ITEM_KEYS

    def __init__(self, folder: Path) -> None:
        super().__init__(folder)
        self._take_in_legacy_waiting(Path(folder))

    def _take_in_legacy_waiting(self, folder: Path) -> None:
        """The page's waiting list from before the line was kept here, taken in once."""
        legacy_file = project_file(folder, "waiting")
        legacy = [
            e
            for e in legacy_file.read()
            if isinstance(e, dict)
            and isinstance(e.get("id"), str)
            and isinstance(e.get("body"), dict)
        ]
        known = {e["id"] for e in self.entries}
        for old in legacy:
            if old["id"] not in known and old.get("kind") in KINDS:
                self.entries.append(
                    self._new(old["kind"], old["body"], old.get("label", ""), old["id"])
                )
        self._open_paused_if_stale()
        if legacy_file.path.exists():
            self._save()
            legacy_file.path.unlink(missing_ok=True)

    def resume_as(self, entry: dict) -> dict | None:
        """An interrupted render back in line, as exactly the images it had still to make."""
        plan, items = entry.get("plan"), entry.get("items")
        if not (plan and items):
            # With no plan written it never got as far as its first image: it runs as asked.
            return None
        left = [i for i in items if i.get("status") in UNFINISHED]
        if not left:
            return {"run_image_ids": [i["image_id"] for i in items if i.get("image_id")]}
        entry["kind"] = "items"
        entry["body"] = {
            **plan,
            "items": [{k: i.get(k) for k in ITEM_KEYS if i.get(k) is not None} for i in left],
        }
        entry["items"] = []
        return None

    def summary(self, answer: dict) -> dict:
        """What the file keeps of a render's answer: enough to say how it went."""
        return {
            "run_image_ids": list(answer.get("run_image_ids") or []),
            "failed": len(answer.get("failed") or [])
            or sum(1 for o in answer.get("retried") or [] if o.get("error")),
            "stopped": bool(answer.get("stopped")),
            "aborted": answer.get("aborted", 0),
            "not_rendered": answer.get("not_rendered", 0),
            # Overrides the preset could not take, named node.widget.
            "skipped": list(answer.get("skipped") or []),
        }

    def stopped_answer(self, entry: dict | None) -> dict:
        made = ((entry or {}).get("result") or {}).get("run_image_ids") or []
        return {"run_image_ids": list(made), "failed": [], "skipped": [], "stopped": True}

    def holds_line(self, error: BaseException) -> str | None:
        # ComfyUI stopped answering: what waits would fail the same way, so the line holds it
        # until the person resumes, once ComfyUI is back.
        return "comfy" if isinstance(error, Unreachable) else None
