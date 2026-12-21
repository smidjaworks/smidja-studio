"""A generate tab takes an asset's settings (``POST /generate/tabs/{id}/settings``, "more like
this"): the size, the changed knobs and the pictures it was made with, never its seed; and a row's
own picture is what its render starts from, whatever the tab rendered last."""

from conftest import get_json, post_json, render

from make.test_source_images import _first_image, _img2img


def _recipe(workbench) -> dict | None:
    return get_json(workbench.base, "/generate/coverage.json")["recipe"]


def _images(workbench) -> dict[str, dict]:
    return {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}


def _from_picture(workbench, ref: str, picture: str) -> dict:
    """A render of the img2img pipeline, 12 steps, started from ``picture``."""
    body = {"workflow": ref, "sources": {"10": picture}, "overrides": {"3": {"steps": 12}}}
    status, made = post_json(workbench.base, "/generate/queue", body)
    assert status == 200, made
    return _images(workbench)[made["run_image_ids"][0]]


def test_a_new_tab_takes_the_size_the_knobs_and_the_pictures(workbench, tmp_path):
    picture = _first_image(workbench)
    ref = _img2img(workbench, tmp_path)
    asset = _from_picture(workbench, ref, picture)
    _, tabs = post_json(workbench.base, "/generate/tabs", {"start": "blank", "pipeline": ref})
    assert _recipe(workbench) is None

    status, answer = post_json(
        workbench.base, f"/generate/tabs/{tabs['active']}/settings", {"render": asset["id"]}
    )

    assert (status, answer) == (200, {"taken": True, "size": None})
    recipe = _recipe(workbench)
    assert recipe["workflow"] == ref and recipe["from_asset"] is True
    assert recipe["overrides"] == {"3": {"steps": 12}}
    assert recipe["sources"] == {"10": picture}


def test_the_size_goes_along_and_a_render_from_generate_makes_the_settings_the_tabs_own(workbench):
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    asset = render(workbench, count=1, size="640x512")[0]
    render(workbench, count=1, size="320x320")

    _, answer = post_json(workbench.base, "/generate/tabs/1/settings", {"render": asset["id"]})
    assert answer == {"taken": True, "size": "640x512"}
    assert _recipe(workbench)["size"] == "640x512"

    render(workbench, count=1, size="320x320")
    assert "from_asset" not in _recipe(workbench)


def test_an_asset_that_does_not_say_leaves_the_tab_as_it_was(workbench):
    render(workbench, count=1, size="320x320")
    before = _recipe(workbench)
    status, _ = post_json(workbench.base, "/generate/tabs/1/settings", {"render": "nope"})
    assert status == 404
    assert post_json(workbench.base, "/generate/tabs/1/settings", {})[0] == 400
    assert _recipe(workbench) == before


def test_a_row_starts_from_its_own_picture_not_the_one_rendered_last(workbench, tmp_path):
    first = _first_image(workbench)
    other = next(i for i in _images(workbench) if i != first)
    ref = _img2img(workbench, tmp_path)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": ref}, method="PUT")
    _from_picture(workbench, ref, first)
    prompts = get_json(workbench.base, "/prompts.json")["prompts"]
    row = {"label": "more", "prompt": "a red deer", "source": {"render_id": other, "prompt": ""}}
    post_json(workbench.base, "/prompts/edit", {"prompts": [*prompts, row]})

    status, made = post_json(workbench.base, "/generate/prompts", {"indices": [len(prompts)]})

    assert status == 200, made
    image = _images(workbench)[made["run_image_ids"][0]]
    assert image["params"]["made_with"]["sources"] == {"10": other}
    # The knobs stay those of the tab's last render.
    assert image["params"]["made_with"]["overrides"] == {"3": {"steps": 12}}
