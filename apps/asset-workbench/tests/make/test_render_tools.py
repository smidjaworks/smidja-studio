"""The render tools a model may call (agent tools, group ``renders``): ``queue_render`` puts an
again or an edit on the render line as the assets place does and answers at once; ``list_renders``
reads the line back. The bodies are the make area's (``render_asks.py``), handed to the core's
tools as the caller's part ``renders``."""

from __future__ import annotations

import time

import pytest
from conftest import FakeComfyClient, capture_comfy, get_json, post_json, refused, render

from asset_workbench.agent_tools import Caller
from asset_workbench.features.core.board_tools import PART, RENDERS, TOOLS, Scratch, caller_on
from asset_workbench.features.core.board_tools.renders import _progress
from asset_workbench.features.make.render_asks import RenderAsks
from asset_workbench.preferences import check
from make.test_comfy_health import Down
from make.test_h3_pipeline import _h3
from make.test_source_images import _edit_pipeline, _img2img


def _tool(workbench, name, args):
    return post_json(workbench.base, f"/agent/tools/{name}", args)


def _ended(workbench, job_id):
    """The line's entry for ``job_id`` once it is no longer waiting or running."""
    for _ in range(200):
        entries = get_json(workbench.base, "/renders")["entries"]
        entry = next(e for e in entries if e["id"] == job_id)
        if entry["state"] not in ("waiting", "running"):
            return entry
        time.sleep(0.05)
    raise AssertionError(f"{job_id} never ended")


def _entry(workbench, job_id):
    return next(e for e in get_json(workbench.base, "/renders")["entries"] if e["id"] == job_id)


# ---- the arguments, checked before anything is asked --------------------------------------------


class _Line:
    """A render line of one job waiting behind one running; or, paused for ``reason``, behind one
    a restart cut off."""

    def __init__(self, reason=None):
        self.reason = reason

    def state(self):
        first = {"id": "rq-a", "state": "interrupted" if self.reason else "running"}
        line = {"paused": bool(self.reason), "reason": self.reason}
        return {**line, "entries": [first, {"id": "rq-b", "state": "waiting"}]}


class _Live:
    client = "test"

    def __init__(self, reason=None):
        self.studio = self
        self.renders = _Line(reason)


class _Asker:
    """What queue_render hands its asks to; answers the job ``rq-b``."""

    def __init__(self):
        self.asked = []

    def again(self, **asked):
        self.asked.append(("again", asked))
        return {
            "id": "rq-b",
            "label": "again: fox",
            "state": "waiting",
            "body": {"workflow": "global:flux.json"},
        }

    def edit(self, **asked):
        self.asked.append(("edit", asked))
        body = {"workflow": "project:img2img.json", "seeds": 4}
        return {"id": "rq-b", "label": "edit: fox", "state": "waiting", "body": body}


def _caller(asker, reason=None):
    return caller_on(_Live(reason), renders=asker)  # pyright: ignore[reportArgumentType] -- a fake live


def test_an_again_hands_its_words_on_and_answers_the_job_and_what_is_ahead():
    asker = _Asker()

    answer = TOOLS.call(
        "queue_render",
        {"way": "again", "render_id": "r1", "prompt": "a red fox", "seed": 7},
        _caller(asker),
    )

    assert asker.asked == [
        (
            "again",
            {"render": "r1", "library": None, "prompt": "a red fox", "seed": 7, "host": None},
        )
    ]
    assert answer.result == {
        "job_id": "rq-b",
        "way": "again",
        "label": "again: fox",
        "state": "waiting",
        "ahead": 1,
        "paused": False,
        "images": 1,
        "pipeline": "global:flux.json",
    }
    assert answer.text.startswith(
        "queued again job rq-b (again: fox): 1 image with global:flux.json"
    )
    assert "paused" not in answer.text


