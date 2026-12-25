"""The refine loops of one project, run on the server: render a prompt, have a vision model
describe what came out, have the writer propose a prompt closer to what is wanted, then wait
for the person (or, in auto-run, go round again).

The loop used to run in the page, which lost a round on a reload and had to stop every loop
when another project was opened (every route acts on the active project). Here a loop
belongs to its project's studio and runs as a recipe (``refine_recipe``: render, describe and
improve inside a loop step) on the game's recipes line; the page only watches (``GET /refine``)
and asks (run, stop, resume, improve again).

Each step writes the loop to ``refine.json`` in the project's ``.asset-workbench/``, so a
server stopped mid-round loses nothing that was done: the loop opens as ``interrupted`` with
the step it reached and the renders already made, and **resume** carries on from there
without rendering again.

The work of each step (render, describe, improve) is handed in as one object, so the
routes and this share it, and tests drive the loop with fakes. The recipe's steps are
registered at the end of this module.
"""

from __future__ import annotations

import copy
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path

from sprite_workbench.web.errors import Conflict, Invalid, Missing, error_of
from workbench_audit import audited

from ...projectdir import project_file
from ...recipes.runs import RecipeLine, RecipeRunner
from ...recipes.steps import StepContext, step
from ...recipes.steps import Stopped as RecipeStopped
from ...services.progress import ProgressBoard
from ..make.prompts_stage import clean_refine

BUSY = ("render", "describe", "improve")
MAX_AUTO = 5
MAX_SESSIONS = 200
# How often a render that has to wait for the project's render lock looks again.
WAIT_S = 0.5
# What a round takes from the writer's answer.
PROPOSAL_FIELDS = ("reason", "lines", "unchanged", "note")


class Stopped(Exception):
    """The person asked the loop to stop."""


class RenderBusy(Exception):
    """The project's render lock is held by another render; the step waits and asks again."""


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def differing(lines: list[dict]) -> int:
    return sum(1 for line in lines if line.get("verdict") == "differs")


def worth_another_round(round_: dict, earlier: list[dict]) -> bool:
    """As the page decided it: a new proposal, something still differs, and not tried before."""
    if not round_.get("proposal") or round_.get("unchanged"):
        return False
    if round_.get("lines") and differing(round_["lines"]) == 0:
        return False
    return not any(_norm(r["prompt"]) == _norm(round_["proposal"]) for r in earlier)


def picture_key(picture: dict, workflow: str | None) -> str:
    """Another model's description of the same picture is not the same answer."""
    return f"{picture.get('kind')}:{picture.get('id')}|{workflow or ''}"


def proposal_of(improved: dict) -> dict:
    """The fields of a round that the writer's answer fills."""
    return {"proposal": improved["prompt"], **{key: improved[key] for key in PROPOSAL_FIELDS}}


def _kept_form(kept: dict | None) -> dict:
    """The panel's fields as the row kept them, or a new loop's defaults."""
    workflow = kept["workflow"] if kept else None
    return {
        "target": kept["target"] if kept else "",
        "keep": kept["keep"] if kept else [],
        "per": kept["per"] if kept else 2,
        "same_seed": kept["same_seed"] if kept else True,
        "seed": kept["seed"] if kept else None,
        "workflow": workflow or "",
        "picture": kept["picture"] if kept else None,
    }


def _kept_reference(kept: dict | None) -> dict | None:
    """The kept description of the picture to match, under the key it was described for."""
    picture = kept["picture"] if kept else None
    if not picture:
        return None
    return {
        "key": f"reference:{picture['file'].split('/')[-1]}|{kept['workflow'] or ''}",
        "items": kept["picture_items"],
    }


def _session_from(record: dict | None, label: str, slot: int) -> dict:
    """A new loop, starting from what the row kept (``clean_refine``'s shape), if anything."""
    kept = clean_refine(record) if record else None
    rounds = [{**r, "n": i + 1} for i, r in enumerate(kept["rounds"])] if kept else []
    return {
        "id": "rf-" + uuid.uuid4().hex[:12],
        "label": label,
        "slot": slot,
        "form": _kept_form(kept),
        "rounds": rounds,
        "step": "awaiting" if rounds else "idle",
        "failure": None,
        "auto": None,
        "job_id": None,
        "phase": None,
        "reference": _kept_reference(kept),
        "stored": kept["picture"] if kept else None,
        "question": None,
        "made": len(rounds),
        "pending": None,
        "version": 0,
    }


