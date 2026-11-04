"""The refine loops of one project, run on the server: render a prompt, have a vision model
describe what came out, have the writer propose a prompt closer to what is wanted, then wait
for the person (or, in auto-run, go round again).

The loop used to run in the page, which lost a round on a reload and had to stop every loop
when another project was opened (every route acts on the active project). Here a loop
belongs to its project's studio and runs on a thread of its own; the page only watches
(``GET /refine``) and asks (run, stop, resume, improve again).

Each step writes the loop to ``refine.json`` in the project's ``.asset-workbench/``, so a
server stopped mid-round loses nothing that was done: the loop opens as ``interrupted`` with
the step it reached and the renders already made, and **resume** carries on from there
without rendering again.

The steps themselves (render, describe, improve) are handed in as one object, so the
routes and this share them, and tests drive the loop with fakes.
"""

from __future__ import annotations

import copy
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path

from sprite_workbench.web.errors import Invalid
from workbench_audit import audited

from ...projectdir import project_file
from ...prompts_stage import clean_refine

BUSY = ("render", "describe", "improve")
MAX_AUTO = 5
MAX_SESSIONS = 200
# How often a render that has to wait for the project's render lock looks again.
WAIT_S = 0.5
# The same question as the "All details" preset, used if the presets cannot be read.
FALLBACK_QUESTION = (
    "Describe this image so that someone could recreate it with an image generator. "
    "Cover, as separate lines where they apply: subject, features, pose, style, palette and lighting."
)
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


def _pending_picture(session: dict) -> dict | None:
    """The picture to match of the round in flight, if it has one."""
    picture = ((session.get("pending") or {}).get("settings") or {}).get("picture")
    return picture if isinstance(picture, dict) else None


def _without_upload(session: dict) -> dict:
    """A copy of the loop without the bytes of a dropped picture to match."""
    copied = copy.deepcopy(session)
    picture = _pending_picture(copied)
    if picture is not None:
        picture.pop("data", None)
    return copied