@pytest.mark.parametrize(
    ("reason", "why"),
    [
        ("restarted", "the app restarted with work left"),
        ("asked", "the person paused it"),
        ("comfy", "ComfyUI stopped answering"),
    ],
)
def test_a_job_queued_on_a_paused_line_says_it_waits_for_the_person(reason, why):
    args = {"way": "again", "render_id": "r1"}
    answer = TOOLS.call("queue_render", args, _caller(_Asker(), reason))

    said = answer.result
    # The job a restart cut off goes first once the line is resumed: it is ahead.
    assert (said["paused"], said["reason"], said["ahead"]) == (True, reason, 1)
    assert f"the line is paused ({why}), so nothing starts, this included" in answer.text


def test_a_prompt_of_only_spaces_is_refused_not_dropped():
    asker = _Asker()
    args = {"way": "again", "render_id": "r1", "prompt": " \n\t"}
    refused("render.prompt_blank", TOOLS.call, "queue_render", args, _caller(asker))
    assert asker.asked == []


def test_progress_counts_what_a_resumed_job_made_before_the_restart():
    entry = {
        "state": "running",
        "body": {"made": ["r1", "r2"]},
        "items": [{"status": "done"}, {"status": "waiting"}],
    }
    assert _progress(entry) == {"done": 3, "total": 4}
    assert _progress({**entry, "body": {}}) == {"done": 1, "total": 2}


def test_an_edit_hands_its_instruction_pipeline_and_seeds_on():
    asker = _Asker()
    args = {"way": "edit", "library_id": "7", "instruction": "seen from behind", "seeds": 2}

    answer = TOOLS.call("queue_render", args, _caller(asker))

    assert asker.asked == [
        (
            "edit",
            {
                "render": None,
                "library": "7",
                "instruction": "seen from behind",
                "pipeline": None,
                "seeds": 2,
                "seed": None,
                "backdrop": None,
                "slots": None,
                "canvas": None,
                "seconds": None,
                "host": None,
            },
        )
    ]
    assert answer.result["images"] == 4 and answer.result["way"] == "edit"


@pytest.mark.parametrize(
    ("args", "arg", "way"),
    [
        ({"way": "again", "render_id": "r1", "instruction": "red"}, "instruction", "edit"),
        ({"way": "again", "render_id": "r1", "seeds": 2}, "seeds", "edit"),
        ({"way": "again", "render_id": "r1", "slots": {"21": "r2"}}, "slots", "edit"),
        ({"way": "again", "render_id": "r1", "canvas": {"w": 9, "h": 9}}, "canvas", "edit"),
        ({"way": "again", "render_id": "r1", "seconds": 2}, "seconds", "edit"),
        (
            {"way": "edit", "render_id": "r1", "instruction": "red", "prompt": "a fox"},
            "prompt",
            "again",
        ),
    ],
)
def test_an_argument_of_the_other_way_is_refused(args, arg, way):
    asker = _Asker()
    said = refused("render.arg_not_for_way", TOOLS.call, "queue_render", args, _caller(asker))
    assert said.params == {"arg": arg, "way": way} and asker.asked == []


def test_an_edit_with_no_instruction_is_refused():
    asker = _Asker()
    args = {"way": "edit", "render_id": "r1", "instruction": "  "}
    refused("render.instruction_needed", TOOLS.call, "queue_render", args, _caller(asker))
    assert asker.asked == []


def test_a_proposed_turn_queues_no_render_and_a_caller_without_the_line_is_not_offered_it():
    asker = _Asker()
    proposed = caller_on(Scratch(_Live()), renders=asker)  # pyright: ignore[reportArgumentType] -- a fake live
    args = {"way": "again", "render_id": "r1"}
    refused("render.ask_first", TOOLS.call, "queue_render", args, proposed)
    assert asker.asked == []
    refused("agent.no_part", TOOLS.call, "queue_render", args, caller_on(_Live()))  # pyright: ignore[reportArgumentType] -- a fake live
    offered = {t["name"] for t in TOOLS.tools(Caller("agent", {PART: None}))}
    assert "list_renders" in offered and "queue_render" not in offered
    offered = {t["name"] for t in TOOLS.tools(Caller("agent", {PART: None, RENDERS: None}))}
    assert "queue_render" in offered


# ---- over HTTP, on a real workbench ------------------------------------------------------------


