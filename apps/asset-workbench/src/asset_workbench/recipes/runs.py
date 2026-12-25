"""Recipe runs: a line of them per game (``recipe_runs.json``), each walking its plan's steps.

A run is a job on the ``recipes`` line (``jobs/line.py``): one at a time per game, kept on
disk, interrupted by a restart. Its steps put their own work on the other lines (a render on
``comfy``) and wait for it, so pausing or stopping the render line holds the recipe too.
Pausing the recipes line itself holds the running run before its next step (and between a
step's parts, where it has them): the walk waits at :meth:`StepContext.check`.

What a run has done is its progress, written after every step (``keep(plan=...)``):
``answers`` by step id, the ids ``done``, each loop's ``rounds`` and where it is, and
``parked_at`` while it waits for the person. A run that carries on does so from there, and a
step that answered is never run again. Two things carry a run on: the line's **resume**, for a
run cut off (by a restart, or by ComfyUI not answering, below), and *go on*, for a run parked
at a step for the person. A run that ended (``done``, ``failed``, ``stopped``) does not carry
on: it is run again as a new run of the same plan.

A step that finds ComfyUI not answering raises ``comfy_batch.Unreachable``, as a render does
when ComfyUI stops under it. The run does not fail for that: it stays on the line cut off, the
line pauses with ``reason`` ``comfy`` (:meth:`RecipeLine.keeps_job`), and resume, once ComfyUI
is back, runs that step again. A run something else owns fails as before; its owner decides.
"""

from __future__ import annotations

import copy

from comfy_batch import Unreachable
from workbench_audit import audited
from workbench_events import Recipe

from ..jobs.line import Line
from .plan import check_plan, from_ids, is_loop
from .steps import StepContext, Stopped, Wait, step_of


class RecipeLine(Line):
    KINDS = ("recipe",)
    STATE_FILE = "recipe_runs"
    NOUN = "recipe run"
    DEFAULT_LABEL = "a recipe"
    ID_PREFIX = "rr-"

    def __init__(self, folder) -> None:
        super().__init__(folder)
        # A run that something else owns (a refine loop: its session keeps where it was, and
        # the person resumes it there) is not resumed by the line after a restart.
        owned = [e for e in self.entries if e["state"] == "interrupted" and e["body"].get("owner")]
        for entry in owned:
            self._end(entry, "stopped", error="the server stopped")
        if owned:
            self._open_paused_if_stale()
            self._save()

    def resume_as(self, entry: dict) -> dict | None:
        # What the run had done, handed back to it; it carries on from there.
        entry["body"] = {**entry["body"], "progress": entry.get("plan")}
        return None

    def summary(self, answer: dict) -> dict:
        return {"stopped": bool(answer.get("stopped")), "answers": answer.get("answers") or {}}

    def keeps_job(self, entry: dict, error: BaseException) -> str | None:
        # ComfyUI not answering is no fault of the run's: it is held, to go on from the step
        # it was on once ComfyUI is back, as the render line holds its renders.
        return "comfy" if is_held_by(entry["body"], error) else None

    def stop_entry(self, entry_id: str, *, now: bool = True) -> dict:
        """Stop one run. A run that had begun and is not walking now (parked for the person,
        cut off, or back in line after either) ends here, not in its walk, so its end is told
        from here: the runner records it as the walk would have."""
        with self._lock:
            before = self._find(entry_id)
            had_begun = before["state"] in ("parked", "interrupted") or (
                before["state"] == "waiting" and bool(before.get("resumed"))
            )
            entry = super().stop_entry(entry_id, now=now)
            runner = self._runner
        if had_begun and runner is not None:
            runner.stopped_off_the_walk(entry)
        return entry


def is_held_by(body: dict, error: BaseException) -> bool:
    """Whether a run's failure holds it on the line rather than ending it (ComfyUI did not
    answer); a run something else owns is never held, its owner resumes it its own way."""
    return isinstance(error, Unreachable) and not body.get("owner")


class _Parked(Exception):
    def __init__(self, at: str, wait: Wait) -> None:
        super().__init__(at)
        self.at, self.wait = at, wait


def _resolve(value, answers: dict):
    """An arg with its ``from`` replaced by that step's answer (the first of several that has one)."""
    ids = from_ids(value)
    if ids:
        return next((copy.deepcopy(answers[i]) for i in ids if i in answers), None)
    if isinstance(value, dict):
        return {k: _resolve(v, answers) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(v, answers) for v in value]
    return value


def new_progress() -> dict:
    return {"answers": {}, "done": [], "loops": {}, "parked_at": None}


