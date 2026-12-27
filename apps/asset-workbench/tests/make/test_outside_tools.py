"""The tools only an agent from outside is offered (``board_tools/outside.py``, ``mcp_only``):
something new rendered from a prompt, followed, stopped and kept, and a frame set's frames seen
and an earlier version gone back to. The board's chat is offered none of them."""

from __future__ import annotations

import base64
import time
from io import BytesIO
from pathlib import Path

import pytest
from conftest import get_json, post_json, refused, render
from PIL import Image

from asset_workbench.agent_tools import described
from asset_workbench.features.core.board_tools import TOOLS, caller_on
from asset_workbench.services import saves
from make.test_comfy_health import Down
from make.test_source_images import _img2img

OUTSIDE = [
    "list_pipelines",
    "generate",
    "stop_render",
    "keep_pictures",
    "view_frames",
    "set_frame_version",
]


def _tool(workbench, name, args):
    return post_json(workbench.base, f"/agent/tools/{name}", args)


def _ok(workbench, name, args):
    status, answer = _tool(workbench, name, args)
    assert status == 200, answer
    return answer


def _entry(workbench, job_id):
    return next(e for e in get_json(workbench.base, "/renders")["entries"] if e["id"] == job_id)


def _made(workbench, job_id):
    for _ in range(200):
        entry = _entry(workbench, job_id)
        if entry["state"] not in ("waiting", "running"):
            assert entry["state"] == "done", entry
            return entry["result"]["run_image_ids"]
        time.sleep(0.05)
    raise AssertionError(f"{job_id} never ended")


class _Live:
    client = "chat-1"


def test_the_chat_is_offered_none_of_them_and_is_refused_a_call():
    chat = caller_on(_Live(), recipes=True, renders=object(), sprites=object())  # pyright: ignore[reportArgumentType] -- fakes
    offered = {tool["name"] for tool in TOOLS.tools(chat)}
    marked = [tool["name"] for tool in described() if tool.get("mcpOnly")]

    assert set(OUTSIDE) <= set(marked)
    assert offered.isdisjoint(marked)
    refused("agent.no_part", TOOLS.call, "generate", {"prompt": "a fox"}, chat)


def test_an_agent_is_offered_all_of_them(workbench):
    listed = {t["name"]: t for t in get_json(workbench.base, "/agent/tools")["tools"]}

    assert set(OUTSIDE) <= set(listed)
    assert listed["stop_render"]["annotations"]["destructiveHint"] is True
    assert listed["view_frames"]["annotations"]["readOnlyHint"] is True


def test_list_pipelines_says_what_each_makes_and_needs(workbench, tmp_path):
    edits = _img2img(workbench, tmp_path)

    listed = _ok(workbench, "list_pipelines", {})["result"]

    rows = {row["ref"]: row for row in listed["pipelines"]}
    assert rows[edits]["needs"] == ["the character"]
    assert rows["global:flux.json"]["needs"] == [] and rows["global:flux.json"]["makes"] == "image"
    assert rows[listed["chosen"]]["needs"] == []


def test_generate_renders_new_words_apart_from_the_person_s_prompts(workbench):
    render(workbench, count=1)
    last_run = get_json(workbench.base, "/generate/images.json").get("last_run")

    args = {"prompt": "a red deer", "pipeline": "flux", "count": 2, "seed": 40}
    queued = _ok(workbench, "generate", args)["result"]

    assert (queued["pipeline"], queued["images"], queued["seed"]) == ("global:flux.json", 2, 40)
    made = _made(workbench, queued["job_id"])
    held = get_json(workbench.base, "/generate/images.json")
    images = {i["id"]: i for i in held["images"]}
    assert [(images[i]["prompt"], images[i]["seed"]) for i in made] == [
        ("a red deer", 40),
        ("a red deer", 41),
    ]
    assert all(images[i]["prompt_index"] is None for i in made)
    assert held.get("last_run") == last_run
    job = _ok(workbench, "list_renders", {})["result"]["jobs"][0]
    assert job["id"] == queued["job_id"] and job["words"] == "a red deer"


def test_generate_says_why_a_pipeline_does_not_fit(workbench, tmp_path):
    _img2img(workbench, tmp_path)
    before = len(get_json(workbench.base, "/renders")["entries"])

    for extra, status, code in (
        ({"pipeline": "img2img"}, 400, "render.pipeline_needs_picture"),
        ({"pipeline": "nope"}, 404, "render.pipeline_not_listed"),
        ({"pipeline": "flux", "lyrics": "la la"}, 400, "render.lyrics_for_audio"),
        ({"pipeline": "flux", "count": 2, "seed": 2**32 - 1}, 400, "render.seed_too_high"),
    ):
        got, answer = _tool(workbench, "generate", {"prompt": "a deer", **extra})
        assert (got, answer["code"]) == (status, code)

    workbench.fakes.comfy = Down
    get_json(workbench.base, "/comfy/health?force=true")
    got, answer = _tool(workbench, "generate", {"prompt": "a deer", "pipeline": "flux"})
    assert (got, answer["code"]) == (409, "render.comfy_down")
    assert len(get_json(workbench.base, "/renders")["entries"]) == before


def test_stop_render_takes_a_waiting_job_off_the_line_and_leaves_an_ended_one(workbench):
    assert post_json(workbench.base, "/renders/pause", {})[0] == 200
    waiting = _ok(workbench, "generate", {"prompt": "a deer", "pipeline": "flux"})["result"]

    first = _ok(workbench, "stop_render", {"job_id": waiting["job_id"]})["result"]
    assert (first["state"], first["stopped"]) == ("stopped", True)
    again = _ok(workbench, "stop_render", {"job_id": waiting["job_id"]})
    assert again["result"]["state"] == "stopped" and "had ended already" in again["text"]
    assert again["result"]["stopped"] is False  # and the result says so too, not the text alone
    status, answer = _tool(workbench, "stop_render", {"job_id": "nope"})
    assert (status, answer["code"]) == (404, "job.missing")


