"""Frames of a set through an edit pipeline (this set ▾ › edit with a pipeline…): every picture the
workflow takes is the frame, the instruction is the prompt, each frame is rendered with the same
seeds, and what comes back is held under no prompt, as edited from the set."""

import json
from io import BytesIO
from pathlib import Path

import pytest
from conftest import capture_comfy, get_json, post_json, render, until
from PIL import Image

from make.test_render_queue import _ended, _entry, cut_off_at
from make.test_source_images import _img2img


def _set(workbench, count=3):
    ids = [image["id"] for image in render(workbench)[:count]]
    status, built = post_json(
        workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"}
    )
    assert status == 200, built
    return built


def _edit(workbench, **body):
    status, data = post_json(workbench.base, "/renders", {"kind": "edit", "body": body})
    assert status == 200, data
    return _ended(workbench, data["render"]["id"])


def test_each_frame_is_sent_with_the_same_seeds_and_held_as_an_edit_of_the_set(workbench, tmp_path):
    _set(workbench)
    ref = _img2img(workbench, tmp_path)
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    clients = capture_comfy(workbench)

    done = _edit(
        workbench,
        workflow=ref,
        set="deer-walk",
        frames=[2, 0],
        instruction=" seen from behind ",
        seeds=2,
        seed=40,
    )

    assert done["state"] == "done", done
    made = done["result"]["run_image_ids"]
    assert len(made) == 4
    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert len(images) == before + 4
    edits = [images[i] for i in made]
    assert [(e["edit"]["frame"], e["seed"]) for e in edits] == [(2, 40), (2, 41), (0, 40), (0, 41)]
    assert all(e["prompt_index"] is None and e["prompt"] == "seen from behind" for e in edits)
    assert edits[0]["label"] == "deer-walk · frame 3 · edited"
    assert edits[0]["edit"] == {"set": "deer-walk", "frame": 2, "instruction": "seen from behind"}
    # The frames are kept as references; the fake renders are alike, so they are one picture,
    # uploaded once and fed to every image.
    client = clients[-1]
    assert len(client.uploads) == 1 and client.uploads[0][0].startswith("asset-workbench-ref-")
    assert [g["10"]["inputs"]["image"] for g in client.graphs] == [client.uploads[0][0]] * 4
    # Kept out of the last run, which is still the one the set was built from.
    assert not set(made) & set(
        get_json(workbench.base, "/generate/images.json").get("run_image_ids") or []
    )


def test_an_edit_is_recorded_as_edited_from_its_frame_set(workbench, tmp_path):
    _set(workbench, count=2)
    ref = _img2img(workbench, tmp_path)

    made = _edit(
        workbench, workflow=ref, set="deer-walk", frames=[0], instruction="recolour it red"
    )
    image_id = made["result"]["run_image_ids"][0]

    item = get_json(workbench.base, f"/lineage.json?kind=render&id={image_id}")["item"]
    (parent,) = item["parents"]
    assert parent["role"] == "edited from"
    assert parent["node"]["kind"] == "frameset" and parent["node"]["id"] == "deer-walk"


def test_an_edit_that_cannot_run_is_refused_when_asked(workbench, tmp_path):
    _set(workbench, count=2)
    ref = _img2img(workbench, tmp_path)
    cases = [
        (
            {"workflow": "flux.json", "set": "deer-walk", "frames": [0], "instruction": "x"},
            "takes no picture",
        ),
        (
            {"workflow": ref, "set": "deer-walk", "frames": [5], "instruction": "x"},
            "there is no frame 6",
        ),
        ({"workflow": ref, "set": "deer-walk", "frames": [], "instruction": "x"}, "frames"),
        ({"workflow": ref, "set": "deer-walk", "frames": [0], "instruction": ""}, "instruction"),
        (
            {"workflow": ref, "set": "deer-walk", "frames": [0], "instruction": "x", "seeds": 9},
            "seeds",
        ),
    ]
    for body, said in cases:
        status, data = post_json(workbench.base, "/renders", {"kind": "edit", "body": body})
        assert status == 400 and said in data["message"], (body, data)
    # A set that is not there is missing (404), as it is everywhere else.
    nope = {"workflow": ref, "set": "nope", "frames": [0], "instruction": "x"}
    status, data = post_json(workbench.base, "/renders", {"kind": "edit", "body": nope})
    assert (status, data["code"]) == (404, "frameset.missing")
    assert not [e for e in get_json(workbench.base, "/renders")["entries"] if e["kind"] == "edit"]


