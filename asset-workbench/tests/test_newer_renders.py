from conftest import get_json, post_json


def _rendered(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 4})
    post_json(workbench.base, "/prompts/save", {})
    _, result = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [image["id"] for image in result["images"]]


def _keep(workbench, ids):
    status, _ = post_json(workbench.base, "/gallery/keep-all", {"ids": ids})
    assert status == 200


def test_nothing_is_newer_when_no_frame_set_is_open(workbench):
    _keep(workbench, _rendered(workbench)[:2])

    data = get_json(workbench.base, "/build/frames/newer")

    assert (data["set"], data["ids"], data["count"]) == (None, [], 0)


def test_kept_renders_that_are_not_in_the_open_set_are_offered(workbench):
    ids = _rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "deer"})
    _keep(workbench, ids[:3])

    data = get_json(workbench.base, "/build/frames/newer")

    assert data["set"] == "deer"
    assert data["ids"] == [ids[2]]  # kept, and not one of the two it was built from


def test_renders_that_are_not_kept_are_not_offered(workbench):
    ids = _rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "deer"})

    assert get_json(workbench.base, "/build/frames/newer")["ids"] == []


def test_adding_the_offered_renders_leaves_nothing_newer(workbench):
    ids = _rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "deer"})
    _keep(workbench, ids[:4])
    offered = get_json(workbench.base, "/build/frames/newer")["ids"]

    status, built = post_json(
        workbench.base, "/build/frames/build", {"render_ids": offered, "name": "deer", "mode": "add"}
    )

    assert status == 200, built
    assert len(built["frames"]) == 4
    assert get_json(workbench.base, "/build/frames/newer")["count"] == 0
