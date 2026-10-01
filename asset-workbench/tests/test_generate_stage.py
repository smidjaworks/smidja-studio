import json

from conftest import WORKFLOW, FakeComfyClient

from asset_workbench.generate_stage import GenerateStage


def _workflow_file(tmp_path):
    path = tmp_path / "flux.json"
    path.write_text(json.dumps(WORKFLOW), encoding="utf-8")
    return path


def test_queue_renders_each_prompt_and_holds_the_images(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    payload = stage.queue(
        FakeComfyClient(),
        workflow_path=_workflow_file(tmp_path),
        prompts=["a red fox", "a blue fox"],
        size=None,
        seed=0,
        seed_strategy="increment",
        seed_scope="image",
        images_per_prompt=1,
        node_map_overrides=None,
    )

    assert payload["count"] == 2
    assert all("id" in image for image in stage.images)
    for image in stage.images:
        assert image["file"]  # a saved path
    assert stage.images[0]["prompt"] == "a red fox"


def test_preview_map_reports_the_detected_nodes(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    node_map = stage.preview_map(_workflow_file(tmp_path))
    assert node_map["positive"] == "6"
    assert node_map["seed_node"] == "3"


def test_an_unknown_image_id_is_a_key_error(tmp_path):
    import pytest

    stage = GenerateStage(tmp_path / "project")
    with pytest.raises(KeyError):
        stage.image("nope")