def _without_upload(session: dict) -> dict:
    """A loop kept before a dropped picture was stored as the round is asked: its form held the
    file's bytes. The copy the describe step stored stands in for them."""
    form = session.get("form")
    if not isinstance(form, dict):
        return session
    picture = form.get("picture")
    if not isinstance(picture, dict) or picture.get("kind") != "upload":
        return session
    return {**session, "form": {**form, "picture": session.get("stored")}}


class _StopSignal:
    """A loop's stop: the person's (refine's own stop, or the step's job stopped from the
    activity bar) or the run's (the recipes line stopping it)."""

    def __init__(self, event: threading.Event, ctx: StepContext | None = None) -> None:
        self.event, self.ctx = event, ctx

    def is_set(self) -> bool:
        return self.event.is_set() or bool(self.ctx and self.ctx.stopped())

    def set(self) -> None:
        self.event.set()

    def wait(self, timeout: float) -> bool:
        return self.event.wait(timeout) or self.is_set()


# The built-in recipe a refine loop runs: render, describe, improve, round and round until the
# writer has nothing new to try or the rounds asked for are made. Each step works on the loop's
# session (kept in refine.json), which is what the page reads.
def refine_recipe(session_id: str, settings: dict, rounds: int, *, resume: bool) -> list[dict]:
    on = {"session": session_id}
    return [
        {"id": "start", "step": "refine.start", "args": {**on, "settings": settings}},
        {
            "id": "rounds",
            "loop": {
                "until": "matches",
                "max": rounds,
                "steps": [
                    {
                        "id": "render",
                        "step": "refine.render",
                        "args": {
                            **on,
                            "settings": {"from": ["improve", "start"]},
                            "resume": resume,
                        },
                    },
                    {"id": "describe", "step": "refine.describe", "args": on},
                    {"id": "improve", "step": "refine.improve", "args": on},
                ],
            },
        },
        {"id": "settle", "step": "refine.settle", "args": on},
    ]


