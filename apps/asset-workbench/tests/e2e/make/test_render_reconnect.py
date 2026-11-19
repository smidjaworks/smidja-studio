"""A render whose connection to ComfyUI drops: it waits for ComfyUI (the jobs bar says so) and goes
on when ComfyUI answers again; one ComfyUI forgot meanwhile fails with its code; and one a restart
of the workbench cut off waits on the prompt it was queued as, instead of rendering it twice."""

from __future__ import annotations

import json
import threading

from conftest import FakeComfyClient, get_json, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually, open_assets, open_jobs

QUEUE = {"kind": "queue", "body": {"workflow": "flux.json", "images_per_prompt": 1}}
MADE = {
    "outputs": {"9": {"images": [{"filename": "ComfyUI_1.png", "subfolder": "", "type": "output"}]}}
}


def _images(workbench) -> int:
    return len(get_json(workbench.base, "/generate/images.json")["images"])


def _line(workbench) -> dict:
    return get_json(workbench.base, "/renders")


def _progress(workbench) -> dict:
    return _line(workbench)["progress"] or {}


class _Drops(FakeComfyClient):
    """Loses ComfyUI while it renders its first image, until ``back`` is set."""

    def __init__(self, away: threading.Event, back: threading.Event) -> None:
        super().__init__()
        self.away, self.back = away, back

    def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
        if self.queued == 1 and on_reach is not None:
            on_reach(False)
            self.away.set()
            self.back.wait(20)
            on_reach(True)
        return super().await_prompt(prompt_id, on_progress, on_node)


def test_a_render_that_loses_comfyui_waits_for_it_and_goes_on(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    away, back = threading.Event(), threading.Event()
    workbench.fakes.comfy = lambda: _Drops(away, back)
    page.goto(f"{workbench.base}/")

    post_json(workbench.base, "/renders", QUEUE)
    assert away.wait(10)

    eventually(lambda: _progress(workbench).get("waiting_for_comfy") is True)
    bar = open_jobs(page)
    expect(bar).to_contain_text("waits for ComfyUI")
    back.set()

    eventually(lambda: _images(workbench) == 8, seconds=30)
    expect(bar).not_to_contain_text("waits for ComfyUI")
    # The eighth image is held before the line marks its render done: wait for that too.
    eventually(lambda: _line(workbench)["entries"][-1]["state"] == "done")


class _Forgets(FakeComfyClient):
    """ComfyUI restarted while the first image waited: it no longer knows the prompt."""

    def __init__(self, reached: threading.Event, release: threading.Event) -> None:
        super().__init__()
        self.reached, self.release = reached, release

    def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
        from comfy_batch import Gone

        self.reached.set()
        self.release.wait(20)
        raise Gone(
            f"{prompt_id} is no longer in ComfyUI's queue: it was removed there, or ComfyUI restarted"
        )


def test_a_render_comfyui_forgot_fails_with_its_code_and_is_said_so(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    reached, release = threading.Event(), threading.Event()
    workbench.fakes.comfy = lambda: _Forgets(reached, release)
    # Away from generate, whose own panel would say it: the jobs bar keeps the failed render.
    open_assets(page, workbench)

    post_json(workbench.base, "/renders", QUEUE)
    assert reached.wait(10)
    bar = open_jobs(page)
    expect(bar.locator(".jstrip").first).to_be_visible()
    release.set()

    eventually(lambda: _line(workbench)["entries"][-1]["state"] == "failed")
    entry = _line(workbench)["entries"][-1]
    assert entry["failure"]["code"] == "comfy.prompt_gone"
    assert entry["error"].startswith("job-1 is no longer in ComfyUI's queue")
    # Not stuck: the line is free for the next render.
    assert _line(workbench)["running"] is None
    expect(bar).to_contain_text("ComfyUI no longer knows this render")


# ---- after a restart of the workbench ---------------------------------------------------


def _cut_off_with_its_prompt(project) -> None:
    """A render the workbench stopped under while ComfyUI was on its image ``job-7``."""
    entry = {
        "id": "rq-cut",
        "kind": "queue",
        "body": {"workflow": "flux.json"},
        "label": "rendering",
        "state": "running",
        "asked_at": None,
        "started_at": "2026-11-18T10:00:00+00:00",
        "ended_at": None,
        "result": None,
        "error": None,
        "resumed": False,
        "plan": {
            "workflow": "flux.json",
            "size": None,
            "node_map": None,
            "overrides": None,
            "sources": None,
        },
        "items": [
            {
                "prompt_index": 0,
                "image_index": 0,
                "seed": 2,
                "prompt": "a hare",
                "status": "running",
                "image_id": None,
                "prompt_id": "job-7",
            }
        ],
    }
    folder = project / ".asset-workbench"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "render_queue.json").write_text(json.dumps([entry]), encoding="utf-8")


def test_a_render_a_restart_cut_off_waits_on_its_earlier_prompt_instead_of_queueing_it_again(
    bare_workbench,
):
    _cut_off_with_its_prompt(bare_workbench.project)
    queued: list[dict] = []
    awaited: list[str] = []

    class Remembers(FakeComfyClient):
        def has_prompt(self, prompt_id):
            return prompt_id == "job-7"

        def queue(self, graph):
            queued.append(graph)
            return super().queue(graph)

        def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
            awaited.append(prompt_id)
            return MADE

    bare_workbench.fakes.comfy = Remembers
    added = post_json(bare_workbench.base, "/projects/add", {"path": str(bare_workbench.project)})
    post_json(bare_workbench.base, "/projects/open", {"id": added[1]["id"]})
    seed_prompts(bare_workbench)
    choose_pipeline(bare_workbench)
    assert _line(bare_workbench)["entries"][0]["state"] == "interrupted"

    post_json(bare_workbench.base, "/renders/resume", {})

    eventually(lambda: _images(bare_workbench) == 1, seconds=30)
    assert awaited == ["job-7"]
    assert queued == []
