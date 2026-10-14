from conftest import get_json, post_json


def _rendered(workbench, count=4, per=1):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": count})
    post_json(workbench.base, "/prompts/save", {})
    status, result = post_json(
        workbench.base, "/generate/queue", {"workflow": "flux.json", "images_per_prompt": per}
    )
    assert status == 200, result
    return result["images"]


def _edit(workbench, index, text):
    rows = get_json(workbench.base, "/prompts.json")["prompts"]
    rows[index] = {**rows[index], "prompt": text}
    status, _ = post_json(workbench.base, "/prompts/edit", {"prompts": rows})
    assert status == 200


def test_every_prompt_is_current_right_after_a_full_render(workbench):
    _rendered(workbench, count=4)

    data = get_json(workbench.base, "/generate/coverage.json")

    assert {row["state"] for row in data["prompts"]} == {"current"}
    assert (data["changed"], data["never"], data["moved"]) == (0, 0, False)
    assert data["recipe"]["workflow"] == "flux.json"


def test_an_edited_prompt_is_reported_as_changed_and_keeps_its_earlier_images(workbench):
    _rendered(workbench, count=4)
    _edit(workbench, 2, "a deer with silver fur")

    data = get_json(workbench.base, "/generate/coverage.json")

    row = data["prompts"][2]
    assert (row["state"], row["count"], row["earlier"]) == ("edited", 0, 1)
    assert data["changed"] == 1
    assert data["moved"] is False  # new words, not a prompt that moved


def test_a_prompt_added_after_rendering_has_never_been_rendered(workbench):
    _rendered(workbench, count=2)
    rows = get_json(workbench.base, "/prompts.json")["prompts"]
    post_json(workbench.base, "/prompts/edit", {"prompts": rows + [{"prompt": "a brand new deer"}]})

    data = get_json(workbench.base, "/generate/coverage.json")

    assert [row["state"] for row in data["prompts"]][-1] == "never"
    assert data["never"] == 1


def test_swapping_two_prompts_is_reported_as_moved(workbench):
    _rendered(workbench, count=3)
    rows = get_json(workbench.base, "/prompts.json")["prompts"]
    rows[0], rows[1] = rows[1], rows[0]
    post_json(workbench.base, "/prompts/edit", {"prompts": rows})

    data = get_json(workbench.base, "/generate/coverage.json")

    assert data["moved"] is True
    assert [row["state"] for row in data["prompts"]][:2] == ["edited", "edited"]


def test_rendering_only_some_prompts_adds_images_under_just_those(workbench):
    before = _rendered(workbench, count=4)

    status, result = post_json(
        workbench.base, "/generate/prompts", {"indices": [1, 3], "count": 2}
    )

    assert status == 200, result
    after = get_json(workbench.base, "/generate/images.json")["images"]
    added = [image for image in after if image["id"] in set(result["run_image_ids"])]
    assert len(after) == len(before) + 4
    assert sorted({image["prompt_index"] for image in added}) == [1, 3]
    assert len({image["seed"] for image in added}) == 4


def test_rendering_an_edited_prompt_uses_its_new_text_and_makes_it_current(workbench):
    _rendered(workbench, count=3)
    _edit(workbench, 1, "a deer in the snow")

    status, result = post_json(workbench.base, "/generate/prompts", {"indices": [1]})

    assert status == 200, result
    made = [i for i in result["images"] if i["id"] in set(result["run_image_ids"])]
    assert [i["prompt"] for i in made] == ["a deer in the snow"]
    data = get_json(workbench.base, "/generate/coverage.json")
    assert data["prompts"][1]["state"] == "current"
    assert data["prompts"][1]["earlier"] == 1


def test_rendering_some_prompts_keeps_the_images_per_prompt_of_the_full_render(workbench):
    _rendered(workbench, count=2, per=3)
    post_json(workbench.base, "/generate/prompts", {"indices": [0]})

    assert get_json(workbench.base, "/generate/coverage.json")["recipe"]["images_per_prompt"] == 3


def test_rendering_some_prompts_is_refused_before_anything_has_been_rendered(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(workbench.base, "/prompts/save", {})

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [0]})

    assert status == 400
    assert "render once" in data["error"]


def test_rendering_a_prompt_that_is_not_in_the_list_is_refused(workbench):
    _rendered(workbench, count=2)
    total = len(get_json(workbench.base, "/prompts.json")["prompts"])

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [total]})

    assert status == 400
    assert f"prompt {total + 1}" in data["error"]


def test_rendering_some_prompts_wants_at_least_one_and_at_most_sixteen_each(workbench):
    _rendered(workbench, count=2)

    for body in ({"indices": []}, {"indices": [0], "count": 0}, {"indices": [0], "count": 17}):
        status, _ = post_json(workbench.base, "/generate/prompts", body)
        assert status == 400


def _import(workbench, tmp_path, name, graph):
    import json

    path = tmp_path / name
    path.write_text(json.dumps(graph), encoding="utf-8")
    post_json(workbench.base, "/generate/import", {"path": str(path), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": f"project:{name}"}, method="PUT")


def test_a_row_render_after_the_pipeline_changed_renders_with_the_chosen_one(workbench, tmp_path):
    from conftest import WORKFLOW

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json", "size": "640x640"})
    _import(workbench, tmp_path, "other.json", WORKFLOW)

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [0]})

    assert status == 200 and len(data["run_image_ids"]) == 1
    recipe = get_json(workbench.base, "/generate/coverage.json")["recipe"]
    # The old recipe's size belonged to flux; the chosen pipeline renders with its own.
    assert recipe["workflow"] == "project:other.json" and recipe["size"] is None


def _start_frame_workflow():
    import json

    from conftest import WORKFLOW

    graph = json.loads(json.dumps(WORKFLOW))
    graph["10"] = {"class_type": "LoadImage", "inputs": {"image": "start.png"}, "_meta": {"title": "start frame"}}
    return graph


def test_a_row_render_on_a_picture_pipeline_starts_from_the_prompt_s_own_picture(workbench, tmp_path):
    from conftest import FakeComfyClient

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    picture = made["images"][2]["id"]
    _, written = post_json(workbench.base, "/prompts/from-sources", {"render_ids": [picture]})
    _import(workbench, tmp_path, "i2v.json", _start_frame_workflow())
    clients = []
    workbench.fakes.comfy = lambda: clients.append(FakeComfyClient()) or clients[-1]

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [0]})

    assert status == 200, data
    assert clients[-1].uploads[0][0].startswith(f"asset-workbench-{picture}")


def test_a_row_render_on_a_picture_pipeline_names_the_prompt_with_no_picture(workbench, tmp_path):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    _import(workbench, tmp_path, "i2v.json", _start_frame_workflow())

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [1]})

    assert status == 400
    assert "i2v starts from a picture, and prompt 02 has none of its own" in data["error"]


def test_a_row_render_reuses_the_recipe_of_the_chosen_pipeline(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    post_json(workbench.base, "/generate/queue", {"workflow": "global:flux.json"})

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [0]})

    assert status == 200 and len(data["run_image_ids"]) == 1
