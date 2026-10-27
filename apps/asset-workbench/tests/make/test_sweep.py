"""A sweep puts one render per combination of a few values in the project's line; every image
says which cell of the sweep it is, and all of them are drawn from the same seeds."""

import time

from conftest import capture_comfy, get_json, post_json

CFG = {"node": "3", "widget": "cfg", "label": "CFG", "values": [3, 5, 7]}
STEPS = {"node": "3", "widget": "steps", "label": "steps", "values": [10, 20]}


def _sweep(workbench, axes, **body):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    return post_json(
        workbench.base,
        "/renders/sweep",
        {"body": {"workflow": "flux.json", "seed": 7, **body}, "axes": axes},
    )


def _wait(workbench, ids, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        entries = {e["id"]: e for e in get_json(workbench.base, "/renders")["entries"]}
        if all(entries[i]["state"] in ("done", "failed", "stopped") for i in ids):
            return [entries[i] for i in ids]
        time.sleep(0.05)
    raise AssertionError("the sweep did not end")


def test_one_render_per_value_each_with_its_value_and_the_same_seeds(workbench):
    clients = capture_comfy(workbench)

    status, made = _sweep(workbench, [CFG], seed_strategy="random", images_per_prompt=2)

    assert status == 200, made
    entries = _wait(workbench, [e["id"] for e in made["renders"]])
    assert [e["state"] for e in entries] == ["done"] * 3
    assert [e["label"] for e in entries] == [
        "sweep 1/3 · CFG 3",
        "sweep 2/3 · CFG 5",
        "sweep 3/3 · CFG 7",
    ]
    images = get_json(workbench.base, "/generate/images.json")["images"]
    cells = {}
    for image in images:
        sweep = image["params"]["sweep"]
        assert sweep["id"] == made["sweep"] and sweep["of"] == 3
        cells.setdefault(tuple(sweep["values"]), []).append(image["seed"])
    assert sorted(cells) == [(3,), (5,), (7,)]
    # a random strategy was made repeatable, so each cell drew the same seeds
    assert (
        cells[(3,)] == cells[(5,)] == cells[(7,)] and len(set(cells[(3,)])) == 16
    )  # 8 prompts, 2 images each
    assert sorted({g["3"]["inputs"]["cfg"] for c in clients for g in c.graphs}) == [3, 5, 7]


def test_two_axes_make_every_combination_and_an_image_keeps_the_settings_it_was_made_with(
    workbench,
):
    status, made = _sweep(workbench, [CFG, STEPS])

    assert status == 200 and len(made["renders"]) == 6
    _wait(workbench, [e["id"] for e in made["renders"]])
    images = get_json(workbench.base, "/generate/images.json")["images"]
    pairs = {tuple(i["params"]["sweep"]["values"]) for i in images}
    assert pairs == {(c, s) for c in (3, 5, 7) for s in (10, 20)}
    one = next(i for i in images if i["params"]["sweep"]["values"] == [5, 20])
    assert one["params"]["cfg"] == 5 and one["params"]["steps"] == 20  # what a kept winner carries


def test_a_sweep_that_is_too_big_or_malformed_is_refused_and_leaves_nothing_in_line(workbench):
    many = {**CFG, "values": list(range(1, 9))}
    for axes, why in (
        ([many, {**STEPS, "values": list(range(1, 8))}], "at most 48"),
        ([CFG, STEPS, {"node": "3", "widget": "denoise", "values": [0.5, 1]}], None),
        ([{**CFG, "values": [3]}], None),
        ([CFG, CFG], None),
    ):
        status, data = _sweep(workbench, axes)
        assert status in (400, 422), data
        if why:
            assert why in data["message"]
    assert get_json(workbench.base, "/renders")["entries"] == []
