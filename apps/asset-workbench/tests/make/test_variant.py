"""A variant of a picture (assets › a variant…): the prompt that made it is found again, through
an edit's result too; the variant is an edit render whose instruction is the whole prompt; and
the writer drafts a varied prompt without touching the batch."""

import urllib.error

import pytest
from conftest import get_json, post_json, render

from make.test_frame_edit import _edit
from make.test_source_images import _img2img


def _images(workbench):
    return {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}


def _own(workbench, query):
    return get_json(workbench.base, "/generate/own-prompt?" + query)


def test_a_variant_is_named_and_keeps_its_whole_prompt(workbench, tmp_path):
    first = render(workbench)[0]
    ref = _img2img(workbench, tmp_path)
    words = first["prompt"] + ", covered in snow"

    done = _edit(
        workbench,
        workflow=ref,
        images=[first["id"]],
        instruction=words,
        variant=True,
        tags=["variant"],
    )

    assert done["state"] == "done", done
    made = _images(workbench)[done["result"]["run_image_ids"][0]]
    assert made["label"].endswith(" · variant") and made["tags"] == ["variant"]
    assert made["prompt"] == words
    assert made["edit"] == {"image": first["id"], "instruction": words, "variant": True}
    # Its row in assets says so too, and the run it came in: the assets group it under its picture.
    row = next(
        entry
        for entry in get_json(workbench.base, "/assets.json?rows=full&q=state:review")["entries"]
        if entry.get("render_id") == made["id"]
    )
    assert row["edit"] == made["edit"] and row["run"].startswith("run-")
    # Its prompt is its own: a variant of the variant starts from it.
    assert _own(workbench, "render=" + made["id"]) == {"prompt": words, "origin": "own"}
    assert _own(workbench, "render=" + first["id"]) == {"prompt": first["prompt"], "origin": "own"}


def test_an_edits_result_answers_the_prompt_of_what_it_was_edited_from(workbench, tmp_path):
    first = render(workbench)[0]
    ref = _img2img(workbench, tmp_path)

    done = _edit(workbench, workflow=ref, images=[first["id"]], instruction="seen from behind")
    edited = _images(workbench)[done["result"]["run_image_ids"][0]]
    again = _edit(workbench, workflow=ref, images=[edited["id"]], instruction="holding a staff")
    twice = _images(workbench)[again["result"]["run_image_ids"][0]]

    assert edited["prompt"] == "seen from behind"
    assert edited["edit"]["prompt"] == first["prompt"]
    assert twice["edit"]["prompt"] == first["prompt"]
    for image in (edited, twice):
        assert _own(workbench, "render=" + image["id"]) == {
            "prompt": first["prompt"],
            "origin": "source",
        }


def test_a_kept_pictures_prompt_is_found_by_its_library_entry(workbench):
    image = render(workbench)[0]
    keep = {"ids": [image["id"]], "state": "kept"}
    assert post_json(workbench.base, "/assets/state", keep)[0] == 200
    entry = get_json(workbench.base, "/library.json")["entries"][0]

    assert _own(workbench, "library=" + entry["id"]) == {"prompt": image["prompt"], "origin": "own"}


def test_own_prompt_wants_one_picture_that_is_there(workbench):
    for query, status in (("", 400), ("render=a&library=b", 400), ("render=nope", 404)):
        with pytest.raises(urllib.error.HTTPError) as refused:
            _own(workbench, query)
        assert refused.value.code == status, query
    with pytest.raises(urllib.error.HTTPError) as refused:
        _own(workbench, "library=nope")
    assert refused.value.code == 404


def test_the_writer_drafts_a_variants_prompt_without_touching_the_batch(workbench):
    render(workbench)
    before = get_json(workbench.base, "/prompts.json")["prompts"]

    status, made = post_json(workbench.base, "/prompts/variant", {"prompt": "a mossy brick tile"})

    assert status == 200, made
    assert made["prompt"] and set(made) == {"label", "prompt"}
    assert get_json(workbench.base, "/prompts.json")["prompts"] == before
    assert post_json(workbench.base, "/prompts/variant", {"prompt": ""})[0] == 400
    status, refused = post_json(workbench.base, "/prompts/variant", {"prompt": "   "})
    assert status == 400 and refused["code"] == "variant.no_prompt"
