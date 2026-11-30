"""What each picture slot of an edit gets (the variant dialog, canvas VA): the picture itself,
nothing (a reference taken out of the graph, as generate leaves an unfilled one out) or another
picture; and generate's knobs (the size, the seed strategy, the optional parameters) reach the
graph of a variant or an edit of pictures, and a picture is sent smaller than it is held when the
edit asks for a longest side (canvas R2)."""

import io

from conftest import capture_comfy, get_json, post_json, render
from PIL import Image

from asset_workbench.features.make.sent_size import fit_side
from make.test_frame_edit import _edit
from make.test_source_images import _edit_pipeline


def _ask(workbench, **body):
    return post_json(workbench.base, "/renders", {"kind": "edit", "body": body})


def _parents(workbench, image_id):
    item = get_json(workbench.base, f"/lineage.json?kind=render&id={image_id}")["item"]
    return sorted(p["node"]["id"] for p in item["parents"])


def test_a_reference_left_with_nothing_is_taken_out_of_the_graph(workbench, tmp_path):
    first = render(workbench)[0]["id"]
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    done = _edit(
        workbench,
        workflow=ref,
        images=[first],
        instruction="x",
        slots={"20": "picture", "21": "none"},
    )

    assert done["state"] == "done", done
    graph = clients[-1].graphs[-1]
    assert "21" not in graph and graph["20"]["inputs"]["image"] == f"asset-workbench-{first}.png"
    assert graph["22"]["inputs"] == {"clip": ["4", 1], "images.image_1": ["20", 0]}
    assert _parents(workbench, done["result"]["run_image_ids"][0]) == [first]


def test_slots_that_name_no_reference_leave_it_out_and_give_the_rest_the_picture(
    workbench, tmp_path
):
    first = render(workbench)[0]["id"]
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    _edit(workbench, workflow=ref, images=[first], instruction="x", slots={})
    _edit(workbench, workflow=ref, images=[first], instruction="x", slots={"21": "none"})

    for client in clients[-2:]:
        graph = client.graphs[-1]
        assert (
            "21" not in graph and graph["20"]["inputs"]["image"] == f"asset-workbench-{first}.png"
        )


def test_a_reference_given_the_picture_takes_it_again(workbench, tmp_path):
    first = render(workbench)[0]["id"]
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    _edit(workbench, workflow=ref, images=[first], instruction="x", slots={"21": "picture"})

    graph = clients[-1].graphs[-1]
    assert graph["21"]["inputs"]["image"] == graph["20"]["inputs"]["image"]
    assert graph["22"]["inputs"]["images.image_2"] == ["21", 0]


def test_without_slots_every_node_takes_the_picture_as_before(workbench, tmp_path):
    first = render(workbench)[0]["id"]
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    _edit(workbench, workflow=ref, images=[first], instruction="x")

    graph = clients[-1].graphs[-1]
    assert graph["21"]["inputs"]["image"] == graph["20"]["inputs"]["image"]


def test_a_reference_given_another_picture_takes_it_and_the_result_names_both(workbench, tmp_path):
    first, other = (image["id"] for image in render(workbench)[:2])
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    done = _edit(
        workbench, workflow=ref, images=[first], instruction="x", seeds=2, slots={"21": other}
    )

    assert done["state"] == "done", done
    for graph in clients[-1].graphs:
        assert graph["20"]["inputs"]["image"] == f"asset-workbench-{first}.png"
        assert graph["21"]["inputs"]["image"] == f"asset-workbench-{other}.png"
    made = done["result"]["run_image_ids"]
    assert len(made) == 2
    assert _parents(workbench, made[0]) == sorted([first, other])


def test_slots_that_cannot_be_are_refused_when_asked(workbench, tmp_path):
    first = render(workbench)[0]["id"]
    ref = _edit_pipeline(workbench, tmp_path)
    cases = [
        ({"20": "none"}, "render.slot_needed"),
        ({"99": "picture"}, "generate.unknown_source_node"),
        ({"21": "nope"}, "render.not_held"),
    ]
    for slots, code in cases:
        status, data = _ask(workbench, workflow=ref, images=[first], instruction="x", slots=slots)
        assert status == 400 and data["code"] == code, (slots, data)
    status, data = _ask(
        workbench, workflow=ref, images=[first], instruction="x", slots={"20": "none"}
    )
    assert data["params"] == {"label": "Load Image"}


