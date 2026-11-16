"""Make moves' clip canvas (TODO canvas 2026-11-16, P2): the picture an edit of pictures sends is
placed at its own size on a larger canvas first, where the anchor says, over the fill asked
for, and the render is asked at the canvas's size (or, for H3, the aspect ratio nearest it); its
results still name the picture."""

import io

from conftest import FakeComfyClient, capture_comfy, get_json, post_json, render
from PIL import Image

from make.test_frame_edit import _edit
from make.test_h3_pipeline import _h3
from make.test_source_images import _edit_pipeline

RED = (200, 10, 10, 255)


def _ask(workbench, **body):
    return post_json(workbench.base, "/renders", {"kind": "edit", "body": body})


def _rendered(clients):
    """The clients that rendered; the one the edit asked for ComfyUI's node info is left out."""
    return [client for client in clients if client.graphs]


def _sent(client, image_id):
    """The picture the edit uploaded in place of ``image_id``'s own."""
    sent = [data for name, data in client.uploads if image_id not in name]
    assert len(sent) == 1, [name for name, _ in client.uploads]
    return Image.open(io.BytesIO(sent[0]))


def _picture(workbench, size=(40, 24), colour=RED):
    first = render(workbench)[0]
    picture = Image.new("RGBA", size, colour)
    picture.putpixel((0, 0), (10, 120, 30, 255))
    picture.save(first["file"])
    return first["id"]


def test_the_picture_is_sent_on_its_canvas_and_the_graph_takes_the_canvas_size(workbench, tmp_path):
    first = _picture(workbench)
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    done = _edit(
        workbench,
        workflow=ref,
        images=[first],
        instruction="x",
        canvas={"w": 100, "h": 60, "anchor": "bottom-center", "fill": "white"},
    )

    assert done["state"] == "done", done
    client = _rendered(clients)[-1]
    sent = _sent(client, first).convert("RGB")
    assert sent.size == (100, 60)
    # 40 × 24 at the bottom middle: x from 30, y from 36; white round it.
    assert sent.getpixel((30, 36)) == (10, 120, 30)
    assert sent.getpixel((31, 59)) == RED[:3] and sent.getpixel((69, 40)) == RED[:3]
    assert sent.getpixel((29, 59)) == (255, 255, 255) and sent.getpixel((50, 35)) == (255, 255, 255)
    graph = client.graphs[-1]
    assert (graph["5"]["inputs"]["width"], graph["5"]["inputs"]["height"]) == (100, 60)
    made = done["result"]["run_image_ids"][0]
    item = get_json(workbench.base, f"/lineage.json?kind=render&id={made}")["item"]
    assert {p["node"]["id"] for p in item["parents"]} == {first}


def test_the_corner_colour_and_transparent_fill_the_rest_where_the_anchor_says(workbench, tmp_path):
    first = _picture(workbench)
    ref = _edit_pipeline(workbench, tmp_path)
    clients = capture_comfy(workbench)

    _edit(
        workbench,
        workflow=ref,
        images=[first],
        instruction="x",
        canvas={"w": 50, "h": 50, "anchor": "top-left", "fill": "corner"},
    )
    _edit(
        workbench,
        workflow=ref,
        images=[first],
        instruction="x",
        canvas={"w": 50, "h": 30, "anchor": "middle-right", "fill": "transparent"},
    )

    cornered, clear = (_sent(client, first) for client in _rendered(clients)[-2:])
    assert cornered.mode == "RGB" and cornered.getpixel((1, 1)) == RED[:3]
    assert cornered.getpixel((45, 45)) == (10, 120, 30)
    assert clear.mode == "RGBA" and clear.size == (50, 30)
    assert clear.getpixel((0, 15)) == (0, 0, 0, 0)
    # 40 × 24 at the right middle: x from 10, y from 3.
    assert clear.getpixel((10, 3)) == (10, 120, 30, 255) and clear.getpixel((49, 26)) == RED


def test_a_canvas_that_cannot_be_is_refused_when_asked(workbench, tmp_path):
    first = _picture(workbench)
    ref = _edit_pipeline(workbench, tmp_path)
    cases = [
        ({"w": 39, "h": 60}, {}, "render.canvas_smaller"),
        ({"w": 40, "h": 24}, {"size": "640x320"}, "render.canvas_with_size"),
        ({"w": 5000, "h": 60}, {}, "render.field_invalid"),
        ({"w": 60, "h": 60, "anchor": "left"}, {}, "render.field_invalid"),
        ({"w": 60, "h": 60, "fill": "black"}, {}, "render.field_invalid"),
    ]
    for canvas, more, code in cases:
        status, data = _ask(
            workbench, workflow=ref, images=[first], instruction="x", canvas=canvas, **more
        )
        assert status == 400 and data["code"] == code, (canvas, data)
    status, data = _ask(
        workbench, workflow=ref, images=[first], instruction="x", canvas=cases[0][0]
    )
    assert data["params"] == {"canvas": "39×60", "picture": "40×24"}


class _Ratios(FakeComfyClient):
    """A ComfyUI that offers H3's aspect ratios."""

    def object_info(self):
        ratios = ["1:1 (Square)", "16:9 (Widescreen)", "9:16 (Portrait)", "4:3 (Standard)"]
        return {"ResolutionSelector": {"input": {"required": {"aspect_ratio": [ratios]}}}}


def test_a_pipeline_sized_by_an_aspect_ratio_is_asked_for_the_one_nearest_the_canvas(
    workbench, tmp_path
):
    first = _picture(workbench)
    _h3(workbench, tmp_path)
    clients = capture_comfy(workbench, _Ratios)
    h3 = "project:MiniMax_H3.json"

    for canvas in ({"w": 120, "h": 64}, {"w": 40, "h": 72}):
        _edit(workbench, workflow=h3, images=[first], instruction="x", canvas=canvas)
    _edit(workbench, workflow=h3, images=[first], instruction="x")

    wide, tall, own = (client.graphs[-1]["115"]["inputs"] for client in _rendered(clients)[-3:])
    assert wide["aspect_ratio"] == "16:9 (Widescreen)"
    assert tall["aspect_ratio"] == "9:16 (Portrait)"
    assert own["aspect_ratio"] == "1:1 (Square)"