def test_an_edit_aimed_at_a_character_gives_it_the_picture_with_no_page_open(workbench, tmp_path):
    # A new variation's picture (catalog › make › a variation…): the server saves it as the render
    # lands, its portrait while it has none and a reference in its gallery either way.
    view = render(workbench)[0]["id"]
    ref = _img2img(workbench, tmp_path)
    _, fox = post_json(workbench.base, "/catalog/characters/save", {"name": "Snow Fox"})
    _, fire = post_json(
        workbench.base, "/catalog/characters/variation", {"base_id": fox["id"], "name": "Fire"}
    )
    status, refused = post_json(
        workbench.base,
        "/renders",
        {
            "kind": "edit",
            "body": {
                "workflow": ref,
                "images": [view],
                "instruction": "x",
                "portrait_of": "nobody",
            },
        },
    )
    assert status == 404 and refused["code"] == "catalog.missing"

    done = _edit(
        workbench, workflow=ref, images=[view], instruction="on fire", portrait_of=fire["id"]
    )

    assert done["state"] == "done", done
    given = done["result"]["portrait_of"]
    assert given["character_id"] == fire["id"] and given["portrait"] is True
    held = next(
        c for c in get_json(workbench.base, "/catalog.json")["characters"] if c["id"] == fire["id"]
    )
    assert held["portrait"]["ref"] == given["picture"]["ref"]
    assert [r["ref"] for r in held["references"]] == [given["picture"]["ref"]]


def _enhanced(workbench, tmp_path):
    """An edit workflow whose prompt goes through an enhancer, behind a switch whose other
    branch is a written text, as in ComfyUI's Qwen-Image 2.1 edit template."""
    ref = _img2img(workbench, tmp_path, name="enhanced.json")
    path = next(
        w["path"]
        for w in get_json(workbench.base, "/generate/workflows")["workflows"]
        if w["ref"] == ref
    )
    graph = json.loads(Path(path).read_text(encoding="utf-8"))
    graph["20"] = {"class_type": "PromptEnhancer", "inputs": {"prompt": "placeholder"}}
    graph["21"] = {
        "class_type": "ComfySwitchNode",
        "inputs": {"switch": True, "on_true": ["20", 0], "on_false": "Replace costumes"},
    }
    graph["6"]["inputs"]["text"] = ["21", 0]
    Path(path).write_text(json.dumps(graph), encoding="utf-8")
    return ref


def test_skip_enhancer_sends_the_instruction_past_the_prompt_enhancer(workbench, tmp_path):
    _set(workbench, count=1)
    ref = _enhanced(workbench, tmp_path)
    entry = next(
        w for w in get_json(workbench.base, "/generate/workflows")["workflows"] if w["ref"] == ref
    )
    assert entry["enhancer"] is True
    clients = capture_comfy(workbench)

    _edit(workbench, workflow=ref, set="deer-walk", frames=[0], instruction="seen from behind")
    _edit(
        workbench,
        workflow=ref,
        set="deer-walk",
        frames=[0],
        instruction="seen from the left",
        skip_enhancer=True,
    )

    kept, skipped = (client.graphs[-1] for client in clients[-2:])
    assert kept["21"]["inputs"]["switch"] is True
    assert kept["20"]["inputs"]["prompt"] == "seen from behind"
    assert kept["21"]["inputs"]["on_false"] == "Replace costumes"
    assert skipped["21"]["inputs"]["switch"] is False
    assert skipped["21"]["inputs"]["on_false"] == "seen from the left"