def test_the_size_of_the_source_and_the_changed_parameters_reach_the_graph(workbench, tmp_path):
    first = render(workbench)[0]
    Image.new("RGBA", (40, 24), (200, 10, 10, 255)).save(first["file"])
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    _edit(
        workbench,
        workflow=ref,
        images=[first["id"]],
        instruction="x",
        variant=True,
        size="source",
        overrides={"3": {"steps": 9, "sampler_name": "dpmpp_2m"}, "7": {"text": "blurry"}},
    )
    _edit(workbench, workflow=ref, images=[first["id"]], instruction="x", size="640x320")

    sourced, typed = (client.graphs[-1] for client in clients[-2:])
    assert (sourced["5"]["inputs"]["width"], sourced["5"]["inputs"]["height"]) == (40, 24)
    assert sourced["3"]["inputs"]["steps"] == 9
    assert sourced["3"]["inputs"]["sampler_name"] == "dpmpp_2m"
    assert sourced["7"]["inputs"]["text"] == "blurry"
    assert (typed["5"]["inputs"]["width"], typed["5"]["inputs"]["height"]) == (640, 320)
    status, data = _ask(workbench, workflow=ref, images=[first["id"]], instruction="x", size="big")
    assert status == 400 and data["code"] == "render.size_malformed"


def test_a_longest_side_sends_the_picture_smaller_and_the_source_size_is_the_sent_one(
    workbench, tmp_path
):
    first = render(workbench)[0]
    Image.new("RGB", (1792, 2304), (200, 10, 10)).save(first["file"])
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    done = _edit(
        workbench, workflow=ref, images=[first["id"]], instruction="x", size="source", max_side=1024
    )

    assert done["state"] == "done", done
    client = clients[-1]
    name, data = client.uploads[0]
    # 1792 * 1024 / 2304 = 796.4: the short side rounded, the page's rows the same.
    assert name == f"asset-workbench-{first['id']}-1024.png"
    with Image.open(io.BytesIO(data)) as sent:
        assert sent.size == (796, 1024)
    graph = client.graphs[-1]
    assert graph["20"]["inputs"]["image"] == name
    assert (graph["5"]["inputs"]["width"], graph["5"]["inputs"]["height"]) == (796, 1024)
    with Image.open(first["file"]) as kept:
        assert kept.size == (1792, 2304)


def test_the_sizes_a_longest_side_gives_are_the_page_rows():
    assert [fit_side(1792, 2304, side) for side in (None, 768, 1024, 1536, 4096)] == [
        (1792, 2304),
        (597, 768),
        (796, 1024),
        (1195, 1536),
        (1792, 2304),
    ]


def test_a_picture_that_fits_the_longest_side_is_sent_as_it_is(workbench, tmp_path):
    first = render(workbench)[0]
    Image.new("RGB", (600, 400), (200, 10, 10)).save(first["file"])
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    _edit(
        workbench, workflow=ref, images=[first["id"]], instruction="x", size="source", max_side=768
    )

    name, _ = clients[-1].uploads[0]
    assert name == f"asset-workbench-{first['id']}.png"
    graph = clients[-1].graphs[-1]
    assert (graph["5"]["inputs"]["width"], graph["5"]["inputs"]["height"]) == (600, 400)
    status, data = _ask(workbench, workflow=ref, images=[first["id"]], instruction="x", max_side=8)
    assert status == 400 and data["code"] == "render.field_invalid", data


def test_random_seeds_are_each_their_own_after_the_first(workbench, tmp_path):
    first = render(workbench)[0]["id"]
    ref = _edit_pipeline(workbench, tmp_path)

    done = _edit(
        workbench,
        workflow=ref,
        images=[first],
        instruction="x",
        seeds=4,
        seed=100,
        seed_strategy="random",
    )

    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    seeds = [images[i]["seed"] for i in done["result"]["run_image_ids"]]
    assert seeds[0] == 100 and seeds != [100, 101, 102, 103]
    assert (
        _ask(workbench, workflow=ref, images=[first], instruction="x", seed_strategy="odd")[0]
        == 400
    )
