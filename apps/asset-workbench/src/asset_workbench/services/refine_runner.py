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
from contextlib import nullcontext
from pathlib import Path

from sprite_workbench.web.errors import Invalid
from workbench_audit import audited

from ..projectdir import project_file
from ..prompts_stage import clean_refine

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


def _session_from(record: dict | None, label: str, slot: int) -> dict:
    """A new loop, starting from what the row kept (``clean_refine``'s shape), if anything."""
    kept = clean_refine(record) if record else None
    rounds = [{**r, "n": i + 1} for i, r in enumerate(kept["rounds"])] if kept else []
    picture = kept["picture"] if kept else None
    workflow = kept["workflow"] if kept else None
    return {
        "id": "rf-" + uuid.uuid4().hex[:12],
        "label": label,
        "slot": slot,
        "form": {
            "target": kept["target"] if kept else "",
            "keep": kept["keep"] if kept else [],
            "per": kept["per"] if kept else 2,
            "same_seed": kept["same_seed"] if kept else True,
            "seed": kept["seed"] if kept else None,
            "workflow": workflow or "",
            "picture": picture,
        },
        "rounds": rounds,
        "step": "awaiting" if rounds else "idle",
        "failure": None,
        "auto": None,
        "job_id": None,
        "phase": None,
        "reference": (
            {
                "key": f"reference:{picture['file'].split('/')[-1]}|{workflow or ''}",
                "items": kept["picture_items"],
            }
            if picture
            else None
        ),
        "stored": picture,
        "question": None,
        "made": len(rounds),
        "pending": None,
        "version": 0,
    }


