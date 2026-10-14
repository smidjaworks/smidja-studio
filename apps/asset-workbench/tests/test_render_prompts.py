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


def test_a_row_render_refuses_to_reuse_a_recipe_from_a_pipeline_no_longer_chosen(workbench, tmp_path):
    import json

    from conftest import WORKFLOW

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    other = tmp_path / "clip.json"
    other.write_text(json.dumps(WORKFLOW), encoding="utf-8")
    post_json(workbench.base, "/generate/import", {"path": str(other), "scope": "project"})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "project:clip.json"}, method="PUT")

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [0]})
    more, again = post_json(workbench.base, "/generate/more",
                            {"image_id": get_json(workbench.base, "/generate/images.json")["images"][0]["id"]})

    assert status == 400 and "the last render here used flux, but this project now renders with clip" in data["error"]
    assert more == 400 and "now renders with clip" in again["error"]


def test_a_row_render_reuses_the_recipe_of_the_chosen_pipeline(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    post_json(workbench.base, "/generate/queue", {"workflow": "global:flux.json"})

    status, data = post_json(workbench.base, "/generate/prompts", {"indices": [0]})

    assert status == 200 and len(data["run_image_ids"]) == 1