def test_a_workflow_with_no_enhancer_says_so_and_ignores_skip_enhancer(workbench, tmp_path):
    _set(workbench, count=1)
    ref = _img2img(workbench, tmp_path)
    entry = next(
        w for w in get_json(workbench.base, "/generate/workflows")["workflows"] if w["ref"] == ref
    )
    assert entry["enhancer"] is False

    done = _edit(
        workbench, workflow=ref, set="deer-walk", frames=[0], instruction="red", skip_enhancer=True
    )

    assert done["state"] == "done", done


def test_snap_moves_every_edit_to_the_colours_of_the_first_frame(workbench, tmp_path):
    # The fake ComfyUI's render is one clear pixel, which has no colour to snap to.
    [first] = render(workbench)[:1]
    Image.new("RGBA", (8, 8), (200, 10, 10, 255)).save(first["file"])
    status, built = post_json(
        workbench.base, "/build/frames/build", {"render_ids": [first["id"]], "name": "deer-walk"}
    )
    assert status == 200, built
    ref = _img2img(workbench, tmp_path)

    done = _edit(workbench, workflow=ref, set="deer-walk", frames=[0], instruction="x", snap=4)

    assert done["state"] == "done", done
    assert len(done["result"]["run_image_ids"]) == 1


# ---- pictures instead of frames: a picked view as the start frame of a clip -----------------


def test_held_pictures_go_through_the_workflow_and_each_result_names_its_start_frame(
    workbench, tmp_path
):
    view = render(workbench)[0]["id"]
    ref = _img2img(workbench, tmp_path)

    done = _edit(
        workbench,
        workflow=ref,
        images=[view],
        instruction="she walks away from the camera",
        label="Fox Girl · walk · up",
        tags=["Fox Girl", "walk", "up"],
    )

    assert done["state"] == "done", done
    (clip_id,) = done["result"]["run_image_ids"]
    clip = next(
        i for i in get_json(workbench.base, "/generate/images.json")["images"] if i["id"] == clip_id
    )
    # Its tags are its asset row's, cleaned as every tag is (no longer as the page typed them).
    assert clip["label"] == "Fox Girl · walk · up" and clip["tags"] == ["fox girl", "walk", "up"]
    # An edit's result keeps the prompt that made its picture: a variant of it starts there.
    assert clip["edit"] == {
        "image": view,
        "instruction": "she walks away from the camera",
        "prompt": "a sprite variation 1",
    }
    item = get_json(workbench.base, f"/lineage.json?kind=render&id={clip_id}")["item"]
    assert [p["node"]["id"] for p in item["parents"]] == [view]


def test_renders_edited_from_the_gallery_are_called_after_each_one(workbench, tmp_path):
    # Edit with a pipeline… on renders (canvas G2): each result is `<its render's label> · edited`.
    first, second = render(workbench)[:2]
    ref = _img2img(workbench, tmp_path)

    done = _edit(
        workbench,
        workflow=ref,
        images=[first["id"], second["id"]],
        instruction="the same character holding a staff",
        tags=["edited"],
    )

    assert done["state"] == "done", done
    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    made = [images[i] for i in done["result"]["run_image_ids"]]
    # A render is named by the prompt that made it.
    prompts = get_json(workbench.base, "/prompts.json")["prompts"]
    named = {
        i: next(p["label"] for p in prompts if p["prompt"] == images[i]["prompt"])
        for i in (first["id"], second["id"])
    }
    assert [m["label"] for m in made] == [f"{named[m['edit']['image']]} · edited" for m in made]
    assert {m["edit"]["image"] for m in made} == {first["id"], second["id"]}
    assert all(m["tags"] == ["edited"] for m in made)


# ---- an edit's result carries its picture's tags, then the edit's own words -----------------


def _images(workbench) -> dict:
    return {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}


def _tag(workbench, render_id, tags):
    status, data = post_json(
        workbench.base, "/generate/mark", {"ids": [render_id], "add_tags": tags}
    )
    assert status == 200, data


def _made(workbench, done) -> list[dict]:
    assert done["state"] == "done", done
    images = _images(workbench)
    return [images[i] for i in done["result"]["run_image_ids"]]