def test_the_render_tools_are_offered_to_an_agent_in_their_group(workbench):
    listed = {t["name"]: t for t in get_json(workbench.base, "/agent/tools")["tools"]}
    assert listed["queue_render"]["groups"] == ["renders"]
    assert listed["list_renders"]["groups"] == ["renders", "voices"]
    assert "renders" in listed["list_pictures"]["groups"]
    assert listed["queue_render"]["inputSchema"]["required"] == ["way"]


def test_again_puts_a_render_in_line_with_other_words_and_list_renders_follows_it(workbench):
    first = render(workbench, count=1)[0]

    status, answer = _tool(
        workbench,
        "queue_render",
        {"way": "again", "render_id": first["id"], "prompt": "a red deer", "seed": 4242},
    )

    assert status == 200, answer
    queued = answer["result"]
    assert queued["way"] == "again" and queued["images"] == 1
    assert queued["label"].startswith("again: ")
    assert queued["pipeline"] == first["params"]["made_with"]["workflow"]
    entry = _entry(workbench, queued["job_id"])
    assert entry["again"]["words"] == "a red deer" and entry["again"]["render"] == first["id"]
    ended = _ended(workbench, queued["job_id"])
    assert ended["state"] == "done", ended
    (made,) = ended["result"]["run_image_ids"]
    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert (images[made]["prompt"], images[made]["seed"]) == ("a red deer", 4242)

    status, listed = _tool(workbench, "list_renders", {})

    assert status == 200, listed
    job = listed["result"]["jobs"][0]  # the newest first
    assert job["id"] == queued["job_id"] and job["state"] == "done"
    assert job["made"] == [{"render_id": made}] and job["words"] == "a red deer"
    assert listed["result"]["paused"] is False and listed["result"]["more"] is False
    assert f"{queued['job_id']}: " in listed["text"] and f"made {made}" in listed["text"]


def test_again_draws_a_seed_when_none_is_given(workbench):
    first = render(workbench, count=1)[0]
    status, answer = _tool(workbench, "queue_render", {"way": "again", "render_id": first["id"]})
    assert status == 200, answer
    body = _entry(workbench, answer["result"]["job_id"])["body"]
    assert isinstance(body["items"][0]["seed"], int)


def test_list_renders_narrows_by_state_pages_and_names_what_was_kept(workbench):
    first = render(workbench, count=1)[0]
    keep = {"ids": [first["id"]], "state": "kept"}
    assert post_json(workbench.base, "/assets/state", keep)[0] == 200
    kept_id = get_json(workbench.base, "/library.json")["entries"][0]["id"]

    status, listed = _tool(workbench, "list_renders", {"state": "done", "limit": 1})

    assert status == 200, listed
    result = listed["result"]
    assert result["total"] >= 1 and len(result["jobs"]) == 1
    assert all(job["state"] == "done" for job in result["jobs"])
    found = [m for job in result["jobs"] for m in job["made"] if m["render_id"] == first["id"]]
    assert found == [{"render_id": first["id"], "library_id": kept_id}]
    status, failed = _tool(workbench, "list_renders", {"state": "failed"})
    assert failed["result"]["jobs"] == [] and failed["text"] == "nothing on the render line"


