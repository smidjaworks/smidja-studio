"""What was made from each saved prompt (prompt_outputs): recorded as renders are made, read back
by GET /prompt-library/outputs and /prompt-library/prompts-of, forgotten with what goes."""

from conftest import get_json, post_json


def _batch(workbench, count=3):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": count})
    post_json(workbench.base, "/prompts/save", {})
    return get_json(workbench.base, "/prompts.json")["prompts"]


def _save(workbench, text):
    status, added = post_json(
        workbench.base, "/prompt-library/add", {"prompts": [{"prompt": text}]}
    )
    assert status == 200, added
    return added["added"][0]["id"]


def _queue(workbench):
    status, rendered = post_json(
        workbench.base, "/generate/queue", {"workflow": "flux.json", "images_per_prompt": 1}
    )
    assert status == 200, rendered
    made = set(rendered["run_image_ids"])
    return {i["prompt_index"]: i for i in rendered["images"] if i["id"] in made}


def _outputs(workbench, prompt_id):
    return get_json(workbench.base, f"/prompt-library/outputs?id={prompt_id}")["outputs"]


def _prompts_of(workbench, kind, item_id):
    return get_json(workbench.base, f"/prompt-library/prompts-of?kind={kind}&id={item_id}")[
        "prompts"
    ]


def _paired(workbench):
    """A batch of three whose first row is a saved prompt's words, whose second came from that
    prompt and was rewritten, and whose third is free words; rendered once."""
    rows = _batch(workbench)
    saved = _save(workbench, rows[0]["prompt"].upper())
    rows[1] = {**rows[1], "prompt": "a deer, rewritten", "from_library": saved}
    status, answer = post_json(workbench.base, "/prompts/edit", {"prompts": rows})
    assert status == 200, answer
    return saved, _queue(workbench)


def test_a_render_is_paired_with_the_saved_prompt_it_came_from_or_whose_words_it_had(workbench):
    saved, made = _paired(workbench)

    outputs = {o["id"]: o for o in _outputs(workbench, saved)}

    assert set(outputs) == {made[0]["id"], made[1]["id"]}
    by_words, by_row = outputs[made[0]["id"]], outputs[made[1]["id"]]
    assert (by_words["kind"], by_words["link"], by_words["exact"]) == ("render", "text", True)
    assert (by_row["link"], by_row["exact"], by_row["text"]) == (
        "library",
        False,
        "a deer, rewritten",
    )
    assert by_row["source"] == "render" and by_row["media"] == "image"
    assert by_row["project"]


def test_a_render_of_free_words_is_paired_with_nothing(workbench):
    _, made = _paired(workbench)

    assert _prompts_of(workbench, "render", made[2]["id"]) == []


def test_the_prompt_behind_a_render_keeps_the_words_it_was_made_with_after_an_edit(workbench):
    saved, made = _paired(workbench)
    status, _ = post_json(
        workbench.base, "/prompt-library/edit", {"id": saved, "prompt": "a stag at dawn"}
    )
    assert status == 200

    [behind] = _prompts_of(workbench, "render", made[1]["id"])

    assert behind["prompt_id"] == saved and behind["prompt"] == "a stag at dawn"
    assert behind["text"] == "a deer, rewritten"


def test_more_of_a_render_is_paired_as_it_was(workbench):
    saved, made = _paired(workbench)

    status, more = post_json(
        workbench.base, "/generate/more", {"image_id": made[1]["id"], "count": 2}
    )

    assert status == 200, more
    new = set(more["run_image_ids"])
    sources = {o["id"]: o["source"] for o in _outputs(workbench, saved)}
    assert new <= set(sources) and {sources[i] for i in new} == {"more"}


def test_a_kept_render_pairs_its_library_entry_and_it_stays_when_the_render_goes(workbench):
    saved, made = _paired(workbench)
    status, kept = post_json(workbench.base, "/library/keep", {"render_ids": [made[0]["id"]]})
    assert status == 200, kept
    [entry_id] = kept["ids"]

    [behind] = _prompts_of(workbench, "library", entry_id)
    assert (behind["prompt_id"], behind["source"]) == (saved, "kept")

    status, _ = post_json(workbench.base, "/generate/delete", {"ids": [made[0]["id"]]})
    assert status == 200
    assert _prompts_of(workbench, "render", made[0]["id"]) == []
    assert [o["kind"] for o in _outputs(workbench, saved) if o["id"] == entry_id] == ["library"]


def test_a_library_entry_removed_takes_its_pairing(workbench):
    saved, made = _paired(workbench)
    _, kept = post_json(workbench.base, "/library/keep", {"render_ids": [made[0]["id"]]})
    [entry_id] = kept["ids"]

    status, _ = post_json(workbench.base, "/library/remove", {"id": entry_id})

    assert status == 200
    assert _prompts_of(workbench, "library", entry_id) == []


def test_a_removed_prompt_takes_its_pairings_and_leaves_the_renders(workbench):
    saved, made = _paired(workbench)

    status, _ = post_json(workbench.base, "/prompt-library/remove", {"id": saved})

    assert status == 200
    assert _prompts_of(workbench, "render", made[1]["id"]) == []
    images = {i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert made[1]["id"] in images
    status, answer = post_json(
        workbench.base, f"/prompt-library/outputs?id={saved}", None, method="GET"
    )
    assert status == 404 and answer["code"] == "prompts.missing"


def test_prompts_of_names_a_render_or_a_library_entry(workbench):
    status, _ = post_json(workbench.base, "/prompt-library/prompts-of?kind=frame&id=x", None, "GET")

    assert status == 400