class RefineLoops:
    """One project's refine loops, kept in refine.json beside its other state.

    A loop runs as a recipe on the game's recipes line (``line``; one of its own when none is
    given, as in tests), so it takes its turn with other runs and a restart leaves it here,
    interrupted, for the person to resume or discard.
    """

    def __init__(self, folder: Path, line: RecipeLine | None = None, board=None) -> None:
        self.file = project_file(Path(folder), "refine")
        self.path = self.file.path
        self._lock = threading.RLock()
        self._stop: dict[str, threading.Event] = {}
        # What the steps of a loop are done with: the steps object and the studio its last run
        # was asked with (the routes hand them over on every run).
        self._steps = None
        self._studio = None
        # The generate tab a loop is started in, and how to run as that tab's (the Studio's tabs).
        self.tab_of = lambda: "1"
        self.scope = lambda tab: nullcontext()
        self.sessions: list[dict] = []
        for kept in self.file.read()[:MAX_SESSIONS]:
            if not isinstance(kept, dict) or not isinstance(kept.get("id"), str):
                continue
            # A round that was running when the server stopped did not finish; say so.
            if kept.get("step") in BUSY:
                kept = {**kept, "step": "interrupted", "job_id": None, "phase": None, "auto": None}
            self.sessions.append(_without_upload(kept))
        if line is None:
            board = board or ProgressBoard()
            line = RecipeLine(Path(folder))
            line.bind(RecipeRunner(None, None, board, owners={"refine": self}), board)
        self.line = line

    # ---- reading -------------------------------------------------------------

    def list(self) -> list[dict]:
        """The loops of the current generate tab's prompts."""
        with self._lock:
            return [self._public(session) for session in self._here()]

    def _here(self) -> list[dict]:
        # A loop from before tabs belongs to the first tab.
        tab = self.tab_of()
        return [session for session in self.sessions if session.get("tab", "1") == tab]

    def get(self, session_id: str) -> dict:
        with self._lock:
            return self._public(self._find(session_id))

    @staticmethod
    def _public(session: dict) -> dict:
        return copy.deepcopy(session)

    def _find(self, session_id: str) -> dict:
        for session in self.sessions:
            if session["id"] == session_id:
                return session
        raise Missing("refine.session_missing", "no refine loop {id}", id=session_id)

    def busy(self, session_id: str) -> bool:
        """Whether the loop's run is running or waiting its turn on the recipes line."""
        try:
            run = self._find(session_id).get("run")
        except KeyError:
            return False
        if not run or not self.line.has(run):
            return False
        return self.line.get(run)["state"] in ("waiting", "running")

    # ---- writing ---------------------------------------------------------------

    def _save(self) -> None:
        self.file.write(self.sessions[-MAX_SESSIONS:])

    def _update(self, session: dict, **change) -> None:
        with self._lock:
            session.update(change)
            session["version"] = session.get("version", 0) + 1
            self._save()

    def _fail(self, session: dict, step: str, error: Exception, **change) -> None:
        """End what was running as failed, saying at which step and why: a refusal's own
        Error object, anything else ``refine.step_failed`` with its words."""
        self._update(
            session,
            step="failed",
            failure={"step": step, **error_of(error, "refine.step_failed")},
            phase=None,
            job_id=None,
            **change,
        )

    def ensure(self, label: str, slot: int, record: dict | None) -> dict:
        """The loop for a prompt: the one already here (by label, the slot settling a tie), else a new one."""
        with self._lock:
            same = [session for session in self._here() if session["label"] == label]
            found = next(
                (session for session in same if session["slot"] == slot), same[0] if same else None
            )
            if found is None:
                found = {**_session_from(record, label, slot), "tab": self.tab_of()}
                self.sessions.append(found)
                self._save()
            return found

    def forget(self, session_id: str) -> None:
        """Drop a loop that is not running (its row was removed, or the person discarded it)."""
        with self._lock:
            if self.busy(session_id):
                raise Conflict("refine.loop_running", "that loop is running; stop it first")
            self.sessions = [session for session in self.sessions if session["id"] != session_id]
            self._save()

    # ---- running ---------------------------------------------------------------

    def run(
        self,
        steps,
        studio,
        *,
        label: str,
        slot: int,
        record: dict | None,
        form: dict,
        settings: dict,
        rounds: int = 1,
    ) -> dict:
        """Start ``rounds`` rounds (more than one is auto-run) with ``settings``; answers at once."""
        if not 1 <= rounds <= MAX_AUTO:
            raise Invalid("refine.rounds_range", "rounds must be between 1 and {max}", max=MAX_AUTO)
        with self._lock:
            session = self.ensure(label, slot, record)
            if self.busy(session["id"]):
                raise Conflict(
                    "refine.prompt_busy", "this prompt is already being refined; stop it first"
                )
            session["slot"] = slot
            self._update(
                session,
                form=form,
                failure=None,
                step="render",
                pending=None,
                auto=rounds if rounds > 1 else None,
            )
            self._start(steps, studio, session, settings, rounds, resume=False)
            return self._public(session)

    def resume(self, steps, studio, session_id: str) -> dict:
        """Carry on an interrupted round from the step it reached."""
        with self._lock:
            session = self._find(session_id)
            if self.busy(session_id):
                raise Conflict("refine.already_running", "this loop is already running")
            if session["step"] != "interrupted" or not session.get("pending"):
                raise Invalid("refine.nothing_to_resume", "there is no interrupted round to resume")
            pending = session["pending"]
            self._update(session, step=pending.get("at") or "render", failure=None)
            rounds_left = max(1, session.get("auto_left") or 1)
            self._start(steps, studio, session, pending["settings"], rounds_left, resume=True)
            return self._public(session)

    def discard(self, session_id: str) -> dict:
        """Give up an interrupted round; the rounds before it stay."""
        with self._lock:
            session = self._find(session_id)
            if self.busy(session_id):
                raise Conflict("refine.loop_running", "this loop is running; stop it first")
            step = "awaiting" if session["rounds"] else "idle"
            self._update(session, pending=None, step=step, failure=None)
            return self._public(session)

    def stop(self, session_id: str, board=None) -> dict:
        with self._lock:
            session = self._find(session_id)
            event = self._stop.get(session_id)
            if event is not None:
                event.set()
            if board is not None and session.get("job_id"):
                board.cancel(session["job_id"])
            run = session.get("run")
            if run and self.line.has(run) and self.line.get(run)["state"] == "waiting":
                # Not started yet: off the line.
                self.line.stop_entry(run)
                self._settle(session, step="awaiting" if session["rounds"] else "idle")
            return self._public(session)

    def improve_again(
        self, steps, session_id: str, *, n: int, target: str, keep: list[str], rules: str
    ) -> dict:
        """Ask the writer again for round ``n``, with the keep list as it is now."""
        with self._lock:
            session = self._find(session_id)
            if self.busy(session_id):
                raise Conflict(
                    "refine.loop_running_wait", "this loop is running; wait for it or stop it"
                )
            round_ = next((r for r in session["rounds"] if r.get("n") == n), None)
            if round_ is None:
                raise Invalid("refine.no_round", "there is no round {n}", n=n)
            asked = {
                "target": target,
                "prompt": round_["prompt"],
                "seen": round_["seen"],
                "keep": keep,
                "rules": rules,
            }
            on = {"session": session_id}
            plan = [
                {
                    "id": "again",
                    "step": "refine.improve_again",
                    "args": {**on, "n": n, "asked": asked},
                }
            ]
            self._submit(steps, None, session, plan, "improving again")
            return self._public(session)

    def _improve_again(self, steps, session: dict, stop, n: int, asked: dict) -> None:
        """Round ``n``'s proposal asked for again; a stop leaves the round as it was."""
        self._update(session, step="improve", failure=None, phase="asking the writer")
        try:
            improved = self._ask_writer(steps, session, stop, asked)
            with self._lock:
                rounds = [
                    {**r, **proposal_of(improved)} if r.get("n") == n else r
                    for r in session["rounds"]
                ]
                self._update(session, rounds=rounds, step="awaiting", phase=None, job_id=None)
        except Stopped:
            self._update(session, step="awaiting", phase=None, job_id=None)
        except Exception as error:  # noqa: BLE001 -- what the writer said goes to the person, as the page showed it
            self._fail(session, "improve", error)

    def close(self, board=None) -> None:
        """The project is closing: every running loop is asked to stop."""
        with self._lock:
            for session in self.sessions:
                if self.busy(session["id"]):
                    self.stop(session["id"], board)

    def join(self, timeout: float = 5.0) -> None:
        """Wait for the loops' runs to end (tests, and a server going down)."""
        deadline = time.monotonic() + timeout
        while any(self.busy(s["id"]) for s in list(self.sessions)):
            if time.monotonic() > deadline:
                return
            time.sleep(0.005)

    def _start(
        self, steps, studio, session: dict, settings: dict, rounds: int, *, resume: bool
    ) -> None:
        plan = refine_recipe(session["id"], settings, rounds, resume=resume)
        self._submit(steps, studio, session, plan, f"refine · {session['label']}"[:80])

    def _submit(self, steps, studio, session: dict, plan: list[dict], name: str) -> None:
        """Put the loop's run on the recipes line, as its tab's. A run asked with no studio
        (improve again) keeps the one another loop's steps are rendering with."""
        self._steps = steps
        if studio is not None:
            self._studio = studio
        self._stop[session["id"]] = threading.Event()
        body = {"name": name, "owner": "refine", "steps": plan}
        with self.scope(session.get("tab", "1")):
            entry = self.line.submit("recipe", body, name)
        self._update(session, run=entry["id"])

    def _work_with(self) -> tuple[object, object]:
        """The steps object and studio the loop's last run was asked with."""
        if self._steps is None:
            raise RuntimeError("a refine step ran before any loop was started")
        return self._steps, self._studio

    def _signal(self, session: dict, ctx: StepContext) -> _StopSignal:
        event = self._stop.setdefault(session["id"], threading.Event())
        return _StopSignal(event, ctx)

    def _settle(self, session: dict, **change) -> None:
        """A run over, however it ended: nothing is going round any more."""
        self._update(session, auto=None, auto_left=None, job_id=None, phase=None, **change)

    # A step's board job is opened under an id the page can follow, and closed when it ends.
    # Each step is audited as part of its loop's job; a stop (or a busy render line) is not an error.
    @audited(
        "job",
        "refine step",
        target=lambda self, steps, fn, session, event, what, **_: what,
        scope=lambda self, steps, fn, session, *_, **kw: {
            "job_id": session["id"],
            "project": str(kw["studio"].folder) if kw.get("studio") else None,
        },
        stops=(Stopped, RenderBusy),
    )
    def _step(self, steps, fn, session: dict, event, what: str, **kwargs):
        if event.is_set():
            raise Stopped()
        job_id = f"{session['id']}-{uuid.uuid4().hex[:8]}"
        self._update(session, job_id=job_id, phase=what)
        result = fn(job_id, **kwargs)
        # Stopped from the activity bar stops the step's job, not the loop: it is asked here.
        if steps.cancelled(job_id):
            event.set()
        if event.is_set():
            raise Stopped()
        return result

    def _ask_writer(self, steps, session: dict, event, asked: dict) -> dict:
        """The improve step: the writer's proposal for ``asked`` (target, prompt, seen, keep, rules)."""
        reference = (session.get("reference") or {}).get("items")
        return self._step(
            steps,
            steps.improve,
            session,
            event,
            "improving the prompt",
            **asked,
            reference=reference,
        )

    # ---- the recipe's steps (registered below) ------------------------------------

    def _guarded(self, session: dict, at: str, work: Callable[[], dict]) -> dict:
        """A step of a round: a stop ends the round without adding one, a failure says where."""
        try:
            return work()
        except Stopped:
            # A stop during the render lets it finish what it had; nothing after it runs.
            self._settle(session, step="awaiting" if session["rounds"] else "idle", pending=None)
            raise RecipeStopped() from None
        except Exception as error:
            self._fail(session, at, error, pending=None)
            self._settle(session)
            raise

    def step_render(self, ctx: StepContext, session_id: str, settings: dict, resume: bool) -> dict:
        session, stop = self._find(session_id), None
        stop = self._signal(session, ctx)
        left = ctx.rounds - ctx.round + 1
        self._update(session, auto=left if ctx.rounds > 1 else None, auto_left=left)
        pending = session.get("pending") if resume and ctx.round == 1 else None
        if pending is None:
            pending = {"settings": settings, "ids": None, "seen": [], "at": "render"}
        self._update(session, pending=pending, step=pending["at"], failure=None)

        def work() -> dict:
            steps, studio = self._work_with()
            if not session.get("question"):
                self._update(session, question=steps.question(studio))  # pyright: ignore[reportAttributeAccessIssue] -- RefineSteps, or a test's fake
            if pending["ids"] is None:
                self._render_round(steps, studio, session, stop, pending)
            return {"ids": session["pending"]["ids"]}

        return self._guarded(session, "render", work)

    def step_describe(self, ctx: StepContext, session_id: str) -> dict:
        session = self._find(session_id)
        stop = self._signal(session, ctx)

        def work() -> dict:
            pending = self._describe_round(
                self._steps, self._studio, session, stop, session["pending"]
            )
            return {"seen": pending["seen"]}

        return self._guarded(session, "describe", work)

    def step_improve(self, ctx: StepContext, session_id: str) -> dict:
        session = self._find(session_id)
        stop = self._signal(session, ctx)

        def work() -> dict:
            return self._improve_round(self._steps, session, stop, session["pending"])

        return self._guarded(session, "improve", work)

    def step_improve_again(self, ctx: StepContext, session_id: str, n: int, asked: dict) -> dict:
        session = self._find(session_id)
        self._improve_again(self._steps, session, self._signal(session, ctx), n, asked)
        return {}

    def _render_round(self, steps, studio, session, event, pending: dict) -> dict:
        """The round's renders, made and kept in the round in flight."""
        ids = self._render(steps, studio, session, event, pending["settings"])
        if not ids:
            raise Invalid("refine.render_empty", "the render made no images")
        pending = {**pending, "ids": ids, "at": "describe"}
        self._update(session, pending=pending)
        return pending

    def _describe_round(self, steps, studio, session, event, pending: dict) -> dict:
        """The picture to match (when it changed) and each render not described yet."""
        settings = pending["settings"]
        self._update(session, step="describe")
        picture = settings.get("picture")
        if picture:
            self._describe_reference(steps, studio, session, event, settings)
        else:
            self._update(session, reference=None, stored=None)
        seen = list(pending["seen"])
        for image_id in pending["ids"][len(seen) :]:
            render = {"kind": "render", "id": image_id}
            described = self._describe(steps, studio, session, event, settings, render, "a render")
            seen.append(described["items"])
            pending = {**pending, "seen": seen}
            self._update(session, pending=pending)
        return pending

    def _describe_reference(self, steps, studio, session, event, settings: dict) -> None:
        """The picture to match is described once, and again only if a different one is chosen."""
        picture = settings["picture"]
        key = picture_key(picture, settings.get("workflow") or None)
        if session.get("reference") and session["reference"]["key"] == key:
            return
        described = self._describe(
            steps, studio, session, event, settings, picture, "the picture to match"
        )
        stored = (
            {"file": described["reference"], "name": picture.get("name")}
            if described.get("reference")
            else None
        )
        self._update(session, reference={"key": key, "items": described["items"]}, stored=stored)

    def _describe(self, steps, studio, session, event, settings, picture, what: str) -> dict:
        return self._step(
            steps,
            steps.describe,
            session,
            event,
            f"describing {what}",
            studio=studio,
            picture=picture,
            question=session["question"],
            workflow=settings.get("workflow") or None,
        )

    def _improve_round(self, steps, session, event, pending: dict) -> dict:
        """The writer's proposal for what was seen, and the round it finishes: the next round's
        ``settings``, and whether the loop ``matches`` (they are not worth a round). With rounds left
        for it the loop goes from one round into the next in one write: a page that read it as
        awaiting in between would stop watching it, and a server stopped there would forget them."""
        settings = pending["settings"]
        pending = {**pending, "at": "improve"}
        self._update(session, step="improve", pending=pending)
        asked = {
            "target": settings.get("target", ""),
            "prompt": settings["prompt"],
            "seen": pending["seen"],
            "keep": settings.get("keep") or [],
            "rules": settings.get("rules") or "",
        }
        improved = self._ask_writer(steps, session, event, asked)
        with self._lock:
            round_ = {
                "n": session["made"] + 1,
                "prompt": settings["prompt"],
                "ids": pending["ids"],
                "seen": pending["seen"],
                "per": settings.get("per"),
                "seed": settings.get("seed"),
                "workflow": settings.get("workflow") or None,
                **proposal_of(improved),
            }
            following = {**settings, "prompt": round_["proposal"]}
            goes_on = worth_another_round(round_, session["rounds"])
            left = session["auto_left"] - 1
            state = {"step": "awaiting", "pending": None}
            if goes_on and left:
                pending = {"settings": following, "ids": None, "seen": [], "at": "render"}
                state = {"step": "render", "pending": pending, "auto_left": left}
            self._update(
                session,
                rounds=[*session["rounds"], round_],
                made=session["made"] + 1,
                job_id=None,
                phase=None,
                **state,
            )
        return {"settings": following, "matches": not goes_on}

    def _render(self, steps, studio, session, event, settings) -> list[str]:
        """Render with the project's render lock, waiting for a render already running."""
        while True:
            try:
                return self._step(
                    steps,
                    steps.render,
                    session,
                    event,
                    "rendering for refine",
                    studio=studio,
                    label=session["label"],
                    slot=session["slot"],
                    count=settings.get("per") or 2,
                    text=settings["prompt"],
                    seed=settings.get("seed"),
                )
            except RenderBusy:
                self._update(session, phase="waiting for the render queue")
                if event.wait(WAIT_S):
                    raise Stopped() from None
                time.sleep(0)


