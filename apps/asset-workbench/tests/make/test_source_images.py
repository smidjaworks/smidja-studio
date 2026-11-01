"""A workflow that starts from a picture: the page picks one from the gallery, the
server uploads it to ComfyUI and points the workflow's LoadImage node at it."""

import json

from conftest import SAMPLES, WORKFLOW, FakeComfyClient, capture_comfy, get_json, post_json


def _img2img(workbench, tmp_path, name="img2img.json"):
    graph = json.loads(json.dumps(WORKFLOW))
    graph["10"] = {
        "class_type": "LoadImage",
        "inputs": {"image": "example.png", "upload": "image"},
        "_meta": {"title": "the character"},
    }
    graph["11"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["4", 2]}}
    graph["3"]["inputs"]["latent_image"] = ["11", 0]
    path = tmp_path / name
    path.write_text(json.dumps(graph), encoding="utf-8")
    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(path), "scope": "project"}
    )
    assert status == 200, data
    return data["imported"]["ref"]


def _first_image(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return made["images"][0]["id"]


def test_a_workflow_reports_the_source_images_it_asks_for(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)

    assert get_json(workbench.base, f"/generate/sources?workflow={ref}")["sources"] == [
        {
            "node": "10",
            "widget": "image",
            "label": "the character",
            "value": "example.png",
            "role": None,
            "position": None,
        }
    ]
    assert get_json(workbench.base, "/generate/sources?workflow=global:flux.json")["sources"] == []


def test_the_chosen_gallery_image_is_uploaded_and_the_node_points_at_it(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    source = _first_image(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": source}}
    )

    assert status == 200 and len(data["failed"]) == 0
    client = clients[-1]
    assert len(client.uploads) == 1 and client.uploads[0][0].startswith(f"asset-workbench-{source}")
    assert len(client.graphs) == 8  # one image for every prompt is uploaded once
    assert all(g["10"]["inputs"]["image"] == client.uploads[0][0] for g in client.graphs)


def test_a_source_workflow_without_a_chosen_image_is_refused_before_anything_renders(
    workbench, tmp_path
):
    ref = _img2img(workbench, tmp_path)
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    status, data = post_json(workbench.base, "/generate/queue", {"workflow": ref})

    assert status == 400 and "choose a source image for the character" in data["message"]
    assert get_json(workbench.base, "/generate/images.json")["count"] == 0


def test_a_source_for_a_node_the_workflow_does_not_have_is_refused(workbench, tmp_path):
    source = _first_image(workbench)

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": "flux.json", "sources": {"10": source}}
    )

    assert status == 400 and "no source image node 10" in data["message"]


def test_an_image_that_is_not_in_the_gallery_is_refused(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": "nope"}}
    )

    assert status >= 400


def test_a_retry_uploads_the_source_again(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    source = _first_image(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={2})
    _, first = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": source}}
    )
    lost = first["failed"][0]
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/retry",
        {
            "workflow": ref,
            "sources": {"10": source},
            "items": [
                {
                    "prompt_index": lost["prompt_index"],
                    "image_index": lost["image_index"],
                    "seed": lost["seed"],
                }
            ],
        },
    )

    assert status == 200 and data["retried"][0]["image_id"]
    assert len(clients[-1].uploads) == 1


def test_each_prompt_can_have_its_own_source_image(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    ids = [i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]]
    assert len(ids) == 8
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": ids}}
    )

    assert status == 200 and data["failed"] == []
    client = clients[-1]
    assert len(client.uploads) == 8  # eight different images, eight uploads
    sent = [g["10"]["inputs"]["image"] for g in client.graphs]
    assert sent == [name for name, _ in client.uploads]  # prompt n got the nth upload
    assert len(set(sent)) == 8


def test_a_list_that_does_not_cover_every_prompt_is_refused(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    source = _first_image(workbench)

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": [source, source]}}
    )

    assert (
        status == 400
        and "each prompt" in data["message"]
        and "2 chosen, 8 prompts" in data["message"]
    )