class Walk:
    """One go of a run through its plan, from its progress, until it ends, parks or is stopped."""

    def __init__(self, steps: list[dict], ctx: StepContext, progress: dict, keep) -> None:
        self.steps, self.ctx, self.progress, self.keep = steps, ctx, progress, keep
        given_to = progress.get("parked_at")
        self.given = {given_to: ctx.given} if given_to and ctx.given is not None else {}
        progress["parked_at"] = None

    def run(self) -> dict:
        """The run's answer: every step's, or ``parked`` (where and why), or ``stopped``."""
        try:
            for spec in self.steps:
                self._one(spec)
        except _Parked as parked:
            self.progress["parked_at"] = parked.at
            self._save()
            wait = parked.wait
            return {"parked": {"at": parked.at, "why": wait.why, "code": wait.code, **wait.detail}}
        except Stopped:
            return {"stopped": True, "answers": self.progress["answers"]}
        return {"answers": self.progress["answers"]}

    def _save(self) -> None:
        self.keep(plan=self.progress)

    def _one(self, spec: dict) -> None:
        done = self.progress["done"]
        if is_loop(spec):
            if spec["id"] not in done:
                self._loop(spec)
                done.append(spec["id"])
        else:
            self._step(spec, done)
        self._save()

    def _step(self, spec: dict, done: list[str]) -> None:
        """Run a step once (``done`` is where its id goes: the plan's, or a loop round's)."""
        at = spec["id"]
        if at in done:
            return
        self.ctx.check()
        after = at + ":after"
        if after in self.given:
            # The person looked after it answered, and said go on.
            del self.given[after]
            done.append(at)
            return
        self.ctx.given = self.given.pop(at, None)
        self.ctx.at_step(at)
        args = _resolve(spec.get("args") or {}, self.progress["answers"])
        found = step_of(spec["step"])
        if found is None:  # the plan was checked when it was asked; a step since unregistered
            raise LookupError(f"there is no step {spec['step']}")
        answer = found.called(self.ctx, args if isinstance(args, dict) else {})
        if isinstance(answer, Wait):
            raise _Parked(at, answer)
        self.progress["answers"][at] = answer
        if spec.get("stop"):
            raise _Parked(after, Wait("look", {"step": at}, code="recipe.wait.look"))
        done.append(at)

    def _loop(self, spec: dict) -> None:
        loop, lid = spec["loop"], spec["id"]
        state = self.progress["loops"].setdefault(lid, {"round": 1, "done": [], "rounds": []})
        asked = self.given.pop(lid, None)
        if asked is not None and not asked.get("again", True):
            return self._end_loop(lid, state)
        while state["round"] <= loop["max"]:
            self.ctx.round, self.ctx.rounds = state["round"], loop["max"]
            for inner in loop["steps"]:
                self._step(inner, state["done"])
                self._save()
            self._close_round(loop, state)
            last = self.progress["answers"].get(loop["steps"][-1]["id"]) or {}
            if loop.get("until") == "matches" and last.get("matches"):
                break
            asks = loop.get("until") == "you" or loop.get("stop_each")
            if asks and state["round"] <= loop["max"]:
                done = {"round": state["round"] - 1}
                raise _Parked(lid, Wait("another round", done, code="recipe.wait.round"))
        self.ctx.round = self.ctx.rounds = 0
        return self._end_loop(lid, state)

    def _close_round(self, loop: dict, state: dict) -> None:
        answers = self.progress["answers"]
        state["rounds"].append({s["id"]: answers.get(s["id"]) for s in loop["steps"]})
        state["round"] += 1
        state["done"] = []
        self._save()

    def _end_loop(self, lid: str, state: dict) -> None:
        self.progress["answers"][lid] = {"rounds": state["rounds"]}


class RecipeRunner:
    """What runs the recipes line's jobs: checks a plan when it is asked, walks it when its turn
    comes. ``app`` is the app's state (its services), ``studio`` the game the line is for.
    ``owners`` are what may own a run by name (``body["owner"]``), handed to its steps."""

    def __init__(self, app, studio, board, owners: dict | None = None) -> None:
        self.app, self.studio, self.board = app, studio, board
        self.owners = dict(owners or {})

    def validate(self, kind: str, body: dict) -> None:
        # Only a run something owns (a refine loop's) may name the steps its owner runs.
        check_plan(body.get("steps"), owned=bool(body.get("owner")))

    # A run goes on the recipes line's thread: it is audited as a job, and what its steps call
    # (a render, the writer, the describe pipeline) is filed under it.
    @audited(
        "job",
        "recipe run",
        target=lambda self, entry_id, kind, body, keep: f"{body.get('name')} · {entry_id}",
        scope=lambda self, entry_id, *_: {
            "job_id": entry_id,
            "project": str(self.studio.folder) if self.studio is not None else None,
        },
        announce=True,
    )
    def run(self, entry_id: str, kind: str, body: dict, keep) -> dict:
        progress = copy.deepcopy(body.get("progress")) or new_progress()
        ctx = StepContext(
            run_id=entry_id,
            studio=self.studio,
            app=self.app,
            given=body.get("given"),
            stopped=lambda: self.board.was_cancelled(entry_id) or self.board.is_cancelled(entry_id),
            # The line paused: its pause is the board's, on the run's own job.
            held=lambda: self.board.gate(entry_id, -1) == "hold",
            job_id=entry_id,
            owner=self.owners.get(body.get("owner")),
            name=body.get("name") or "a recipe",
        )
        fresh = body.get("progress") is None and body.get("given") is None
        if fresh:
            self._record(entry_id, body, "started")
        try:
            with self.board.job(entry_id, ctx.name):
                answer = Walk(body["steps"], ctx, progress, keep).run()
        except Exception as error:
            # A run the line holds has not ended: nothing is told until it has.
            if not is_held_by(body, error):
                self._record(entry_id, body, "failed")
            raise
        if "parked" in answer:
            self._record(entry_id, body, "parked", step=answer["parked"].get("at"))
        else:
            self._record(entry_id, body, "stopped" if answer.get("stopped") else "done")
        return answer

    def stopped_off_the_walk(self, entry: dict) -> None:
        """A run stopped while it was not walking (see :meth:`RecipeLine.stop_entry`)."""
        self._record(entry["id"], entry["body"], "stopped")

    def _record(self, entry_id: str, body: dict, state: str, step: str | None = None) -> None:
        """A line in the game's activity; a run that something else owns (a refine loop) has its own."""
        events = getattr(self.studio, "events", None)
        if events is None or body.get("owner"):
            return
        events.record(
            Recipe.model_validate(
                {
                    "run": entry_id,
                    "recipe": body.get("recipe"),
                    "name": body.get("name"),
                    "state": state,
                    "step": step,
                }
            )
        )