@pytest.mark.parametrize(
    "words",
    [
        ["edited"],  # edit with a pipeline… (a variant sends `variant`, a variation `variation`)
        ["rotate", "left", "Snow Fox Noble"],  # rotate…: the side, the character's name
        ["moves", "walk", "Snow Fox Noble"],  # make moves: the move, the character's name
    ],
)
def test_an_edit_keeps_the_tags_of_its_picture_and_adds_its_own_words(workbench, tmp_path, words):
    # The page sends only the edit's words; the server puts the picture's own tags first.
    view = render(workbench)[0]["id"]
    _tag(workbench, view, ["snow fox noble", "winter"])
    ref = _img2img(workbench, tmp_path)

    (made,) = _made(
        workbench, _edit(workbench, workflow=ref, images=[view], instruction="x", tags=words)
    )

    assert made["tags"] == [
        "snow fox noble",
        "winter",
        *[w.lower() for w in words if w.lower() != "snow fox noble"],
    ]
    assert _images(workbench)[view]["tags"] == ["snow fox noble", "winter"]


def test_an_edited_frame_is_the_one_the_set_is_at_with_its_own_render_s_tags(workbench, tmp_path):
    built = _set(workbench)
    _tag(workbench, built["frames"][1]["render_id"], ["second"])
    _tag(workbench, built["frames"][2]["render_id"], ["third"])
    status, picked = post_json(workbench.base, "/build/pick/save", {"indices": [0, 2]})
    assert status == 200, picked
    shown = Image.new("RGB", (8, 8), (200, 40, 40))
    shown.save(Path(picked["output"]) / "frame_002.png")
    ref = _img2img(workbench, tmp_path)
    clients = capture_comfy(workbench)

    (made,) = _made(
        workbench, _edit(workbench, workflow=ref, set="deer-walk", frames=[1], instruction="x")
    )

    assert "third" in made["tags"] and "second" not in made["tags"]
    ((_, sent),) = clients[-1].uploads
    assert Image.open(BytesIO(sent)).convert("RGB").getpixel((4, 4)) == (200, 40, 40)
    outside = {"workflow": ref, "set": "deer-walk", "frames": [2], "instruction": "x"}
    status, refused = post_json(workbench.base, "/renders", {"kind": "edit", "body": outside})
    assert (status, refused["code"]) == (400, "render.no_such_frame")


def test_an_edit_of_an_edit_keeps_what_was_typed_and_not_the_first_edits_words(workbench, tmp_path):
    view = render(workbench)[0]["id"]
    _tag(workbench, view, ["fox"])
    ref = _img2img(workbench, tmp_path)
    (rotated,) = _made(
        workbench,
        _edit(workbench, workflow=ref, images=[view], instruction="x", tags=["rotate", "left"]),
    )

    (again,) = _made(
        workbench,
        _edit(workbench, workflow=ref, images=[rotated["id"]], instruction="y", tags=["edited"]),
    )

    assert rotated["tags"] == ["fox", "rotate", "left"]
    assert again["tags"] == ["fox", "edited"]


def test_an_edit_of_a_kept_library_picture_carries_its_tags(workbench, tmp_path):
    from gallery.test_picture_turn import kept_picture

    entry = kept_picture(workbench)  # imported into the assets tagged `fox`
    status, kept = post_json(workbench.base, "/generate/sources/keep", {"library_id": entry["id"]})
    assert status == 200, kept
    ref = _img2img(workbench, tmp_path)

    (made,) = _made(
        workbench,
        _edit(workbench, workflow=ref, images=[kept["id"]], instruction="x", tags=["variation"]),
    )

    assert made["tags"] == ["fox", "variation"]


def test_an_edit_of_a_frame_carries_the_tags_of_the_render_it_came_from(workbench, tmp_path):
    first, second = (image["id"] for image in render(workbench)[:2])
    _tag(workbench, first, ["deer"])
    status, built = post_json(
        workbench.base, "/build/frames/build", {"render_ids": [first, second], "name": "deer-walk"}
    )
    assert status == 200, built
    ref = _img2img(workbench, tmp_path)

    (made,) = _made(
        workbench, _edit(workbench, workflow=ref, set="deer-walk", frames=[0], instruction="x")
    )

    assert made["tags"] == ["deer"]


