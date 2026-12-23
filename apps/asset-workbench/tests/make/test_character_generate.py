"""Generate with a catalog character: its description goes in front of every prompt and its
references are the source pictures of a pipeline that starts from one."""

from conftest import FakeComfyClient, capture_comfy, get_json, post_json

from make.test_source_images import _edit_pipeline, _img2img


def a_character(workbench, description="a red fox girl, green scarf"):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    ids = [image["id"] for image in made["images"][:2]]
    status, answer = post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {"name": "Mira", "render_ids": ids, "description": description},
    )
    assert status == 200, answer
    saved = next(
        c
        for c in get_json(workbench.base, "/catalog.json")["characters"]
        if c["id"] == answer["id"]
    )
    return saved["id"], [link["ref"] for link in saved["references"]]


def test_the_description_is_put_in_front_of_every_prompt(workbench):
    character, _ = a_character(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "flux.json", "use_character": {"id": character, "describe": True}},
    )

    assert status == 200 and data["failed"] == []
    texts = [
        t
        for g in clients[-1].graphs
        for t in (n["inputs"].get("text") for n in g.values())
        if isinstance(t, str)
    ]
    assert texts and all("a red fox girl, green scarf, " in t for t in texts if "deer" in t)
    # the images remember the words they were made from
    prompts = {
        i["prompt"] for i in get_json(workbench.base, "/generate/images.json")["images"][-8:]
    }
    assert all(p.startswith("a red fox girl, green scarf, ") for p in prompts)


def test_a_reference_becomes_the_source_picture_of_a_pipeline_that_starts_from_one(
    workbench, tmp_path
):
    ref = _img2img(workbench, tmp_path)
    character, refs = a_character(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "use_character": {"id": character, "references": [refs[1]]}},
    )

    assert status == 200 and data["failed"] == [], data
    client = clients[-1]
    assert len(client.uploads) == 1 and client.uploads[0][0].startswith("asset-workbench-ref-")
    assert all(g["10"]["inputs"]["image"] == client.uploads[0][0] for g in client.graphs)
    # kept inside the project, by content, so a resumed render still has it
    assert list((workbench.project / "references").glob("*.png"))


def test_a_picture_the_page_chose_wins_over_the_references(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    character, refs = a_character(workbench)
    own = get_json(workbench.base, "/generate/images.json")["images"][0]["id"]
    clients = capture_comfy(workbench)

    status, _ = post_json(
        workbench.base,
        "/generate/queue",
        {
            "workflow": ref,
            "sources": {"10": own},
            "use_character": {"id": character, "references": refs},
        },
    )

    assert status == 200
    assert clients[-1].uploads[0][0].startswith(f"asset-workbench-{own}")


def test_a_character_fills_only_the_picture_to_edit_never_a_reference_slot(workbench, tmp_path):
    ref = _edit_pipeline(workbench, tmp_path)
    character, refs = a_character(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "use_character": {"id": character, "references": refs}},
    )

    assert status == 200 and data["failed"] == [], data
    graph = clients[-1].graphs[0]
    assert graph["20"]["inputs"]["image"].startswith("asset-workbench-ref-")
    assert "21" not in graph  # the reference slot was left empty, so it is left out


def test_references_are_refused_by_a_pipeline_that_starts_from_no_picture(workbench):
    character, refs = a_character(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "flux.json", "use_character": {"id": character, "references": refs}},
    )

    assert status == 400 and "starts from no picture" in data["message"]


def test_a_character_without_a_description_cannot_describe_and_an_unknown_one_is_not_found(
    workbench,
):
    status, made = post_json(workbench.base, "/catalog/characters/save", {"name": "Blank"})
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "flux.json", "use_character": {"id": made["id"], "describe": True}},
    )
    assert status == 400 and "no description" in data["message"]

    assert (
        post_json(
            workbench.base,
            "/generate/queue",
            {"workflow": "flux.json", "use_character": {"id": "nope0000", "describe": True}},
        )[0]
        == 404
    )


def test_promotional_art_is_never_sent_to_a_render_even_when_named(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    character, refs = a_character(workbench)
    (shown,) = get_json(workbench.base, "/catalog.json")["characters"]
    poster = next(link for link in shown["references"] if link["ref"] == refs[0])
    status, _ = post_json(
        workbench.base,
        "/catalog/characters/refs/update",
        {"character_id": character, "ids": [poster["id"]], "role": "promotional"},
    )
    assert status == 200
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "use_character": {"id": character, "references": [refs[0]]}},
    )
    assert status == 400 and data["code"] == "character.references_not_theirs"

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "use_character": {"id": character, "references": refs}},
    )
    assert status == 200 and data["failed"] == [], data
    # only the reference went: the poster's picture was never stored for the render
    assert len(list((workbench.project / "references").glob("*.png"))) == 1
    assert len(clients[-1].uploads) == 1


def _items(rows):
    return [{key: row[key] for key in ("prompt_index", "image_index", "seed")} for row in rows]


def test_a_retry_starts_from_the_characters_references_again(workbench, tmp_path):
    ref = _img2img(workbench, tmp_path)
    character, refs = a_character(workbench)
    capture_comfy(workbench, fail={3})
    _, first = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "use_character": {"id": character, "references": [refs[1]]}},
    )
    clients = capture_comfy(workbench)

    # the page names only the pictures chosen by hand, and here there are none
    status, data = post_json(
        workbench.base,
        "/generate/retry",
        {"workflow": ref, "sources": {}, "items": _items(first["failed"])},
    )

    assert status == 200 and data["retried"][0]["image_id"], data
    assert clients[-1].uploads[0][0].startswith("asset-workbench-ref-")

    # and what is rendered like it afterwards still starts from them
    status, more = post_json(
        workbench.base,
        "/generate/more",
        {"image_id": data["retried"][0]["image_id"], "count": 1},
    )
    assert status == 200, more
    assert clients[-1].uploads[0][0].startswith("asset-workbench-ref-")


def test_what_a_stop_left_unmade_is_made_with_the_words_the_run_was_asked_with(workbench):
    character, _ = a_character(workbench)
    watch = "stopped-run"

    def stop_during_the_second(n):
        if n == 2:
            post_json(workbench.base, f"/progress/{watch}/cancel", {})

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=stop_during_the_second)
    status, first = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "flux.json", "use_character": {"id": character, "describe": True}},
        headers={"X-Progress-Id": watch},
    )
    assert status == 200 and first["stopped"] is True
    left = get_json(workbench.base, "/generate/images.json")["last_run"]["unfinished"]
    assert left and all(row["prompt"].startswith("a red fox girl") for row in left)
    post_json(
        workbench.base,
        "/prompts/edit",
        {"prompts": [{"label": "new", "prompt": "something else entirely", "axes": []}]},
    )
    capture_comfy(workbench)

    status, data = post_json(
        workbench.base, "/generate/retry", {"workflow": "flux.json", "items": _items(left)}
    )

    assert status == 200 and all(row["image_id"] for row in data["retried"]), data
    made = {image["id"]: image["prompt"] for image in data["images"]}
    assert [made[row["image_id"]] for row in data["retried"]] == [row["prompt"] for row in left]
    assert data["last_run"]["unfinished"] == [] and data["last_run"]["stopped"] is False
