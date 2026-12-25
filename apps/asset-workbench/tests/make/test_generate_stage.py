import copy
import json
from pathlib import Path

import pytest
from conftest import WORKFLOW, FakeComfyClient

from asset_workbench.features.make.generate_stage import GenerateStage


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


def _queue(stage, tmp_path, prompts=("a red fox",), **kwargs):
    return stage.queue(
        FakeComfyClient(),
        workflow_path=_workflow_file(tmp_path),
        prompts=list(prompts),
        size=None,
        seed=0,
        seed_strategy="increment",
        seed_scope="image",
        images_per_prompt=1,
        node_map_overrides=None,
        **kwargs,
    )


def test_held_images_carry_the_workflows_own_values_when_nothing_is_overridden(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path)

    params = stage.images[0]["params"]
    assert params["workflow"] == "flux.json"
    assert params["steps"] == 20
    assert params["cfg"] == 7.0
    assert params["sampler"] == "euler"
    assert params["scheduler"] == "normal"
    assert params["denoise"] == 1.0
    assert params["negative"] == "bad"


def test_held_images_carry_the_overrides_the_batch_was_rendered_with(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(
        stage,
        tmp_path,
        overrides={"3": {"steps": 33, "sampler_name": "dpmpp_2m"}, "7": {"text": "blurry"}},
    )

    params = stage.images[0]["params"]
    assert params["steps"] == 33
    assert params["sampler"] == "dpmpp_2m"
    assert params["negative"] == "blurry"
    assert params["cfg"] == 7.0  # untouched knobs keep the workflow's value


def test_a_size_the_workflow_cannot_set_is_not_said_of_the_images(tmp_path, monkeypatch):
    graph = copy.deepcopy(WORKFLOW)
    graph["10"] = {"class_type": "LoadImage", "inputs": {"image": "fox.png"}}
    graph["11"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["4", 2]}}
    graph["3"]["inputs"]["latent_image"] = ["11", 0]
    graph["7"] = {
        "class_type": "TextEncodeQwenImageEditPlus",
        "inputs": {"prompt": "blurry", "clip": ["4", 1]},
    }
    monkeypatch.setitem(globals(), "WORKFLOW", graph)
    stage = GenerateStage(tmp_path / "project")
    answer = stage.queue(
        FakeComfyClient(),
        workflow_path=_workflow_file(tmp_path),
        prompts=["a red fox"],
        size=(768, 512),
        seed=0,
        seed_strategy="increment",
        seed_scope="image",
        images_per_prompt=1,
        node_map_overrides=None,
    )

    params = stage.images[0]["params"]
    assert (params["width"], params["height"]) == (1, 1)  # the file's own size
    assert params["negative"] == "blurry"  # read from the encoder's ``prompt`` widget
    assert answer["skipped"] == ["size"]


def test_held_images_are_written_to_an_index_with_project_relative_paths(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path)

    indexed = json.loads(
        (tmp_path / "project" / ".asset-workbench" / "images.json").read_text(encoding="utf-8")
    )
    assert len(indexed) == 1
    assert indexed[0]["id"] == stage.images[0]["id"]
    assert indexed[0]["params"]["steps"] == 20
    assert indexed[0]["file"].startswith("renders/run-")  # relative, so the folder can move


def test_a_new_stage_on_the_same_folder_restores_the_images_with_their_ids_and_params(tmp_path):
    first = GenerateStage(tmp_path / "project")
    _queue(first, tmp_path, overrides={"3": {"steps": 33}})

    again = GenerateStage(tmp_path / "project")

    assert [i["id"] for i in again.images] == [i["id"] for i in first.images]
    assert again.images[0]["params"]["steps"] == 33
    assert again.images[0]["file"] == first.images[0]["file"]  # absolute again, for the routes


def test_each_run_renders_into_its_own_folder_so_the_last_run_is_not_overwritten(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path)
    _queue(stage, tmp_path)

    first, second = (Path(i["file"]) for i in stage.images)
    assert first.parent != second.parent
    assert first.is_file() and second.is_file()


def test_an_indexed_image_whose_file_is_gone_is_skipped_on_load_but_stays_in_the_index(tmp_path):
    first = GenerateStage(tmp_path / "project")
    _queue(first, tmp_path)
    Path(first.images[0]["file"]).unlink()

    again = GenerateStage(tmp_path / "project")

    assert again.images == []
    assert len(json.loads(again.index_path.read_text(encoding="utf-8"))) == 1