def test_a_retry_uses_the_image_chosen_for_that_prompt(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    ids = [i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]]
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    _, first = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": ids}}
    )
    lost = first["failed"][0]
    assert lost["prompt_index"] == 2
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/retry",
        {
            "workflow": ref,
            "sources": {"10": ids},
            "items": [{"prompt_index": 2, "image_index": 0, "seed": lost["seed"]}],
        },
    )

    assert status == 200 and data["retried"][0]["image_id"]
    assert clients[-1].graphs[0]["10"]["inputs"]["image"] == f"asset-workbench-{ids[2]}.png"


# ---- a picture to edit and an optional reference (canvas 2026-10-31, 4B) -------------


def edit_with_reference() -> dict:
    """The flux graph with an encoder that takes two pictures through an autogrow input, as
    Qwen-Image 2.1 edit's does: "20" in its first slot (the picture to edit), "21" in its
    second (a reference), and both batched for a prompt enhancer."""
    graph = json.loads(json.dumps(WORKFLOW))
    for node in ("20", "21"):
        graph[node] = {
            "class_type": "LoadImage",
            "inputs": {"image": "example.png", "upload": "image"},
            "_meta": {"title": "Load Image"},
        }
    graph["22"] = {
        "class_type": "TextEncodeQwenImage21",
        "inputs": {"clip": ["4", 1], "images.image_1": ["20", 0], "images.image_2": ["21", 0]},
    }
    graph["23"] = {
        "class_type": "BatchImagesNode",
        "inputs": {"images.image0": ["20", 0], "images.image1": ["21", 0]},
    }
    return graph


def _edit_pipeline(workbench, tmp_path):
    path = tmp_path / "qwen-edit.json"
    path.write_text(json.dumps(edit_with_reference()), encoding="utf-8")
    _, data = post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    return data["imported"]["ref"]


def test_the_sample_edit_workflow_says_which_picture_is_edited_and_which_is_a_reference(
    workbench, tmp_path
):
    sample = SAMPLES / "workflows" / "image_qwen_image_2_1_edit.json"
    _, data = post_json(
        workbench.base, "/generate/import", {"path": str(sample), "scope": "project"}
    )

    found = get_json(workbench.base, f"/generate/sources?workflow={data['imported']['ref']}")

    assert [(s["node"], s["role"], s["position"]) for s in found["sources"]] == [
        ("470", "edit", 1),
        ("475", "reference", 2),
    ]


def test_a_render_without_the_reference_leaves_its_node_and_wires_out(workbench, tmp_path):
    ref = _edit_pipeline(workbench, tmp_path)
    source = _first_image(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"20": source}}
    )

    assert status == 200 and data["failed"] == []
    for graph in clients[-1].graphs:
        assert "21" not in graph and "20" in graph
        assert graph["22"]["inputs"] == {"clip": ["4", 1], "images.image_1": ["20", 0]}
        assert graph["23"]["inputs"] == {"images.image0": ["20", 0]}


def test_a_render_with_the_reference_keeps_it(workbench, tmp_path):
    ref = _edit_pipeline(workbench, tmp_path)
    source = _first_image(workbench)
    clients = capture_comfy(workbench)

    status, _ = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "sources": {"20": source, "21": source}},
    )

    assert status == 200
    graph = clients[-1].graphs[0]
    assert graph["21"]["inputs"]["image"] == graph["20"]["inputs"]["image"]
    assert graph["22"]["inputs"]["images.image_2"] == ["21", 0]


def test_the_picture_to_edit_is_still_needed(workbench, tmp_path):
    ref = _edit_pipeline(workbench, tmp_path)
    source = _first_image(workbench)

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": ref, "sources": {"21": source}}
    )

    assert status == 400 and data["code"] == "generate.source_missing"
    assert data["params"]["labels"] == "Load Image"


def test_a_retry_without_the_reference_leaves_it_out_too(workbench, tmp_path):
    ref = _edit_pipeline(workbench, tmp_path)
    source = _first_image(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/retry",
        {
            "workflow": ref,
            "sources": {"20": source},
            "items": [{"prompt_index": 0, "image_index": 0, "seed": 5}],
        },
    )

    assert status == 200 and data["retried"][0]["image_id"]
    assert "21" not in clients[-1].graphs[0]
