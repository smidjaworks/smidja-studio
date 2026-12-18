"""What a render was asked with, kept on it (`params.made_with`) so it can be asked again: by
generate, an edit, a retry and a kept copy, and what is said of one from before it was kept."""

import json
import urllib.error

import pytest
from conftest import get_json, post_json, render
from PIL import Image

from asset_workbench.features.make.made_with import made_with_of
from make.test_frame_edit import _edit, _set
from make.test_source_images import _img2img


def _images(workbench):
    return {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}


def _asked(workbench, query):
    return get_json(workbench.base, "/generate/made-with?" + query)


def test_a_generate_render_keeps_its_pipeline_size_and_changed_knobs(workbench):
    knobs = {"3": {"steps": 12}}
    first = render(workbench, count=2, size="640x512", overrides=knobs)[0]

    answer = _asked(workbench, "render=" + first["id"])

    assert answer == {
        "recorded": True,
        "made_with": {
            "v": 1,
            "maker": "generate",
            "workflow": "flux.json",
            "size": "640x512",
            "overrides": knobs,
        },
        "prompt": first["prompt"],
        "lyrics": None,
        "seed": first["seed"],
        "missing": [],
    }


def test_each_render_keeps_the_picture_its_own_prompt_started_from(workbench, tmp_path):
    start = [image["id"] for image in render(workbench)]
    ref = _img2img(workbench, tmp_path)

    body = {"workflow": ref, "images_per_prompt": 1, "sources": {"10": start}}
    status, made = post_json(workbench.base, "/generate/queue", body)

    assert status == 200, made
    new = [_images(workbench)[image_id] for image_id in made["run_image_ids"]]
    kept = [image["params"]["made_with"] for image in new]
    assert [one["sources"] for one in kept] == [{"10": one} for one in start]
    assert {one["workflow"] for one in kept} == {ref}


def test_more_of_a_render_keeps_how_it_was_rendered(workbench):
    first = render(workbench, count=1, size="640x512")[0]

    status, made = post_json(
        workbench.base, "/generate/more", {"image_id": first["id"], "count": 1}
    )

    assert status == 200, made
    more = _images(workbench)[made["run_image_ids"][0]]
    assert more["params"]["made_with"] == first["params"]["made_with"]


def test_an_edit_keeps_its_picture_its_options_and_who_asked(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    # The fake ComfyUI's render is one clear pixel, which has no colour to snap to.
    Image.new("RGBA", (8, 8), (200, 10, 10, 255)).save(first["file"])
    ref = _img2img(workbench, tmp_path)

    done = _edit(
        workbench,
        workflow=ref,
        images=[first["id"]],
        instruction="seen from behind",
        maker="view",
        max_side=512,
        snap=16,
        slots={"10": "picture"},
        skip_enhancer=True,
    )

    assert done["state"] == "done", done["error"]
    made = done["result"]["run_image_ids"][0]
    answer = _asked(workbench, "render=" + made)
    assert answer["made_with"] == {
        "v": 1,
        "maker": "view",
        "workflow": ref,
        "picture": first["id"],
        "slots": {"10": "picture"},
        "max_side": 512,
        "snap": 16,
        "skip_enhancer": True,
    }
    assert (answer["prompt"], answer["missing"]) == ("seen from behind", [])
    # The picture removed since: the render still says what it was, and that it is gone.
    status, _ = post_json(workbench.base, "/generate/delete", {"ids": [first["id"]]})
    assert status == 200
    assert _asked(workbench, "render=" + made)["missing"] == [first["id"]]


def test_an_edit_of_a_frame_keeps_the_frame_and_its_copy(workbench, tmp_path):
    _set(workbench, count=2)
    ref = _img2img(workbench, tmp_path)

    done = _edit(workbench, workflow=ref, set="deer-walk", frames=[1], instruction="in red")

    answer = _asked(workbench, "render=" + done["result"]["run_image_ids"][0])
    made = answer["made_with"]
    assert (made["maker"], made["set"], made["frame"]) == ("frames", "deer-walk", 1)
    assert made["picture"].startswith("ref:") and answer["missing"] == []


def test_a_kept_render_carries_it_into_the_library(workbench):
    image = render(workbench, count=1)[0]
    keep = {"ids": [image["id"]], "state": "kept"}
    assert post_json(workbench.base, "/assets/state", keep)[0] == 200
    entry = get_json(workbench.base, "/library.json")["entries"][0]

    answer = _asked(workbench, "library=" + entry["id"])

    assert answer["recorded"] and answer["made_with"] == image["params"]["made_with"]


def test_it_wants_one_asset_that_is_there(workbench):
    for query, status in (("", 400), ("render=a&library=b", 400), ("render=nope", 404)):
        with pytest.raises(urllib.error.HTTPError) as refused:
            _asked(workbench, query)
        assert refused.value.code == status, query
        assert json.loads(refused.value.read())["code"]


OLD = {"prompt": "in red", "seed": 7, "params": {"workflow": "edit.json"}}


@pytest.mark.parametrize(
    ("entry", "made"),
    [
        (OLD, {"maker": "generate"}),
        ({**OLD, "edit": {"image": "a1"}}, {"maker": "edit", "picture": "a1"}),
        ({**OLD, "edit": {"image": "a1", "variant": True}}, {"maker": "variant", "picture": "a1"}),
        (
            {**OLD, "edit": {"image": "a1"}, "tags": ["fox", "rotate", "back"]},
            {"maker": "view", "picture": "a1"},
        ),
        (
            {**OLD, "edit": {"set": "walk", "frame": 2}},
            {"maker": "frames", "set": "walk", "frame": 2},
        ),
    ],
)
def test_one_from_before_says_what_is_known(entry, made):
    answer = made_with_of(entry, lambda _: False)

    assert not answer["recorded"]
    assert answer["made_with"] == {"v": 1, "workflow": "edit.json", **made}
    assert answer["missing"] == ([made["picture"]] if "picture" in made else [])


def test_a_kept_copy_from_before_asks_the_render_it_is():
    # A clip kept before made_with was: its library entry lost the picture it was made from.
    render = {**OLD, "edit": {"image": "a1"}, "media": "video"}
    answer = made_with_of(OLD, lambda _: True, render)

    assert answer["made_with"] == {
        "v": 1,
        "workflow": "edit.json",
        "maker": "edit",
        "picture": "a1",
    }
    recorded = {**OLD, "params": {"made_with": {"v": 1, "maker": "moves", "workflow": "m.json"}}}
    assert made_with_of(OLD, lambda _: True, recorded)["made_with"]["maker"] == "moves"


def test_a_file_no_pipeline_made_has_none():
    for entry in ({"params": {"width": 8}}, {**OLD, "imported": True}, {}):
        assert made_with_of(entry, lambda _: True)["made_with"] is None
