"""The three steps of a refine round, as the routes do them, for the refine runner to call.

The runner (``services/refine_runner.py``) runs a loop on a thread of its own, for its own
project, so it cannot go through the routes (they act on the active project). These are the
same functions the routes call, given the project's studio and the app's services. Each
step's board job is opened under the id the runner hands it, which the page follows.
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ..services.describe_service import chosen_pipeline
from ..services.refine_runner import FALLBACK_QUESTION
from .deps import bind_renders
from .routes.describe import DescribeBody, describe_picture
from .routes.generate import render_and_wait
from .routes.prompts import improve_prompt
from .wire import Upload


class RefineSteps:
    def __init__(self, state) -> None:
        # The app's state: its services are read when a step runs, so a test that swaps one
        # (a fake ComfyUI, a fake writer) is used.
        self.state = state

    def cancelled(self, job_id: str) -> bool:
        return self.state.progress.was_cancelled(job_id)

    def question(self, studio) -> str:
        """The question every picture is asked: the "All details" preset."""
        if chosen_pipeline(self.state.comfy, self.state.settings, studio, None) is None:
            raise Invalid(
                "describe.no_pipeline_set",
                "no describe pipeline is set up; add one in settings, or use the bundled starter",
            )
        preset = next((p for p in self.state.describe.presets() if p["id"] == "all"), None)
        return preset["text"] if preset else FALLBACK_QUESTION

    def render(
        self, job_id: str, *, studio, label: str, slot: int, count: int, text: str, seed: int | None
    ) -> list[str]:
        """Render ``text`` under its prompt's number, found again by its label: the page may have
        culled or applied since, and the number it had settles a tie.

        The render takes its turn in the project's line like any other, so a pause or a stop
        of the line holds or stops it too; a loop stopped while it waits takes it off the line.
        """
        listed = [p for p in studio.prompts.prompts if p["prompt"].strip()]
        at = [i for i, p in enumerate(listed) if p["label"] == label]
        if at:
            slot = slot if slot in at else at[0]
        bind_renders(self.state, studio)
        made = render_and_wait(
            studio,
            self.state.comfy,
            "prompts",
            {"indices": [slot], "count": count, "text": text, "seed": seed},
            job_id,
            label=f"refine · {label}"[:80],
            gave_up=lambda: self.cancelled(job_id),
        )
        return made.get("run_image_ids") or []

    def describe(
        self, job_id: str, *, studio, picture: dict, question: str, workflow: str | None
    ) -> dict:
        kind = picture.get("kind")
        named = (
            {"render_id": picture.get("id")}
            if kind == "render"
            else {"library_id": picture.get("id")}
            if kind == "library"
            else {"reference": picture.get("id")}
            if kind == "reference"
            else {
                "upload": Upload(
                    name=picture.get("name") or "picture.png", data=picture.get("data") or ""
                )
            }
        )
        body = DescribeBody(
            **named,
            question=question,
            shape="labelled",
            detail="normal",
            temperature=0.2,
            workflow=workflow,
        )
        result = describe_picture(
            body,
            studio,
            self.state.comfy,
            self.state.gallery,
            self.state.settings,
            self.state.describe,
            self.state.progress,
            job_id,
        )
        return {
            "items": [{"label": i["label"], "text": i["text"]} for i in result["items"]],
            "reference": result.get("reference"),
        }

    def improve(self, job_id: str, **kwargs) -> dict:
        return improve_prompt(self.state.llm, self.state.progress, job_id, **kwargs)
