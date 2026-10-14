from conftest import get_json, post_json

from asset_workbench.generate_stage import GenerateStage


def _render(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 4})
    post_json(workbench.base, "/prompts/save", {})
    status, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, rendered
    return rendered["images"]


def test_more_like_this_is_refused_before_anything_has_been_rendered(workbench):
    status, data = post_json(workbench.base, "/generate/more", {"image_id": "nope", "count": 4})
    assert status == 400
    assert "render once" in data["error"]


def test_more_like_this_adds_images_under_the_same_prompt_with_new_seeds(workbench):
    images = _render(workbench)
    source = images[2]

    status, result = post_json(
        workbench.base, "/generate/more", {"image_id": source["id"], "count": 3}
    )
    assert status == 200, result

    after = get_json(workbench.base, "/generate/images.json")["images"]
    added = [image for image in after if image["id"] in set(result["run_image_ids"])]
    assert len(after) == len(images) + 3
    assert len(added) == 3
    assert {image["prompt_index"] for image in added} == {source["prompt_index"]}
    assert {image["prompt"] for image in added} == {source["prompt"]}
    assert len({image["seed"] for image in added}) == 3  # each its own seed


def test_more_like_this_renders_the_way_the_last_render_did(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(
        workbench.base, "/generate/queue", {"workflow": "flux.json", "size": "512x512"}
    )
    source = rendered["images"][0]

    _, result = post_json(workbench.base, "/generate/more", {"image_id": source["id"], "count": 1})

    made = next(i for i in result["images"] if i["id"] == result["run_image_ids"][0])
    assert (made["params"]["width"], made["params"]["height"]) == (512, 512)


def test_more_like_this_for_an_unknown_image_is_a_404(workbench):
    _render(workbench)
    status, _ = post_json(workbench.base, "/generate/more", {"image_id": "ghost", "count": 2})
    assert status == 404


def test_more_like_this_wants_between_one_and_sixteen_images(workbench):
    images = _render(workbench)
    for count in (0, 17):
        status, _ = post_json(
            workbench.base, "/generate/more", {"image_id": images[0]["id"], "count": count}
        )
        assert status == 400


def test_the_render_recipe_survives_a_restart(tmp_path):
    stage = GenerateStage(tmp_path)
    assert stage.recipe is None
    stage.save_recipe({"workflow": "flux.json", "size": "768x768", "overrides": {"3": {"steps": 20}}})
    assert GenerateStage(tmp_path).recipe["overrides"] == {"3": {"steps": 20}}


def test_a_damaged_recipe_reads_as_no_recipe(tmp_path):
    stage = GenerateStage(tmp_path)
    stage.renders_dir.mkdir()
    stage.recipe_path.parent.mkdir(parents=True, exist_ok=True)
    stage.recipe_path.write_text("{not json", encoding="utf-8")
    assert stage.recipe is None


def test_a_render_refused_as_busy_leaves_the_running_renders_recipe_alone(tmp_path):
    import pytest

    from asset_workbench.generate_stage import Busy

    stage = GenerateStage(tmp_path)
    stage.save_recipe({"workflow": "running.json", "size": "512x512"})
    stage._rendering.acquire()  # a render holds the project
    try:
        with pytest.raises(Busy):
            stage.queue(None, workflow_path=None, prompts=[], size=None, seed=0, seed_strategy="increment",
                        seed_scope="image", images_per_prompt=1, node_map_overrides=None,
                        recipe={"workflow": "refused.json"})
        with pytest.raises(Busy):
            stage.retry(None, workflow_path=None, items=[], size=None, node_map_overrides=None,
                        recipe={"workflow": "refused.json"})
    finally:
        stage._rendering.release()

    assert stage.recipe == {"workflow": "running.json", "size": "512x512"}
