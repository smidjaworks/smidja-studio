"""What a pipeline card can say before it is chosen: the pictures it needs, and
whether this ComfyUI has every node it uses."""

from conftest import WORKFLOW, FakeComfyClient, get_json, post_json
from make.test_source_images import _img2img


class Installed(FakeComfyClient):
    """A ComfyUI that has every node of the test workflow except the ones named."""

    lacking: set[str] = set()

    def object_info(self):
        return {node["class_type"]: {} for node in WORKFLOW.values()
                if node["class_type"] not in self.lacking} | {"LoadImage": {}, "VAEEncode": {}}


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

    assert get_json(workbench.base, "/generate/compat") == {"live": False, "missing": {}}


def test_a_presets_kind_can_be_set_by_hand_and_the_list_says_so(workbench):
    status, body = post_json(workbench.base, "/generate/workflows/kind",
                             {"ref": "global:flux.json", "kind": "video"}, method="PUT")
    assert status == 200
    assert (body["workflow"]["type"], body["workflow"]["guessed"]) == ("video", "image")
    by_ref = {w["ref"]: w for w in get_json(workbench.base, "/generate/workflows")["workflows"]}
    assert by_ref["global:flux.json"]["set_by_hand"] is True

    status, body = post_json(workbench.base, "/generate/workflows/kind",
                             {"ref": "starter:sdxl-txt2img.json", "kind": "video"}, method="PUT")
    assert status == 400 and "starter" in body["message"]