def test_a_full_picture_keeps_every_typed_tag_and_the_edit_words_are_left_off(workbench, tmp_path):
    view = render(workbench)[0]["id"]
    typed = [f"t{n}" for n in range(12)]
    _tag(workbench, view, typed)
    ref = _img2img(workbench, tmp_path)

    (made,) = _made(
        workbench,
        _edit(workbench, workflow=ref, images=[view], instruction="x", tags=["rotate", "left"]),
    )

    assert made["tags"] == typed


def test_a_character_name_too_long_to_be_a_tag_is_left_off_and_the_edit_still_runs(
    workbench, tmp_path
):
    view = render(workbench)[0]["id"]
    ref = _img2img(workbench, tmp_path)
    long_name = "Princess Aurelia of the Northern Snows"

    (made,) = _made(
        workbench,
        _edit(workbench, workflow=ref, images=[view], instruction="x", tags=["rotate", long_name]),
    )

    assert made["tags"] == ["rotate"]


def test_an_edit_sends_its_own_words_up_to_the_one_cap_of_12(workbench, tmp_path):
    view = render(workbench)[0]["id"]
    ref = _img2img(workbench, tmp_path)
    words = [f"w{n}" for n in range(12)]

    (made,) = _made(
        workbench, _edit(workbench, workflow=ref, images=[view], instruction="x", tags=words)
    )
    status, data = post_json(
        workbench.base,
        "/renders",
        {
            "kind": "edit",
            "body": {
                "workflow": ref,
                "images": [view],
                "instruction": "x",
                "tags": [*words, "w12"],
            },
        },
    )

    assert made["tags"] == words
    assert status == 400 and data["code"] == "render.field_invalid", data


def test_a_picture_can_be_rotated_from_its_own_seed_above_2_31(workbench, tmp_path):
    # comfy-batch draws random seeds below 2**32, so half the renders have one this high.
    view = render(workbench)[0]["id"]
    ref = _img2img(workbench, tmp_path)

    done = _edit(workbench, workflow=ref, images=[view], instruction="x", seeds=2, seed=2686935444)

    assert done["state"] == "done", done
    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert [images[i]["seed"] for i in done["result"]["run_image_ids"]] == [2686935444, 2686935445]


def test_a_set_and_pictures_are_not_both_sent(workbench, tmp_path):
    _set(workbench, count=1)
    ref = _img2img(workbench, tmp_path)
    cases = [
        (
            {
                "workflow": ref,
                "set": "deer-walk",
                "frames": [0],
                "images": ["x"],
                "instruction": "x",
            },
            "a set and its frames, or images",
        ),
        (
            {"workflow": ref, "set": "deer-walk", "instruction": "x"},
            "a set and its frames, or images",
        ),
        ({"workflow": ref, "images": ["nope"], "instruction": "x"}, "nope is not a picture"),
    ]
    for body, said in cases:
        status, data = post_json(workbench.base, "/renders", {"kind": "edit", "body": body})
        assert status == 400 and said in data["message"], (body, data)


def test_the_writer_drafts_one_motion_prompt_without_touching_the_batch(workbench):
    render(workbench)
    before = get_json(workbench.base, "/prompts.json")["prompts"]

    status, made = post_json(
        workbench.base,
        "/prompts/motion",
        {"still": "a fox girl seen from behind", "note": "walking away from the camera, in place"},
    )

    assert status == 200, made
    assert made["prompt"] and set(made) == {"label", "prompt"}
    assert get_json(workbench.base, "/prompts.json")["prompts"] == before
    assert post_json(workbench.base, "/prompts/motion", {"still": ""})[0] == 400


def test_overrides_patch_the_graph_and_join_the_enhancer_switch(workbench, tmp_path):
    """Make moves asks each move for its own length: the edit body's overrides reach the graph,
    alongside the enhancer's switch when it is skipped."""
    _set(workbench, count=1)
    ref = _enhanced(workbench, tmp_path)
    clients = capture_comfy(workbench)

    _edit(
        workbench,
        workflow=ref,
        set="deer-walk",
        frames=[0],
        instruction="walks in place",
        overrides={"3": {"steps": 7}},
        skip_enhancer=True,
    )

    graph = clients[-1].graphs[-1]
    assert graph["3"]["inputs"]["steps"] == 7
    assert graph["21"]["inputs"]["switch"] is False
    assert graph["21"]["inputs"]["on_false"] == "walks in place"


