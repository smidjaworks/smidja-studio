"""An asset rendered again with another seed (``POST /generate/again``): asked as it was, for a
generate render, an edit and a kept copy, and what cannot be asked again."""

import time

from conftest import get_json, post_json, render

from make.test_frame_edit import _edit
from make.test_source_images import _img2img


def _images(workbench):
    return {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}


def _again(workbench, **body):
    """The one image an again made, once the line is done with it."""
    status, answer = post_json(workbench.base, "/generate/again", body)
    assert status == 200, answer
    entry_id = answer["render"]["id"]
    for _ in range(200):
        entries = get_json(workbench.base, "/renders")["entries"]
        entry = next(e for e in entries if e["id"] == entry_id)
        if entry["state"] not in ("waiting", "running"):
            break
        time.sleep(0.05)
    assert entry["state"] == "done", entry["error"]
    (made,) = entry["result"]["run_image_ids"]
    return _images(workbench)[made]


def test_a_generate_render_is_asked_as_it_was_and_the_projects_own_settings_stay(workbench):
    first = render(workbench, count=2, size="640x512", overrides={"3": {"steps": 12}})[1]
    render(workbench, count=1, size="320x320")
    before = get_json(workbench.base, "/generate/images.json")["last_run"]
    recipe = get_json(workbench.base, "/generate/coverage.json")["recipe"]

    made = _again(workbench, render=first["id"], seed=4242)

    assert made["seed"] == 4242
    for same in ("prompt", "prompt_index", "tab"):
        assert made.get(same) == first.get(same)
    assert made["params"]["made_with"] == first["params"]["made_with"]
    assert get_json(workbench.base, "/generate/images.json")["last_run"] == before
    assert get_json(workbench.base, "/generate/coverage.json")["recipe"] == recipe


def test_the_words_can_be_changed(workbench):
    first = render(workbench, count=1)[0]
    made = _again(workbench, render=first["id"], seed=7, prompt="a red deer")
    assert (made["prompt"], made["seed"]) == ("a red deer", 7)


def test_an_edit_is_made_of_the_same_picture_and_keeps_who_asked(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = _img2img(workbench, tmp_path)
    done = _edit(
        workbench,
        workflow=ref,
        images=[first["id"]],
        instruction="seen from behind",
        maker="view",
        max_side=512,
        tags=["rotate", "back"],
    )
    edit = _images(workbench)[done["result"]["run_image_ids"][0]]

    made = _again(workbench, render=edit["id"], seed=99)

    assert (made["seed"], made["prompt"]) == (99, "seen from behind")
    assert made["edit"]["image"] == first["id"]
    assert made["label"] == edit["label"]
    assert made["params"]["made_with"] == edit["params"]["made_with"]
    assert {"rotate", "back"} <= set(made["tags"])


def test_its_job_is_filed_beside_its_asset_and_says_what_it_renders(workbench):
    # TODO canvas 2026-12-19, 4: asked while another tab is open, it is filed in the tab of the
    # prompt it is under, and its entry says its pipeline, words and asset for the jobs page.
    first = render(workbench, count=1)[0]
    assert post_json(workbench.base, "/generate/tabs", {"start": "blank"})[0] == 200

    status, answer = post_json(
        workbench.base,
        "/generate/again",
        {"render": first["id"], "seed": 3, "prompt": "a red deer"},
    )

    assert status == 200, answer
    entry = answer["render"]
    assert entry["tab"] == (first.get("tab") or "1")
    assert entry["again"] == {
        "pipeline": first["params"]["made_with"]["workflow"],
        "words": "a red deer",
        "library": None,
        "render": first["id"],
    }
    listed = next(
        e for e in get_json(workbench.base, "/renders")["entries"] if e["id"] == entry["id"]
    )
    assert listed["again"]["words"] == "a red deer"


def test_a_plain_render_is_no_again(workbench):
    render(workbench, count=1)
    assert all("again" not in e for e in get_json(workbench.base, "/renders")["entries"])


def test_a_kept_copy_is_asked_again_too(workbench):
    first = render(workbench, count=1, size="640x512")[0]
    keep = {"ids": [first["id"]], "state": "kept"}
    assert post_json(workbench.base, "/assets/state", keep)[0] == 200
    entry = get_json(workbench.base, "/library.json")["entries"][0]

    made = _again(workbench, library=entry["id"], seed=5)

    assert made["params"]["made_with"]["size"] == "640x512" and made["prompt"] == first["prompt"]
    # Its job leads back to the kept copy it is one more of.
    asked = [e for e in get_json(workbench.base, "/renders")["entries"] if "again" in e]
    assert asked[-1]["again"]["library"] == entry["id"]


def test_what_cannot_be_asked_again_says_why(workbench, tmp_path):
    first = render(workbench, count=1)[0]
    ref = _img2img(workbench, tmp_path)
    done = _edit(workbench, workflow=ref, images=[first["id"]], instruction="in red")
    edit = done["result"]["run_image_ids"][0]
    assert post_json(workbench.base, "/generate/delete", {"ids": [first["id"]]})[0] == 200

    status, refused = post_json(workbench.base, "/generate/again", {"render": edit, "seed": 1})
    assert (status, refused["code"]) == (404, "again.picture_gone")
    status, refused = post_json(workbench.base, "/generate/again", {"seed": 1})
    assert (status, refused["code"]) == (400, "variant.choose_one")