class RefineLoops:
    """One project's refine loops, kept in refine.json beside its other state."""

    def __init__(self, folder: Path) -> None:
        self.file = project_file(Path(folder), "refine")
        self.path = self.file.path
        self._lock = threading.RLock()
        self._threads: dict[str, threading.Thread] = {}
        self._stop: dict[str, threading.Event] = {}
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
            self.sessions.append(kept)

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
        # The picture to match may come as a dropped file the first round; never echoed back.
        return _without_upload(session)

    def _find(self, session_id: str) -> dict:
        for session in self.sessions:
            if session["id"] == session_id:
                return session
        raise KeyError(session_id)

    def busy(self, session_id: str) -> bool:
        thread = self._threads.get(session_id)
        return bool(thread and thread.is_alive())

    # ---- writing ---------------------------------------------------------------

    def _save(self) -> None:
        # An uploaded picture's bytes are not worth keeping once it has been described (its
        # stored copy is under references/); a round resumed before that cannot describe it,
        # and says so.
        self.file.write([_without_upload(session) for session in self.sessions[-MAX_SESSIONS:]])

    def _update(self, session: dict, **change) -> None:
        with self._lock:
            session.update(change)
            session["version"] = session.get("version", 0) + 1
            self._save()

    def _fail(self, session: dict, step: str, error: Exception, **change) -> None:
        """End what was running as failed, saying at which step and why."""
        self._update(
            session,
            step="failed",
            failure={"step": step, "message": str(error)},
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
                raise Invalid("refine.loop_running", "that loop is running; stop it first")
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
                raise Invalid(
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
                raise Invalid("refine.already_running", "this loop is already running")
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
                raise Invalid("refine.loop_running", "this loop is running; stop it first")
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
            return self._public(session)

    def improve_again(
        self, steps, session_id: str, *, n: int, target: str, keep: list[str], rules: str
    ) -> dict:
        """Ask the writer again for round ``n``, with the keep list as it is now."""
        with self._lock:
            session = self._find(session_id)
            if self.busy(session_id):
                raise Invalid(
                    "refine.loop_running_wait", "this loop is running; wait for it or stop it"
                )
            round_ = next((r for r in session["rounds"] if r.get("n") == n), None)
            if round_ is None:
                raise Invalid("refine.no_round", "there is no round {n}", n=n)
            event = self._new_stop(session)
            asked = {
                "target": target,
                "prompt": round_["prompt"],
                "seen": round_["seen"],
                "keep": keep,
                "rules": rules,
            }

            def improve() -> None:
                self._improve_again(steps, session, event, n, asked)

            self._spawn(session, improve)
            return self._public(session)

    def _improve_again(
        self, steps, session: dict, event: threading.Event, n: int, asked: dict
    ) -> None:
        """Round ``n``'s proposal asked for again; a stop leaves the round as it was."""
        self._update(session, step="improve", failure=None, phase="asking the writer")
        try:
            improved = self._ask_writer(steps, session, event, asked)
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
        """Wait for the running loops to end (tests, and a server going down)."""
        for thread in list(self._threads.values()):
            thread.join(timeout)

    def _new_stop(self, session: dict) -> threading.Event:
        """The event a stop of this loop sets, replacing the last run's."""
        event = threading.Event()
        self._stop[session["id"]] = event
        return event

    def _spawn(self, session: dict, work: Callable[[], None]) -> None:
        """Run ``work`` on a thread of the loop's own, as its tab's (whatever tab the page moves to)."""

        def in_its_tab() -> None:
            with self.scope(session.get("tab", "1")):
                work()

        thread = threading.Thread(target=in_its_tab, name=f"refine-{session['id']}", daemon=True)
        self._threads[session["id"]] = thread
        thread.start()

    def _start(
        self, steps, studio, session: dict, settings: dict, rounds: int, *, resume: bool
    ) -> None:
        event = self._new_stop(session)

        def loop() -> None:
            self._loop(steps, studio, session, settings, rounds, event, resume)

        self._spawn(session, loop)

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
    def _step(self, steps, fn, session: dict, event: threading.Event, what: str, **kwargs):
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

    def _ask_writer(self, steps, session: dict, event: threading.Event, asked: dict) -> dict:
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

    def _loop(self, steps, studio, session, settings, rounds, event, resume) -> None:
        current = dict(settings)
        for left in range(rounds, 0, -1):
            self._update(session, auto=left if rounds > 1 else None, auto_left=left)
            history = list(session["rounds"])
            round_ = self._round(steps, studio, session, current, event, resume)
            resume = False
            if round_ is None or left == 1 or not worth_another_round(round_, history):
                break
            current = {**current, "prompt": round_["proposal"]}
        self._update(session, auto=None, auto_left=None, job_id=None, phase=None)

    def _round(self, steps, studio, session, settings, event, resume) -> dict | None:
        """One round with these words; the finished round, or None if it stopped or failed."""
        pending = session.get("pending") if resume else None
        if pending is None:
            pending = {"settings": settings, "ids": None, "seen": [], "at": "render"}
        at = pending["at"]
        self._update(session, pending=pending, step=at, failure=None)
        try:
            if not session.get("question"):
                self._update(session, question=steps.question(studio))
            if pending["ids"] is None:
                at = "render"
                pending = self._render_round(steps, studio, session, event, pending)
            at = "describe"
            pending = self._describe_round(steps, studio, session, event, pending)
            at = "improve"
            return self._improve_round(steps, session, event, pending)
        except Stopped:
            # A stop during the render lets it finish what it had; nothing after it runs.
            step = "awaiting" if session["rounds"] else "idle"
            self._update(session, step=step, pending=None, job_id=None, phase=None)
            return None
        except Exception as error:  # noqa: BLE001 -- any failure ends the round as failed
            self._fail(session, at, error, pending=None)
            return None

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
        """The writer's proposal for what was seen, and the round it finishes."""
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
            self._update(
                session,
                rounds=[*session["rounds"], round_],
                made=session["made"] + 1,
                step="awaiting",
                pending=None,
                job_id=None,
                phase=None,
            )
        return round_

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