def test_a_render_asked_or_retried_on_a_paused_line_says_so(workbench):
    asked = {"prompt": "a deer", "pipeline": "flux"}
    post_json(workbench.base, "/renders/pause", {})
    queued = _ok(workbench, "generate", asked)
    assert (queued["result"]["paused"], queued["result"]["reason"]) == (True, "asked")
    assert "the line is paused (the person paused it)" in queued["text"]
    _ok(workbench, "stop_render", {"job_id": queued["result"]["job_id"]})

    retried = _ok(workbench, "retry_render", {"job_id": queued["result"]["job_id"]})
    assert (retried["result"]["paused"], retried["result"]["reason"]) == (True, "asked")
    assert "the line is paused (the person paused it)" in retried["text"]
    _ok(workbench, "stop_render", {"job_id": retried["result"]["job_id"]})

    # A line that goes on says it is not paused, with no reason.
    post_json(workbench.base, "/renders/resume", {})
    going = _ok(workbench, "generate", asked)["result"]
    assert going["paused"] is False and "reason" not in going


def test_keep_pictures_keeps_renders_once_and_names_their_library_ids(workbench):
    first = render(workbench, count=1)[0]["id"]

    kept = _ok(workbench, "keep_pictures", {"render_ids": [first]})["result"]

    (entry,) = get_json(workbench.base, "/library.json")["entries"]
    assert kept == {"kept": [{"render_id": first, "library_id": entry["id"]}], "new": 1}
    assert _ok(workbench, "keep_pictures", {"render_ids": [first]})["result"]["new"] == 0
    status, answer = _tool(workbench, "keep_pictures", {"render_ids": [first, "nope"]})
    assert (status, answer["code"]) == (404, "render.missing")


def test_keep_pictures_names_what_could_not_be_kept_and_why_in_its_result(workbench, monkeypatch):
    ids = [image["id"] for image in render(workbench, count=2)[:2]]
    land = saves._land

    def full(source, destination):
        if source.name == names[1]:
            raise OSError("the disk is full")
        return land(source, destination)

    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    names = [Path(images[i]["file"]).name for i in ids]
    monkeypatch.setattr(saves, "_land", full)
    done = _ok(workbench, "keep_pictures", {"render_ids": ids})

    result = done["result"]
    assert [row["render_id"] for row in result["kept"]] == [ids[0]] and result["new"] == 1
    assert result["refused"] == [ids[1]]
    assert "the disk is full" in result["why"] and "the disk is full" in done["text"]


def test_keep_pictures_says_how_many_it_put_aside(workbench):
    ids = [image["id"] for image in render(workbench, count=2)[:2]]
    aside = {"render_ids": ids, "state": "dropped"}
    assert _ok(workbench, "keep_pictures", aside)["result"]["changed"] == 2
    assert _ok(workbench, "keep_pictures", aside)["result"]["changed"] == 0


@pytest.fixture
def walk(workbench, tmp_path):
    folder = tmp_path / "walk"
    folder.mkdir()
    for i in range(60):
        Image.new("RGB", (64, 64), (4 * i, 0, 0)).save(folder / f"frame_{i:03d}.png")
    _ok(workbench, "make_frame_set", {"folder": str(folder), "name": "walk"})
    return workbench


def test_view_frames_shows_the_frames_numbered_and_spreads_a_long_set(walk):
    answer = _ok(walk, "view_frames", {"set": "walk"})

    seen = answer["result"]
    assert (seen["version"], seen["frames"], len(seen["shown"])) == (1, 60, 48)
    look = Image.open(BytesIO(base64.b64decode(answer["image"]["data"])))
    assert look.size == (seen["width"], seen["height"]) and look.width <= 1536
    asked = _ok(walk, "view_frames", {"set": "walk", "indices": [59, 0]})["result"]
    assert asked["shown"] == [59, 0]
    for args, status, code in (
        ({"set": "walk", "indices": [60]}, 400, "render.no_such_frame"),
        ({"set": "walk", "version": 9}, 404, "versions.no_version"),
        ({"set": "nowhere"}, 404, "frameset.missing"),
    ):
        got, refusal = _tool(walk, "view_frames", args)
        assert (got, refusal["code"]) == (status, code)


def test_set_frame_version_goes_back_and_forward_and_drops_nothing(walk):
    picked = _ok(walk, "pick_frames", {"set": "walk", "indices": [0, 5, 9]})["result"]
    assert _ok(walk, "view_frames", {"set": "walk"})["result"]["frames"] == 3

    back = _ok(walk, "set_frame_version", {"set": "walk", "version": 1})["result"]

    assert back == {"set": "walk", "frames": 60, "version": 1}
    assert _ok(walk, "view_frames", {"set": "walk"})["result"]["frames"] == 60
    (row,) = _ok(walk, "list_frame_sets", {"set": "walk"})["result"]["sets"]
    assert row["version"] == 1 and len(row["versions"]) == 2
    forward = {"set": "walk", "version": picked["version"]}
    assert _ok(walk, "set_frame_version", forward)["result"]["frames"] == 3
    status, answer = _tool(walk, "set_frame_version", {"set": "walk", "version": 9})
    assert (status, answer["code"]) == (404, "versions.no_version")
