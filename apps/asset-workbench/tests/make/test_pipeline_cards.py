"""What a pipeline card can say before it is chosen: the pictures it needs, and
whether this ComfyUI has every node it uses."""

import json

from conftest import WORKFLOW, FakeComfyClient, get_json, post_json

from asset_workbench.services.comfy_service import check_graph
from make.test_source_images import _img2img


class Installed(FakeComfyClient):
    """A ComfyUI that has every node of the test workflow except the ones named."""

    lacking: set[str] = set()

    def object_info(self):
        return {
            node["class_type"]: {}
            for node in WORKFLOW.values()
            if node["class_type"] not in self.lacking
        } | {"LoadImage": {}, "VAEEncode": {}}


def test_a_card_lists_the_pictures_a_preset_needs_and_the_nodes_it_uses(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    by_ref = {w["ref"]: w for w in get_json(workbench.base, "/generate/workflows")["workflows"]}

    assert by_ref[ref]["needs"] == ["the character"]
    assert "LoadImage" in by_ref[ref]["class_types"] and "KSampler" in by_ref[ref]["class_types"]
    assert by_ref["global:flux.json"]["needs"] == []


def test_a_preset_using_a_node_comfyui_lacks_is_reported_missing(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    Installed.lacking = {"VAEDecode"}
    workbench.fakes.comfy = lambda: Installed()

    compat = get_json(workbench.base, "/generate/compat")

    assert compat["live"] is True
    assert compat["missing"]["global:flux.json"] == ["VAEDecode"]
    assert compat["missing"][ref] == ["VAEDecode"]


def test_when_comfyui_cannot_be_asked_nothing_is_claimed_missing(workbench):
    class Down(FakeComfyClient):
        def object_info(self):
            raise OSError("connection refused")

    workbench.fakes.comfy = lambda: Down()

    compat = get_json(workbench.base, "/generate/compat")

    assert (compat["live"], compat["missing"], compat["values"]) == (False, {}, {})
    assert "global:flux.json" in compat["unchecked"]


def test_a_presets_kind_can_be_set_by_hand_and_the_list_says_so(workbench):
    status, body = post_json(
        workbench.base,
        "/generate/workflows/kind",
        {"ref": "global:flux.json", "kind": "video"},
        method="PUT",
    )
    assert status == 200
    assert (body["workflow"]["type"], body["workflow"]["guessed"]) == ("video", "image")
    by_ref = {w["ref"]: w for w in get_json(workbench.base, "/generate/workflows")["workflows"]}
    assert by_ref["global:flux.json"]["set_by_hand"] is True

    status, body = post_json(
        workbench.base,
        "/generate/workflows/kind",
        {"ref": "starter:image_qwen_image_2_1_edit.json", "kind": "video"},
        method="PUT",
    )
    assert status == 400 and "starter" in body["message"]


# ---- what a preset names that ComfyUI does not offer ------------------------


def _info(ckpts, combo_form=False):
    """Node info for the test workflow, its checkpoint list `ckpts`, in either spelling."""
    ckpt = ["COMBO", {"options": ckpts}] if combo_form else [ckpts, {}]
    info = {node["class_type"]: {} for node in WORKFLOW.values()}
    info["CheckpointLoaderSimple"] = {"input": {"required": {"ckpt_name": ckpt}}}
    info["KSampler"] = {
        "input": {
            "required": {
                "seed": ["INT", {}],
                "sampler_name": [["euler"], {}],
                "scheduler": [["normal"], {}],
            }
        }
    }
    return info


def test_a_graph_check_names_a_missing_node_and_a_file_not_in_its_list():
    graph = json.loads(json.dumps(WORKFLOW))
    graph["12"] = {"class_type": "UpscaleX", "inputs": {"image": ["8", 0]}}
    info = _info(["other.safetensors"])

    found = check_graph(graph, info)

    assert found["missing"] == ["UpscaleX"]
    assert found["values"] == [
        {
            "node": "4",
            "class_type": "CheckpointLoaderSimple",
            "input": "ckpt_name",
            "value": "x.safetensors",
        }
    ]


def test_a_graph_check_reads_the_newer_combo_spelling_and_passes_what_is_there():
    assert check_graph(WORKFLOW, _info(["x.safetensors"], combo_form=True)) == {
        "missing": [],
        "values": [],
        "unset": [],
    }
    assert (
        check_graph(WORKFLOW, _info(["y.safetensors"], combo_form=True))["values"][0]["value"]
        == "x.safetensors"
    )


def test_a_graph_check_names_an_input_nothing_is_given_to_on_what_runs():
    graph = json.loads(json.dumps(WORKFLOW))
    del graph["3"]["inputs"]["model"]
    graph["20"] = {"class_type": "KSampler", "inputs": {}}  # nothing saved is made from it
    info = _info(["x.safetensors"])
    info["KSampler"]["input"]["required"] |= {
        "model": ["MODEL", {}],
        "images": ["COMFY_AUTOGROW_V3", {}],
    }
    info["SaveImage"] = {"output_node": True}

    assert check_graph(graph, info)["unset"] == [
        {"node": "3", "class_type": "KSampler", "input": "model"}
    ]


def test_a_graph_check_leaves_links_numbers_and_free_inputs_alone():
    graph = json.loads(json.dumps(WORKFLOW))
    graph["3"]["inputs"]["seed"] = "not a number"  # INT, not a choice: never compared
    assert check_graph(graph, _info(["x.safetensors"]))["values"] == []


class HasNoCheckpoint(FakeComfyClient):
    def object_info(self):
        return _info(["other.safetensors"]) | {"LoadImage": {}, "VAEEncode": {}}


def test_compat_lists_the_files_a_preset_names_that_comfyui_lacks(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    workbench.fakes.comfy = lambda: HasNoCheckpoint()

    compat = get_json(workbench.base, "/generate/compat")

    assert ref not in compat["missing"]
    assert [v["value"] for v in compat["values"][ref]] == ["x.safetensors"]


def test_an_import_says_what_comfyui_lacks_and_keeps_the_file(workbench, tmp_path):
    workbench.fakes.comfy = lambda: HasNoCheckpoint()
    path = tmp_path / "needs-x.json"
    path.write_text(json.dumps(WORKFLOW), encoding="utf-8")

    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(path), "scope": "project"}
    )

    assert status == 200
    assert data["check"]["live"] is True and data["check"]["missing"] == []
    assert data["check"]["values"][0]["input"] == "ckpt_name"
    assert any(w["ref"] == data["imported"]["ref"] for w in data["workflows"])


def test_an_import_while_comfyui_is_down_is_kept_and_not_checked(workbench, tmp_path):
    class Down(FakeComfyClient):
        down = True

    workbench.fakes.comfy = lambda: Down()
    path = tmp_path / "offline.json"
    path.write_text(json.dumps(WORKFLOW), encoding="utf-8")

    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(path), "scope": "project"}
    )

    assert status == 200
    assert data["check"] == {"live": False, "missing": [], "values": [], "unset": []}