def test_a_resumed_edit_makes_only_the_rest_and_answers_with_what_it_had_made_too(
    workbench, tmp_path
):
    """What the render line asks of an edit a restart cut off (``RenderQueue.resume_as``): the
    seed it drew, the images that had ended, and the ones they made."""
    _set(workbench)
    ref = _img2img(workbench, tmp_path)
    earlier = get_json(workbench.base, "/generate/images.json")["images"][0]["id"]
    before = len(get_json(workbench.base, "/generate/images.json")["images"])
    events = len(get_json(workbench.base, "/events.json")["events"])

    done = _edit(
        workbench,
        workflow=ref,
        set="deer-walk",
        frames=[2, 0],
        instruction="seen from behind",
        seeds=2,
        seed=40,
        skip=[0, 1],
        made=[earlier],
    )

    assert done["state"] == "done", done
    made = done["result"]["run_image_ids"]
    assert made[0] == earlier and len(made) == 3
    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert len(images) == before + 2
    assert [(images[i]["edit"]["frame"], images[i]["seed"]) for i in made[1:]] == [(0, 40), (0, 41)]
    # The activity log counts what this turn made, not what the turn before the restart did.
    (rendered,) = get_json(workbench.base, "/events.json")["events"][: -events or None]
    assert rendered["kind"] == "rendered" and rendered["image_ids"] == made[1:]


def _resumed_edit(workbench, ref, **body):
    """An edit of two frames cut off at its second image and resumed: its images, as held."""
    cut_off_at(workbench, 2)
    asked = {"workflow": ref, "set": "deer-walk", "frames": [0, 1], "instruction": "x", **body}
    _, data = post_json(workbench.base, "/renders", {"kind": "edit", "body": asked})
    id = data["render"]["id"]
    until(lambda: _entry(workbench, id)["state"] == "interrupted")
    post_json(workbench.base, "/renders/resume", {})
    done = _ended(workbench, id)
    assert done["state"] == "done", done
    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    return [images[i] for i in done["result"]["run_image_ids"]]


def test_a_resumed_edit_links_the_frames_made_before_the_cut_to_their_set(workbench, tmp_path):
    _set(workbench, count=2)

    edits = _resumed_edit(workbench, _img2img(workbench, tmp_path))

    assert len(edits) > 1
    for edit in edits:
        item = get_json(workbench.base, f"/lineage.json?kind=render&id={edit['id']}")["item"]
        assert [p["role"] for p in item["parents"]] == ["edited from"], edit


def test_random_seeds_stay_the_same_for_every_frame_of_a_resumed_edit(workbench, tmp_path):
    _set(workbench, count=2)
    ref = _img2img(workbench, tmp_path)

    edits = _resumed_edit(workbench, ref, seeds=3, seed_strategy="random")

    seeds = {frame: [e["seed"] for e in edits if e["edit"]["frame"] == frame] for frame in (0, 1)}
    assert len(set(seeds[0])) == 3 and seeds[1] == seeds[0]


def test_an_edit_retried_draws_the_random_seed_that_failed_again(workbench, tmp_path):
    _set(workbench, count=2)
    ref = _img2img(workbench, tmp_path)
    capture_comfy(workbench, fail={4})
    first = _edit(
        workbench,
        workflow=ref,
        set="deer-walk",
        frames=[0, 1],
        instruction="x",
        seeds=2,
        seed_strategy="random",
    )
    lost = [i["seed"] for i in first["items"] if i["status"] == "failed"]
    assert len(lost) == 1
    capture_comfy(workbench)

    status, again = post_json(workbench.base, "/agent/tools/retry_render", {"job_id": first["id"]})

    assert status == 200, again
    (entry,) = [
        e
        for e in get_json(workbench.base, "/renders")["entries"]
        if e["kind"] == "edit" and e["id"] != first["id"]
    ]
    done = _ended(workbench, entry["id"])
    assert [i["seed"] for i in done["items"]] == lost