def test_edit_puts_the_page_s_edit_in_line_with_the_pipeline_that_edits(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = _img2img(workbench, tmp_path)

    status, answer = _tool(
        workbench,
        "queue_render",
        {"way": "edit", "render_id": first["id"], "instruction": "seen from behind"},
    )

    assert status == 200, answer
    queued = answer["result"]
    assert (queued["way"], queued["pipeline"], queued["images"]) == ("edit", ref, 4)
    body = _entry(workbench, queued["job_id"])["body"]
    assert body["images"] == [first["id"]] and body["instruction"] == "seen from behind"
    assert (body["seeds"], body["tags"], body["size"], body["slots"]) == (
        4,
        ["edited"],
        "source",
        {},
    )
    assert body["seed"] == first["seed"]  # the picture's own, as the edit dialog starts
    ended = _ended(workbench, queued["job_id"])
    assert ended["state"] == "done", ended
    assert len(ended["result"]["run_image_ids"]) == 4


def test_edit_takes_a_pipeline_by_name_seeds_and_a_seed_and_a_kept_picture(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = _img2img(workbench, tmp_path)
    keep = {"ids": [first["id"]], "state": "kept"}
    assert post_json(workbench.base, "/assets/state", keep)[0] == 200
    kept_id = get_json(workbench.base, "/library.json")["entries"][0]["id"]

    status, answer = _tool(
        workbench,
        "queue_render",
        {
            "way": "edit",
            "library_id": kept_id,
            "instruction": "in red",
            "pipeline": "IMG2IMG",
            "seeds": 2,
            "seed": 40,
        },
    )

    assert status == 200, answer
    body = _entry(workbench, answer["result"]["job_id"])["body"]
    assert body["workflow"] == ref and (body["seeds"], body["seed"]) == (2, 40)
    # The game still holds the kept picture's render: that is what is sent, not a copy.
    assert body["images"] == [first["id"]]


def test_an_edit_says_which_pipelines_can_edit_when_another_is_named(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    _img2img(workbench, tmp_path)
    args = {"way": "edit", "render_id": first["id"], "instruction": "in red"}

    status, unknown = _tool(workbench, "queue_render", {**args, "pipeline": "nope"})
    assert (status, unknown["code"]) == (404, "render.pipeline_unknown")
    assert unknown["params"]["pipeline"] == "nope"
    assert "img2img.json" in unknown["params"]["edits"].split(", ")
    status, cannot = _tool(workbench, "queue_render", {**args, "pipeline": "flux.json"})
    assert (status, cannot["code"]) == (400, "render.pipeline_cannot_edit")


def test_an_edit_takes_more_pictures_by_the_slots_list_pipelines_names(workbench, tmp_path):
    girl, lute = (image["id"] for image in render(workbench)[:2])
    ref = _edit_pipeline(workbench, tmp_path)
    status, listed = _tool(workbench, "list_pipelines", {})
    row = next(r for r in listed["result"]["pipelines"] if r["ref"] == ref)
    assert [(slot["slot"], slot["optional"]) for slot in row["slots"]] == [
        ("20", False),
        ("21", True),
    ]
    clients = capture_comfy(workbench)
    asked = {"way": "edit", "render_id": girl, "pipeline": ref, "seeds": 1}
    words = {"instruction": "she plays the lute from the second picture"}

    status, answer = _tool(workbench, "queue_render", {**asked, **words, "slots": {"21": lute}})

    assert status == 200, answer
    ended = _ended(workbench, answer["result"]["job_id"])
    assert ended["state"] == "done", ended
    graph = next(c for c in reversed(clients) if c.graphs).graphs[-1]
    assert graph["21"]["inputs"]["image"] == f"asset-workbench-{lute}.png"
    assert graph["20"]["inputs"]["image"] != graph["21"]["inputs"]["image"]
    (made,) = ended["result"]["run_image_ids"]
    item = get_json(workbench.base, f"/lineage.json?kind=render&id={made}")["item"]
    assert {parent["node"]["id"] for parent in item["parents"]} == {girl, lute}

    for slots, code in (
        ({"99": lute}, "generate.unknown_source_node"),
        ({"21": "gone"}, "render.not_held"),
    ):
        status, refusal = _tool(workbench, "queue_render", {**asked, **words, "slots": slots})
        assert (status, refusal["code"]) == (400, code)


def test_an_edit_is_laid_on_a_canvas_which_is_its_size(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = _edit_pipeline(workbench, tmp_path)
    canvas = {"w": 640, "h": 960}
    asked = {"way": "edit", "render_id": first["id"], "instruction": "x", "pipeline": ref}

    status, answer = _tool(workbench, "queue_render", {**asked, "canvas": canvas})

    assert status == 200, answer
    body = _entry(workbench, answer["result"]["job_id"])["body"]
    assert (body["canvas"]["w"], body["canvas"]["h"]) == (640, 960)
    assert body.get("size") is None


def test_a_pipeline_that_makes_clips_makes_one_from_the_picture_as_long_as_asked(
    workbench, tmp_path
):
    first = render(workbench, count=1)[0]
    _h3(workbench, tmp_path)
    ref = "project:MiniMax_H3.json"
    canvas = {"w": 544, "h": 960}
    asked = {"way": "edit", "render_id": first["id"], "instruction": "she leaps", "pipeline": ref}

    status, answer = _tool(workbench, "queue_render", {**asked, "canvas": canvas, "seconds": 3})

    assert status == 200, answer
    assert answer["result"]["images"] == 1 and answer["result"]["label"].startswith("clip: ")
    body = _entry(workbench, answer["result"]["job_id"])["body"]
    assert (body["maker"], body["tags"], body["seeds"]) == ("moves", ["moves"], 1)
    assert [value for knobs in body["overrides"].values() for value in knobs.values()] == [3]
    assert body.get("size") is None and body.get("backdrop") is None

    # A picture has no length, and a pipeline that takes no picture still cannot edit one.
    still = _edit_pipeline(workbench, tmp_path)
    status, refusal = _tool(workbench, "queue_render", {**asked, "pipeline": still, "seconds": 3})
    assert (status, refusal["code"]) == (400, "render.no_length")


def test_what_cannot_be_queued_says_why_and_nothing_is_put_in_line(workbench):
    before = len(get_json(workbench.base, "/renders")["entries"])
    status, missing = _tool(workbench, "queue_render", {"way": "again", "render_id": "nope"})
    assert (status, missing["code"]) == (404, "render.missing")
    status, both = _tool(
        workbench, "queue_render", {"way": "again", "render_id": "a", "library_id": "b"}
    )
    assert (status, both["code"]) == (400, "variant.choose_one")

    first = render(workbench, count=1)[0]
    before = len(get_json(workbench.base, "/renders")["entries"])
    workbench.fakes.comfy = Down
    get_json(workbench.base, "/comfy/health?force=true")  # the answer kept is ComfyUI down

    status, down = _tool(workbench, "queue_render", {"way": "again", "render_id": first["id"]})

    assert (status, down["code"]) == (409, "render.comfy_down")
    assert "could not reach ComfyUI" in down["params"]["why"]
    assert len(get_json(workbench.base, "/renders")["entries"]) == before


# ---- what the page would choose, without a workbench ------------------------------------------


class _Prefs:
    def __init__(self, **held):
        check(held)  # only what the real file would take: a refused name is never there to read
        self.held = held

    def get(self):
        return dict(self.held)


class _Comfy:
    def __init__(self, *workflows):
        self.listed = list(workflows)

    def workflows(self, folder):
        return self.listed


class _Studio:
    folder = "."

    def __init__(self, **held):
        self.preferences = _Prefs(**held)


def _pipeline(ref, needs=("the picture",), model="", kind="image"):
    name = ref.split(":", 1)[1]
    return {"ref": ref, "name": name, "type": kind, "needs": list(needs), "model": model}


def _asks(*workflows, project=None, shared=None):
    return RenderAsks(
        _Studio(**(project or {})),  # pyright: ignore[reportArgumentType] -- a fake studio
        _Comfy(*workflows),  # pyright: ignore[reportArgumentType] -- a fake ComfyUI
        None,  # pyright: ignore[reportArgumentType] -- no library is asked
        _Prefs(**(shared or {})),  # pyright: ignore[reportArgumentType] -- fake preferences
    )


def test_an_edit_takes_the_remembered_pipeline_else_the_first_that_edits():
    plain = _pipeline("global:flux.json", needs=())
    first, second = _pipeline("project:a.json"), _pipeline("starter:b.json")
    assert _asks(plain, first, second)._pipeline(None) is first
    remembered = _asks(plain, first, second, shared={"frame_edit.workflow": "starter:b.json"})
    assert remembered._pipeline(None) is second
    # One remembered that no longer edits (or is gone) is passed over.
    stale = _asks(plain, first, shared={"frame_edit.workflow": "global:flux.json"})
    assert stale._pipeline(None) is first
    refused("render.no_edit_pipeline", _asks(plain)._pipeline, None)
    assert _asks(plain, first)._pipeline("A") is first  # by name, any case, no .json


def test_an_edit_keeps_the_page_s_knobs_the_project_s_choice_first():
    qwen = _pipeline("starter:q.json", model="qwen image edit")
    asks = _asks(qwen)
    assert asks._knobs(qwen) == {"max_side": 1024}
    chosen = _asks(
        qwen,
        project={"send_side": {"starter:q.json": 0}, "picture_edit.snap": True},
        shared={"send_side": {"starter:q.json": 768}, "picture_edit.strategy": "random"},
    )
    assert chosen._knobs(qwen) == {"seed_strategy": "random", "snap": 16}
    # The project chose for another pipeline only: this one's is the shared choice.
    other = _asks(
        qwen,
        project={"send_side": {"global:flux.json": 0}},
        shared={"send_side": {"starter:q.json": 768}},
    )
    assert other._knobs(qwen) == {"max_side": 768}
    assert asks._pref("picture_edit.seeds", 4, (1, 2, 4, 8)) == 4
    assert _asks(shared={"picture_edit.seeds": 3})._pref("picture_edit.seeds", 4, (1, 2, 4, 8)) == 4
    assert (
        _asks(shared={"picture_edit.seeds": True})._pref("picture_edit.seeds", 4, (1, 2, 4, 8)) == 4
    )


def test_an_edit_starts_from_the_picture_s_own_seed_while_it_fits():
    asks = _asks()
    assert asks._seed(9, 3, 4) == {"seed": 9}
    assert asks._seed(None, 3, 4) == {"seed": 3}
    assert asks._seed(None, None, 4) == {}
    assert asks._seed(None, 2**32 - 2, 4) == {}
    assert _asks(shared={"picture_edit.same_seed": False})._seed(None, 3, 4) == {}


def test_a_job_whose_pictures_all_failed_is_told_as_failed_with_why(workbench):
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={1, 2})
    _, asked = _tool(workbench, "generate", {"prompt": "a deer", "pipeline": "flux", "count": 2})
    job_id = asked["result"]["job_id"]
    entry = _ended(workbench, job_id)
    assert (entry["state"], entry["result"]["failed"]) == ("done", 2)  # the line's own words

    _, listed = _tool(workbench, "list_renders", {"state": "failed"})

    (job,) = listed["result"]["jobs"]
    assert (job["id"], job["state"], job["failed"], job["made"]) == (job_id, "failed", 2, [])
    assert "CUDA out of memory" in job["error"]
    assert "2 of 2 failed: " in listed["text"] and "CUDA out of memory" in listed["text"]
    assert _tool(workbench, "list_renders", {"state": "done"})[1]["result"]["jobs"] == []


def test_a_job_that_made_some_is_done_and_says_how_many_failed(workbench):
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={2})
    _, asked = _tool(workbench, "generate", {"prompt": "a deer", "pipeline": "flux", "count": 3})
    job_id = asked["result"]["job_id"]
    _ended(workbench, job_id)

    _, listed = _tool(workbench, "list_renders", {"job_id": job_id})

    (job,) = listed["result"]["jobs"]
    assert (job["state"], job["failed"], len(job["made"])) == ("done", 1, 2)
    assert "CUDA out of memory" in job["error"] and "1 of 3 failed" in listed["text"]


def test_list_renders_takes_one_job_and_refuses_one_the_line_has_not(workbench):
    jobs = []
    for prompt in ("a deer", "an owl"):
        _, asked = _tool(workbench, "generate", {"prompt": prompt, "pipeline": "flux"})
        jobs.append(asked["result"]["job_id"])
        _ended(workbench, jobs[-1])
    _, listed = _tool(workbench, "list_renders", {"job_id": jobs[0]})
    assert [job["id"] for job in listed["result"]["jobs"]] == [jobs[0]]
    assert "failed" not in listed["result"]["jobs"][0] and "failed" not in listed["text"]
    status, gone = _tool(workbench, "list_renders", {"job_id": "rq-nope"})
    assert (status, gone["code"]) == (404, "job.missing")
