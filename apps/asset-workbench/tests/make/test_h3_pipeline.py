"""The MiniMax H3 workflow ComfyUI ships (samples/workflows/video_minimax_h3_image_to_video.json) renders: a
custom sampler whose prompt sits on the image-to-video node, a seed wired from a seed node, and
a start frame. Rendered here against the fake ComfyUI, so what is checked is the graph sent."""

from __future__ import annotations

import shutil

from conftest import SAMPLES, MediaComfyClient, capture_comfy, post_json

H3 = SAMPLES / "workflows" / "video_minimax_h3_image_to_video.json"


def _h3(workbench, tmp_path):
    copy = tmp_path / "MiniMax_H3.json"
    shutil.copyfile(H3, copy)
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    post_json(
        workbench.base, "/generate/pipeline", {"pipeline": "project:MiniMax_H3.json"}, method="PUT"
    )


def test_an_h3_render_puts_the_prompt_on_the_video_node_and_the_seed_on_the_seed_node(
    workbench, tmp_path
):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox girl", "count": 2})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    start = made["images"][0]["id"]
    _h3(workbench, tmp_path)
    clients = capture_comfy(workbench, MediaComfyClient)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "project:MiniMax_H3.json", "seed": 42, "sources": {"114": start}},
    )

    assert status == 200, data
    graph = clients[-1].graphs[0]
    assert graph["105:104"]["inputs"]["prompt"] == "a sprite variation 1"
    assert graph["121"]["inputs"]["seed"] == 42
    assert graph["105:15"]["inputs"]["noise_seed"] == ["121", 0]
    assert graph["114"]["inputs"]["image"].startswith(f"asset-workbench-{start}")
    assert {i["media"] for i in data["images"][-2:]} == {"video"}


def test_the_h3_knobs_are_its_scheduler_and_sampler(workbench, tmp_path):
    from conftest import get_json

    _h3(workbench, tmp_path)

    fields = get_json(workbench.base, "/generate/params?workflow=project:MiniMax_H3.json")["fields"]

    assert [(f["node"], f["widget"]) for f in fields] == [
        ("105:17", "sampler_name"),
        ("105:9", "scheduler"),
        ("105:9", "steps"),
        ("105:9", "denoise"),
    ]


def test_the_h3_knobs_route_names_each_node_and_says_comfyui_was_not_asked(workbench, tmp_path):
    from conftest import get_json

    _h3(workbench, tmp_path)

    knobs = get_json(workbench.base, "/generate/knobs?workflow=project:MiniMax_H3.json")

    assert knobs["duration"]["node"] == "105:111" and knobs["size"]["node"] == "115"
    assert knobs["steps"]["node"] == "105:9" and "live" in knobs


def test_a_render_s_knob_overrides_come_back_with_its_recipe(workbench, tmp_path):
    from conftest import get_json

    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox girl", "count": 2})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    _h3(workbench, tmp_path)
    workbench.fakes.comfy = MediaComfyClient

    post_json(
        workbench.base,
        "/generate/queue",
        {
            "workflow": "project:MiniMax_H3.json",
            "sources": {"114": made["images"][0]["id"]},
            "overrides": {"105:111": {"value": 10}, "115": {"megapixels": 0.75}},
        },
    )

    recipe = get_json(workbench.base, "/generate/coverage.json")["recipe"]
    assert recipe["overrides"] == {"105:111": {"value": 10}, "115": {"megapixels": 0.75}}
