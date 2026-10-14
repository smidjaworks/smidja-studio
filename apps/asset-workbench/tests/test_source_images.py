"""A workflow that starts from a picture: the page picks one from the gallery, the
server uploads it to ComfyUI and points the workflow's LoadImage node at it."""

import json

from conftest import WORKFLOW, FakeComfyClient, get_json, post_json


def _img2img(workbench, tmp_path, name="img2img.json"):
    graph = json.loads(json.dumps(WORKFLOW))
    graph["10"] = {"class_type": "LoadImage", "inputs": {"image": "example.png", "upload": "image"},
                   "_meta": {"title": "the character"}}
    graph["11"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["4", 2]}}
    graph["3"]["inputs"]["latent_image"] = ["11", 0]
    path = tmp_path / name
    path.write_text(json.dumps(graph), encoding="utf-8")
    status, data = post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    assert status == 200, data
    return data["imported"]["ref"]


def _first_image(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return made["images"][0]["id"]


def test_a_workflow_reports_the_source_images_it_asks_for(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)

    assert get_json(workbench.base, f"/generate/sources?workflow={ref}")["sources"] == [
        {"node": "10", "widget": "image", "label": "the character", "value": "example.png"}]
    assert get_json(workbench.base, "/generate/sources?workflow=global:flux.json")["sources"] == []


def test_the_chosen_gallery_image_is_uploaded_and_the_node_points_at_it(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    source = _first_image(workbench)
    clients = []

    def make():
        clients.append(FakeComfyClient())
        return clients[-1]

    workbench.fakes.comfy = make

    status, data = post_json(workbench.base, "/generate/queue",
                             {"workflow": ref, "sources": {"10": source}})

    assert status == 200 and len(data["failed"]) == 0
    client = clients[-1]
    assert len(client.uploads) == 1 and client.uploads[0][0].startswith(f"asset-workbench-{source}")
    assert all(g["10"]["inputs"]["image"] == client.uploads[0][0] for g in client.graphs)


def test_a_source_workflow_without_a_chosen_image_is_refused_before_anything_renders(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    status, data = post_json(workbench.base, "/generate/queue", {"workflow": ref})

    assert status == 400 and "choose a source image for the character" in data["error"]
    assert get_json(workbench.base, "/generate/images.json")["count"] == 0


def test_a_source_for_a_node_the_workflow_does_not_have_is_refused(workbench, tmp_path):
    source = _first_image(workbench)

    status, data = post_json(workbench.base, "/generate/queue",
                             {"workflow": "flux.json", "sources": {"10": source}})

    assert status == 400 and "no source image node 10" in data["error"]


def test_an_image_that_is_not_in_the_gallery_is_refused(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    status, data = post_json(workbench.base, "/generate/queue",
                             {"workflow": ref, "sources": {"10": "nope"}})

    assert status >= 400


def test_a_retry_uploads_the_source_again(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    source = _first_image(workbench)
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={2})
    _, first = post_json(workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": source}})
    lost = first["failed"][0]
    clients = []
    workbench.fakes.comfy = lambda: (clients.append(FakeComfyClient()), clients[-1])[1]

    status, data = post_json(workbench.base, "/generate/retry", {
        "workflow": ref, "sources": {"10": source},
        "items": [{"prompt_index": lost["prompt_index"], "image_index": lost["image_index"], "seed": lost["seed"]}]})

    assert status == 200 and data["retried"][0]["image_id"]
    assert len(clients[-1].uploads) == 1


def test_each_prompt_can_have_its_own_source_image(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    ids = [i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]]
    assert len(ids) == 8
    clients = []
    workbench.fakes.comfy = lambda: (clients.append(FakeComfyClient()), clients[-1])[1]

    status, data = post_json(workbench.base, "/generate/queue",
                             {"workflow": ref, "sources": {"10": ids}})

    assert status == 200 and data["failed"] == []
    client = clients[-1]
    assert len(client.uploads) == 8  # eight different images, eight uploads
    sent = [g["10"]["inputs"]["image"] for g in client.graphs]
    assert sent == [name for name, _ in client.uploads]  # prompt n got the nth upload
    assert len(set(sent)) == 8


def test_one_image_for_every_prompt_is_uploaded_once(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    source = _first_image(workbench)
    clients = []
    workbench.fakes.comfy = lambda: (clients.append(FakeComfyClient()), clients[-1])[1]

    post_json(workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": source}})

    assert len(clients[-1].uploads) == 1 and len(clients[-1].graphs) == 8


def test_a_list_that_does_not_cover_every_prompt_is_refused(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    source = _first_image(workbench)

    status, data = post_json(workbench.base, "/generate/queue",
                             {"workflow": ref, "sources": {"10": [source, source]}})

    assert status == 400 and "each prompt" in data["error"] and "2 chosen, 8 prompts" in data["error"]


def test_a_retry_uses_the_image_chosen_for_that_prompt(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    _first_image(workbench)
    ids = [i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]]
    workbench.fakes.comfy = lambda: FakeComfyClient(fail={3})
    _, first = post_json(workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": ids}})
    lost = first["failed"][0]
    assert lost["prompt_index"] == 2
    clients = []
    workbench.fakes.comfy = lambda: (clients.append(FakeComfyClient()), clients[-1])[1]

    status, data = post_json(workbench.base, "/generate/retry", {
        "workflow": ref, "sources": {"10": ids},
        "items": [{"prompt_index": 2, "image_index": 0, "seed": lost["seed"]}]})

    assert status == 200 and data["retried"][0]["image_id"]
    assert clients[-1].graphs[0]["10"]["inputs"]["image"] == f"asset-workbench-{ids[2]}.png"