def _pending_picture(s: dict) -> dict | None:
    """The picture to match of the round in flight, if it has one."""
    picture = ((s.get("pending") or {}).get("settings") or {}).get("picture")
    return picture if isinstance(picture, dict) else None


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
            return [self._public(s) for s in self._here()]

    def _here(self) -> list[dict]:
        # A loop from before tabs belongs to the first tab.
        tab = self.tab_of()
        return [s for s in self.sessions if s.get("tab", "1") == tab]

    def get(self, session_id: str) -> dict:
        with self._lock:
            return self._public(self._find(session_id))

    @staticmethod
    def _public(s: dict) -> dict:
        out = copy.deepcopy(s)
        # The picture to match may come as a dropped file the first round; never echoed back.
        picture = _pending_picture(out)
        if picture is not None:
            picture.pop("data", None)
        return out

    def _find(self, session_id: str) -> dict:
        for s in self.sessions:
            if s["id"] == session_id:
                return s
        raise KeyError(session_id)

    def busy(self, session_id: str) -> bool:
        thread = self._threads.get(session_id)
        return bool(thread and thread.is_alive())

    # ---- writing ---------------------------------------------------------------

    def _save(self) -> None:
        kept = []
        for s in self.sessions[-MAX_SESSIONS:]:
            stored = copy.deepcopy(s)
            # An uploaded picture's bytes are not worth keeping once it has been described
            # (its stored copy is under references/); a round resumed before that cannot
            # describe it, and says so.
            picture = _pending_picture(stored)
            if picture is not None:
                picture.pop("data", None)
            kept.append(stored)
        self.file.write(kept)

    def _update(self, s: dict, **change) -> None:
        with self._lock:
            s.update(change)
            s["version"] = s.get("version", 0) + 1
            self._save()

    def ensure(self, label: str, slot: int, record: dict | None) -> dict:
        """The loop for a prompt: the one already here (by label, the slot settling a tie), else a new one."""
        with self._lock:
            same = [s for s in self._here() if s["label"] == label]
            found = next((s for s in same if s["slot"] == slot), same[0] if same else None)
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
            self.sessions = [s for s in self.sessions if s["id"] != session_id]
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
            s = self.ensure(label, slot, record)
            if self.busy(s["id"]):
                raise Invalid(
                    "refine.prompt_busy", "this prompt is already being refined; stop it first"
                )
            s["slot"] = slot
            self._update(
                s,
                form=form,
                failure=None,
                step="render",
                pending=None,
                auto=rounds if rounds > 1 else None,
            )
            self._start(steps, studio, s, settings, rounds, resume=False)
            return self._public(s)

    def resume(self, steps, studio, session_id: str) -> dict:
        """Carry on an interrupted round from the step it reached."""
        with self._lock:
            s = self._find(session_id)
            if self.busy(session_id):
                raise Invalid("refine.already_running", "this loop is already running")
            if s["step"] != "interrupted" or not s.get("pending"):
                raise Invalid("refine.nothing_to_resume", "there is no interrupted round to resume")
            self._update(s, step=s["pending"].get("at") or "render", failure=None)
            self._start(
                steps,
                studio,
                s,
                s["pending"]["settings"],
                max(1, s.get("auto_left") or 1),
                resume=True,
            )
            return self._public(s)

    def discard(self, session_id: str) -> dict:
        """Give up an interrupted round; the rounds before it stay."""
        with self._lock:
            s = self._find(session_id)
            if self.busy(session_id):
                raise Invalid("refine.loop_running", "this loop is running; stop it first")
            self._update(s, pending=None, step="awaiting" if s["rounds"] else "idle", failure=None)
            return self._public(s)

    def stop(self, session_id: str, board=None) -> dict:
        with self._lock:
            s = self._find(session_id)
            event = self._stop.get(session_id)
            if event is not None:
                event.set()
            if board is not None and s.get("job_id"):
                board.cancel(s["job_id"])
            return self._public(s)

    def improve_again(
        self, steps, session_id: str, *, n: int, target: str, keep: list[str], rules: str
    ) -> dict:
        """Ask the writer again for round ``n``, with the keep list as it is now."""
        with self._lock:
            s = self._find(session_id)
            if self.busy(session_id):
                raise Invalid(
                    "refine.loop_running_wait", "this loop is running; wait for it or stop it"
                )
            round_ = next((r for r in s["rounds"] if r.get("n") == n), None)
            if round_ is None:
                raise Invalid("refine.no_round", "there is no round {n}", n=n)
            event = threading.Event()
            self._stop[s["id"]] = event

            def work() -> None:
                with self.scope(s.get("tab", "1")):
                    improve()

            def improve() -> None:
                self._update(s, step="improve", failure=None, phase="asking the writer")
                try:
                    improved = self._step(
                        steps,
                        steps.improve,
                        s,
                        event,
                        "improving the prompt",
                        target=target,
                        prompt=round_["prompt"],
                        seen=round_["seen"],
                        keep=keep,
                        rules=rules,
                        reference=(s.get("reference") or {}).get("items"),
                    )
                    with self._lock:
                        rounds = [
                            {
                                **r,
                                "proposal": improved["prompt"],
                                "reason": improved["reason"],
                                "lines": improved["lines"],
                                "unchanged": improved["unchanged"],
                                "note": improved["note"],
                            }
                            if r.get("n") == n
                            else r
                            for r in s["rounds"]
                        ]
                        self._update(s, rounds=rounds, step="awaiting", phase=None, job_id=None)
                except Stopped:
                    self._update(s, step="awaiting", phase=None, job_id=None)
                except Exception as e:  # noqa: BLE001 -- what the writer said goes to the person, as the page showed it
                    self._update(
                        s,
                        step="failed",
                        failure={"step": "improve", "message": str(e)},
                        phase=None,
                        job_id=None,
                    )

            thread = threading.Thread(target=work, name=f"refine-{s['id']}", daemon=True)
            self._threads[s["id"]] = thread
            thread.start()
            return self._public(s)

    def close(self, board=None) -> None:
        """The project is closing: every running loop is asked to stop."""
        with self._lock:
            for s in self.sessions:
                if self.busy(s["id"]):
                    self.stop(s["id"], board)

    def join(self, timeout: float = 5.0) -> None:
        """Wait for the running loops to end (tests, and a server going down)."""
        for thread in list(self._threads.values()):
            thread.join(timeout)

    def _start(self, steps, studio, s: dict, settings: dict, rounds: int, *, resume: bool) -> None:
        event = threading.Event()
        self._stop[s["id"]] = event

        def loop() -> None:
            # The loop reads and renders its own tab's prompts, whatever tab the page moves to.
            with self.scope(s.get("tab", "1")):
                self._loop(steps, studio, s, settings, rounds, event, resume)

        thread = threading.Thread(target=loop, name=f"refine-{s['id']}", daemon=True)
        self._threads[s["id"]] = thread
        thread.start()

    # A step's board job is opened under an id the page can follow, and closed when it ends.
    # Each step is audited as part of its loop's job; a stop (or a busy render line) is not an error.
    @audited(
        "job",
        "refine step",
        target=lambda self, steps, fn, s, event, what, **_: what,
        scope=lambda self, steps, fn, s, *_, **kw: {
            "job_id": s["id"],
            "project": str(kw["studio"].folder) if kw.get("studio") else None,
        },
        stops=(Stopped, RenderBusy),
    )
    def _step(self, steps, fn, s: dict, event: threading.Event, what: str, **kwargs):
        if event.is_set():
            raise Stopped()
        job_id = f"{s['id']}-{uuid.uuid4().hex[:8]}"
        self._update(s, job_id=job_id, phase=what)
        result = fn(job_id, **kwargs)
        # Stopped from the activity bar stops the step's job, not the loop: it is asked here.
        if steps.cancelled(job_id):
            event.set()
        if event.is_set():
            raise Stopped()
        return result

    def _loop(self, steps, studio, s, settings, rounds, event, resume) -> None:
        current = dict(settings)
        for left in range(rounds, 0, -1):
            self._update(s, auto=left if rounds > 1 else None, auto_left=left)
            history = list(s["rounds"])
            round_ = self._round(steps, studio, s, current, event, resume)
            resume = False
            if round_ is None or left == 1 or not worth_another_round(round_, history):
                break
            current = {**current, "prompt": round_["proposal"]}
        self._update(s, auto=None, auto_left=None, job_id=None, phase=None)

    def _round(self, steps, studio, s, settings, event, resume) -> dict | None:
        """One round with these words; the finished round, or None if it stopped or failed."""
        pending = s.get("pending") if resume else None
        if pending is None:
            pending = {"settings": settings, "ids": None, "seen": [], "at": "render"}
        at = pending["at"]
        self._update(s, pending=pending, step=at, failure=None)
        workflow = settings.get("workflow") or None
        picture = settings.get("picture")
        try:
            if not s.get("question"):
                self._update(s, question=steps.question(studio))

            if pending["ids"] is None:
                at = "render"
                ids = self._render(steps, studio, s, event, settings)
                if not ids:
                    raise Invalid("refine.render_empty", "the render made no images")
                pending = {**pending, "ids": ids, "at": "describe"}
                self._update(s, pending=pending)

            at = "describe"
            self._update(s, step="describe")
            # The picture to match is described once, and again only if a different one is chosen.
            if picture and (
                not s.get("reference") or s["reference"]["key"] != picture_key(picture, workflow)
            ):
                described = self._step(
                    steps,
                    steps.describe,
                    s,
                    event,
                    "describing the picture to match",
                    studio=studio,
                    picture=picture,
                    question=s["question"],
                    workflow=workflow,
                )
                stored = (
                    {"file": described["reference"], "name": picture.get("name")}
                    if described.get("reference")
                    else None
                )
                self._update(
                    s,
                    reference={"key": picture_key(picture, workflow), "items": described["items"]},
                    stored=stored,
                )
            if not picture:
                self._update(s, reference=None, stored=None)
            seen = list(pending["seen"])
            for image_id in pending["ids"][len(seen) :]:
                described = self._step(
                    steps,
                    steps.describe,
                    s,
                    event,
                    "describing a render",
                    studio=studio,
                    picture={"kind": "render", "id": image_id},
                    question=s["question"],
                    workflow=workflow,
                )
                seen.append(described["items"])
                pending = {**pending, "seen": seen}
                self._update(s, pending=pending)

            at = "improve"
            pending = {**pending, "at": "improve"}
            self._update(s, step="improve", pending=pending)
            improved = self._step(
                steps,
                steps.improve,
                s,
                event,
                "improving the prompt",
                target=settings.get("target", ""),
                prompt=settings["prompt"],
                seen=seen,
                keep=settings.get("keep") or [],
                rules=settings.get("rules") or "",
                reference=(s.get("reference") or {}).get("items"),
            )
            with self._lock:
                round_ = {
                    "n": s["made"] + 1,
                    "prompt": settings["prompt"],
                    "ids": pending["ids"],
                    "seen": seen,
                    "per": settings.get("per"),
                    "seed": settings.get("seed"),
                    "workflow": workflow,
                    "proposal": improved["prompt"],
                    "reason": improved["reason"],
                    "lines": improved["lines"],
                    "unchanged": improved["unchanged"],
                    "note": improved["note"],
                }
                self._update(
                    s,
                    rounds=[*s["rounds"], round_],
                    made=s["made"] + 1,
                    step="awaiting",
                    pending=None,
                    job_id=None,
                    phase=None,
                )
            return round_
        except Stopped:
            # A stop during the render lets it finish what it had; nothing after it runs.
            self._update(
                s, step="awaiting" if s["rounds"] else "idle", pending=None, job_id=None, phase=None
            )
            return None
        except Exception as e:  # noqa: BLE001 -- any failure ends the round as failed
            self._update(
                s,
                step="failed",
                failure={"step": at, "message": str(e)},
                pending=None,
                job_id=None,
                phase=None,
            )
            return None

    def _render(self, steps, studio, s, event, settings) -> list[str]:
        """Render with the project's render lock, waiting for a render already running."""
        while True:
            try:
                return self._step(
                    steps,
                    steps.render,
                    s,
                    event,
                    "rendering for refine",
                    studio=studio,
                    label=s["label"],
                    slot=s["slot"],
                    count=settings.get("per") or 2,
                    text=settings["prompt"],
                    seed=settings.get("seed"),
                )
            except RenderBusy:
                self._update(s, phase="waiting for the render queue")
                if event.wait(WAIT_S):
                    raise Stopped() from None
                time.sleep(0)
