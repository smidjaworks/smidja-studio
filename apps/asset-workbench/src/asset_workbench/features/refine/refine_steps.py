"""The three steps of a refine round, as the routes do them (``make/flows.py``), for the refine
runner to call.

The runner (``refine_runner.py``) runs a loop on a thread of its own, for its own
project, so it cannot go through the routes (they act on the active project). These are the
same functions the routes call, given the project's studio and the app's services. Each
step's board job is opened under the id the runner hands it, which the page follows.
"""

from __future__ import annotations

from typing import cast

from sprite_workbench.web.errors import Invalid

from ...backdrops import default_of
from ...services.describe_service import chosen_pipeline
from ...web.deps import bind_lines
from ...web.wire import Upload
from ..make.flows import DescribeBody, describe_picture, improve_prompt, render_and_wait


def _named(picture: dict) -> dict:
    """The describe body's field that names this picture: a render, a library entry, a stored
    reference, or else the dropped file itself."""
    kind = picture.get("kind")
    if kind == "render":
        return {"render_id": picture.get("id")}
    if kind == "library":
        return {"library_id": picture.get("id")}
    if kind == "reference":
        return {"reference": picture.get("id")}
    name = picture.get("name") or "picture.png"
    return {"upload": Upload(name=name, data=picture.get("data") or "")}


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
        return self.state.describe.question()

    def render(
        self, job_id: str, *, studio, label: str, slot: int, count: int, text: str, seed: int | None
    ) -> list[str]:
        """Render ``text`` under its prompt's number, found again by its label: the page may have
        culled or applied since, and the number it had settles a tie.

        The render takes its turn in the project's line like any other, so a pause or a stop
        of the line holds or stops it too; a loop stopped while it waits takes it off the line.
        """
        listed = [prompt for prompt in studio.prompts.prompts if prompt["prompt"].strip()]
        slots = [index for index, prompt in enumerate(listed) if prompt["label"] == label]
        if slots:
            slot = slot if slot in slots else slots[0]
        bind_lines(self.state, studio)
        made = render_and_wait(
            studio,
            self.state.comfy,
            "prompts",
            {
                "indices": [slot],
                "count": count,
                "text": text,
                "seed": seed,
                "backdrop": default_of(self.state.settings.get()),
            },
            job_id,
            label=f"refine · {label}"[:80],
            gave_up=lambda: self.cancelled(job_id),
        )
        return cast("list[str]", made.get("run_image_ids") or [])

    def describe(
        self, job_id: str, *, studio, picture: dict, question: str, workflow: str | None
    ) -> dict:
        body = DescribeBody(
            **_named(picture),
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
            # The loop's own game's library, whichever game is open while it runs.
            self.state.gallery.pinned(studio.folder),
            self.state.settings,
            self.state.describe,
            self.state.progress,
            job_id,
            # In its turn on the render line: a loop stopped while it waits takes it off.
            gave_up=lambda: self.cancelled(job_id),
        )
        return {
            "items": [{"label": item["label"], "text": item["text"]} for item in result["items"]],
            "reference": result.get("reference"),
        }

    def improve(self, job_id: str, **kwargs) -> dict:
        return improve_prompt(self.state.llm, self.state.progress, job_id, **kwargs)
