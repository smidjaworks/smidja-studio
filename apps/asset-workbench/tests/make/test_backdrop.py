"""The background a render is asked for (``features/make/backdrop.py``): an argument whose words are
added as the prompt is sent, never twice and never to the prompt that is kept."""

import io
import json

import pytest
from conftest import MediaComfyClient, capture_comfy, get_json, post_json, render
from PIL import Image

from asset_workbench import backdrops, model_prompts
from asset_workbench.features.make.backdrop import (
    names_backdrop,
    snap_colours,
    still_asked,
    with_backdrop,
)
from asset_workbench.features.make.backgrounds import missed
from asset_workbench.features.make.made_with import backdrop_of
from make.test_again import _again
from make.test_clip_canvas import _rendered
from make.test_frame_edit import _edit
from make.test_h3_pipeline import _h3
from make.test_source_images import _edit_pipeline

ASKED = "on a plain solid magenta (#ff00ff) background, one flat even colour from edge to edge"


def _sent(client) -> str:
    """Everything the last graph sent, as text."""
    return json.dumps(client.graphs[-1])


def _held(workbench, image_id) -> dict:
    images = get_json(workbench.base, "/generate/images.json")["images"]
    return next(image for image in images if image["id"] == image_id)


@pytest.mark.parametrize("prompt", ["a fox on a white background", "a fox, forest backdrop"])
def test_a_prompt_that_names_its_background_is_left_alone(prompt):
    assert names_backdrop(prompt)
    assert with_backdrop(prompt, "magenta", prompts=model_prompts.render) == prompt
    assert still_asked([prompt], "magenta") is None
    assert still_asked([prompt, "a fox"], "magenta") == "magenta"


@pytest.mark.parametrize("backdrop", [None, "none"])
def test_nothing_is_added_when_nothing_is_asked(backdrop):
    assert with_backdrop("a fox.", backdrop, prompts=model_prompts.render) == "a fox."


def test_the_words_are_added_once():
    once = with_backdrop("a fox.", "magenta", prompts=model_prompts.render)
    assert once == f"a fox, {ASKED}"
    assert with_backdrop(once, "magenta", prompts=model_prompts.render) == once


def test_what_a_background_may_be():
    assert backdrops.cleaned(" Magenta ") == "magenta"
    assert backdrops.cleaned("#FF8800") == "#ff8800"
    assert backdrops.cleaned("purple") is None
    assert backdrops.default_of({}) == "magenta"
    assert backdrops.default_of({"render_backdrop": "none"}) == "none"


def test_a_snap_keeps_the_background_among_the_colours():
    assert snap_colours(["#b3262e"], "magenta") == ["#b3262e", "#ff00ff"]
    assert snap_colours(["#b3262e"], "none") == ["#b3262e"]


def test_a_queue_sends_the_words_and_keeps_the_prompt_clean(workbench):
    clients = capture_comfy(workbench)
    made = render(workbench, count=1, backdrop="magenta")[0]
    assert ASKED in _sent(_rendered(clients)[-1])
    held = _held(workbench, made["id"])
    assert "background" not in held["prompt"]
    assert held["params"]["made_with"]["backdrop"] == "magenta"


def test_a_render_from_before_it_was_an_argument_is_made_again_as_it_was(workbench):
    clients = capture_comfy(workbench)
    first = render(workbench, count=1)[0]
    _again(workbench, render=first["id"], seed=7)
    assert all("background" not in json.dumps(c.graphs) for c in _rendered(clients))


def test_again_asks_for_the_same_background(workbench):
    clients = capture_comfy(workbench)
    first = render(workbench, count=1, backdrop="#00ff88")[0]
    _again(workbench, render=first["id"], seed=7)
    assert "(#00ff88) background" in _sent(_rendered(clients)[-1])


@pytest.mark.parametrize(("clip", "says"), [(True, False), (False, True)])
def test_a_row_s_render_asks_for_it_of_a_picture_and_never_of_a_clip(
    workbench, tmp_path, clip, says
):
    start = render(workbench, count=1)[0]["id"]
    if clip:
        _h3(workbench, tmp_path)
        queue = {"workflow": "project:MiniMax_H3.json", "sources": {"114": start}}
    else:
        queue = {"workflow": "flux.json"}
    clients = capture_comfy(workbench, *([MediaComfyClient] if clip else []))
    status, made = post_json(workbench.base, "/generate/queue", queue)
    assert status == 200, made
    row = {"indices": [0], "count": 1, "backdrop": "magenta"}
    status, made = post_json(workbench.base, "/generate/prompts", row)
    assert status == 200, made
    assert (ASKED in _sent(_rendered(clients)[-1])) is says


def test_an_unknown_background_is_refused(workbench):
    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": "flux.json", "backdrop": "purple"}
    )
    assert status == 400 and data["code"] == "render.backdrop_unknown", data


def test_the_setting_is_kept_and_refuses_what_is_no_colour(workbench):
    assert get_json(workbench.base, "/settings.json")["render_backdrop"] == "magenta"
    status, kept = post_json(workbench.base, "/settings", {"render_backdrop": "#FFAA00"})
    assert status == 200 and kept["render_backdrop"] == "#ffaa00"
    status, data = post_json(workbench.base, "/settings", {"render_backdrop": "purple"})
    assert status == 400 and data["code"] == "settings.backdrop_unknown", data


def test_a_see_through_picture_is_edited_on_the_background(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    picture = Image.new("RGBA", (40, 24), (0, 0, 0, 0))
    picture.paste((200, 10, 10, 255), (10, 5, 30, 20))
    picture.save(first["file"])
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    done = _edit(
        workbench, workflow=ref, images=[first["id"]], instruction="a hat", backdrop="magenta"
    )

    assert done["state"] == "done", done
    client = _rendered(clients)[-1]
    sent = [Image.open(io.BytesIO(data)).convert("RGBA") for _, data in client.uploads]
    filled = [one for one in sent if one.size == (40, 24)]
    assert filled and filled[0].getpixel((0, 0)) == (255, 0, 255, 255)
    assert filled[0].getpixel((15, 10)) == (200, 10, 10, 255)
    assert ASKED in _sent(client)


def test_a_flat_background_of_another_colour_is_missed():
    white = {"busy": False, "off": 0.0, "colour": "#fafafa"}
    assert missed(white, "magenta") and not missed(white, "white")
    assert not missed(white, None) and not missed(white, "none")
    assert not missed({**white, "busy": True}, "magenta")
    assert not missed({**white, "colour": "#e020d8"}, "magenta")


def test_what_a_render_was_asked_for_is_nothing_when_its_prompt_names_one():
    params = {"made_with": {"kind": "generate", "backdrop": "magenta"}}
    assert backdrop_of({"prompt": "a fox", "params": params}) == "magenta"
    assert backdrop_of({"prompt": "a fox, forest background", "params": params}) is None
    assert backdrop_of({"prompt": "a fox"}) is None


def test_the_check_says_which_renders_missed_it(workbench):
    made = render(workbench, count=2, backdrop="magenta")[:2]
    Image.new("RGB", (64, 64), (250, 250, 250)).save(made[0]["file"])
    Image.new("RGB", (64, 64), (250, 5, 245)).save(made[1]["file"])
    found = get_json(workbench.base, "/generate/backgrounds.json")["backgrounds"]
    assert [found[one["id"]]["missed"] for one in made] == [True, False]