def test_the_index_keeps_only_the_newest_images(tmp_path, monkeypatch):
    monkeypatch.setattr("asset_workbench.features.make.generate_stage.MAX_IMAGES", 2)
    stage = GenerateStage(tmp_path / "project")
    for _ in range(3):
        _queue(stage, tmp_path)

    assert len(stage.images) == 2
    assert len(json.loads(stage.index_path.read_text(encoding="utf-8"))) == 2


def test_an_unknown_image_id_is_a_key_error(tmp_path):
    import pytest

    stage = GenerateStage(tmp_path / "project")
    with pytest.raises(KeyError):
        stage.image("nope")


def test_marking_images_stars_and_tags_them_and_survives_a_new_stage(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path)
    image_id = stage.images[0]["id"]

    updated = stage.mark([image_id], starred=True, add_tags=["Frost", "pose"])

    assert updated[0]["starred"] is True
    assert updated[0]["tags"] == ["frost", "pose"]
    again = GenerateStage(tmp_path / "project")
    assert again.images[0]["starred"] is True
    # The tags are the render's assets row's, not images.json's.
    assert again.tags_of([image_id]) == {image_id: ["frost", "pose"]}
    index = tmp_path / "project" / ".asset-workbench" / "images.json"
    assert all("tags" not in row for row in json.loads(index.read_text(encoding="utf-8")))


def test_a_bad_tag_or_unknown_id_marks_nothing(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path)
    image_id = stage.images[0]["id"]

    with pytest.raises(ValueError):
        stage.mark([image_id], starred=True, add_tags=["x" * 30])
    with pytest.raises(KeyError):
        stage.mark([image_id, "nope"], starred=True)

    assert stage.images[0]["starred"] is False


def test_deleting_images_drops_them_and_their_files_and_survives_a_new_stage(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path, prompts=["a red fox", "a grey fox"])
    gone, stays = stage.images[0], stage.images[1]

    assert stage.delete([gone["id"]]) == []

    assert not Path(gone["file"]).exists()
    assert Path(stays["file"]).is_file()
    assert gone["id"] not in {i["id"] for i in stage.images}
    again = GenerateStage(tmp_path / "project")
    assert gone["id"] not in {i["id"] for i in again.images}
    assert stays["id"] in {i["id"] for i in again.images}


def test_an_unknown_id_deletes_nothing(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path)
    before = [i["id"] for i in stage.images]

    with pytest.raises(KeyError):
        stage.delete([before[0], "nope"])

    assert [i["id"] for i in stage.images] == before
    assert all(Path(i["file"]).is_file() for i in stage.images)


def test_a_file_that_cannot_be_deleted_is_reported_and_its_entry_still_goes(tmp_path, monkeypatch):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path)
    stuck = stage.images[0]

    def refuse(self, missing_ok=False):
        raise PermissionError("in use")

    monkeypatch.setattr(Path, "unlink", refuse)
    assert stage.delete([stuck["id"]]) == [stuck["file"]]
    assert stuck["id"] not in {i["id"] for i in stage.images}


def test_an_index_written_before_marks_existed_loads_as_unmarked(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    _queue(stage, tmp_path)
    index = tmp_path / "project" / ".asset-workbench" / "images.json"
    rows = json.loads(index.read_text(encoding="utf-8"))
    for row in rows:
        row.pop("starred", None)
        row.pop("tags", None)
    index.write_text(json.dumps(rows), encoding="utf-8")

    again = GenerateStage(tmp_path / "project")

    assert again.images[0]["starred"] is False
    assert again.with_tags(again.images)[0]["tags"] == []


def test_a_render_that_fails_outright_forgets_the_previous_runs_failures(tmp_path):
    stage = GenerateStage(tmp_path / "project")
    stage._last_run = {"image_ids": [], "failed": [{"prompt": "stale"}], "stopped": False}

    with pytest.raises(Exception):
        stage.queue(
            FakeComfyClient(),
            workflow_path=tmp_path / "missing.json",
            prompts=["a fox"],
            size=None,
            seed=0,
            seed_strategy="increment",
            seed_scope="image",
            images_per_prompt=1,
            node_map_overrides=None,
        )

    assert stage.payload()["last_run"] is None