# ---- the refine recipe's steps -------------------------------------------------------


def _loops(ctx: StepContext) -> RefineLoops:
    """The loops a run's steps work on: the run's owner (the studio's refine loops)."""
    if not isinstance(ctx.owner, RefineLoops):
        raise RuntimeError("a refine step runs only in a refine loop's run")
    return ctx.owner


@step("refine.start", gives="refine settings")
def _refine_start(ctx: StepContext, args: dict) -> dict:
    return {"settings": args["settings"]}


@step("refine.render", gives="renders", takes={"settings": ("refine settings",)})
def _refine_render(ctx: StepContext, args: dict) -> dict:
    settings = (args.get("settings") or {})["settings"]
    return _loops(ctx).step_render(ctx, args["session"], settings, bool(args.get("resume")))


@step("refine.describe", gives="notes")
def _refine_describe(ctx: StepContext, args: dict) -> dict:
    return _loops(ctx).step_describe(ctx, args["session"])


@step("refine.improve", gives="refine settings")
def _refine_improve(ctx: StepContext, args: dict) -> dict:
    return _loops(ctx).step_improve(ctx, args["session"])


@step("refine.settle", gives="nothing")
def _refine_settle(ctx: StepContext, args: dict) -> dict:
    loops = _loops(ctx)
    loops._settle(loops._find(args["session"]))
    return {}


@step("refine.improve_again", gives="nothing")
def _refine_improve_again(ctx: StepContext, args: dict) -> dict:
    return _loops(ctx).step_improve_again(ctx, args["session"], args["n"], args["asked"])
