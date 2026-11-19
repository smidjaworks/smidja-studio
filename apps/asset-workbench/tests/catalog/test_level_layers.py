"""A level's parallax layers: whether a picture wraps, mending one that does not, and splitting one
picture into layers through a ComfyUI workflow."""

from __future__ import annotations

import io
import json
from pathlib import Path

from conftest import FakeComfyClient, get_json, post_json, render
from PIL import Image

# A workflow that takes a picture and saves what it makes; no sampler, so its own seed stands.
LAYERED = {
    "1": {"class_type": "LoadImage", "inputs": {"image": "example.png"}},
    "2": {"class_type": "SaveImage", "inputs": {"images": ["1", 0], "filename_prefix": "layer"}},
}


def _png(colour, alpha):
    out = io.BytesIO()
    img = Image.new("RGBA", (40, 20), (*colour, 0))
    img.paste((*colour, alpha), (0, 10, 40, 20))
    img.save(out, "PNG")
    return out.getvalue()


class LayersComfyClient(FakeComfyClient):
    """Answers three layers, back to front, and a preview that is not one of them."""

    def await_prompt(self, prompt_id, on_progress=None, on_node=None, on_reach=None):
        super().await_prompt(prompt_id, on_progress=on_progress, on_node=on_node)
        saved = [
            {"filename": f"layer_{i}.png", "subfolder": "", "type": "output"} for i in range(3)
        ]
        return {
            "outputs": {
                "2": {"images": saved},
                "5": {"images": [{"filename": "p.png", "subfolder": "", "type": "temp"}]},
            }
        }

    def fetch_image(self, filename, subfolder, type):
        return {
            "layer_0.png": _png((90, 140, 200), 255),
            "layer_1.png": _png((40, 90, 40), 255),
        }.get(filename, _png((0, 0, 0), 0))


def _kept_picture(workbench):
    image = render(workbench, count=1)[0]
    post_json(workbench.base, "/assets/state", {"ids": [image["id"]], "state": "kept"})
    return next(
        e
        for e in get_json(workbench.base, "/library.json")["entries"]
        if e.get("render_id") == image["id"]
    )


def _level_with_layer(workbench, entry):
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    area = made["area_id"]
    _, hills = post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {
            "area_id": area,
            "name": "far hills",
            "type": "parallax",
            "tileable": True,
            "source": {"kind": "library", "ref": entry["id"]},
        },
    )
    return area, hills


def test_a_picture_whose_edges_do_not_meet_is_mended_into_a_new_library_picture(workbench):
    entry = _kept_picture(workbench)
    # Black on the left to white on the right: the right edge is far from the left, while each
    # column is near the next.
    gradient = Image.new("RGB", (64, 32))
    gradient.putdata([(x * 4, x * 4, x * 4) for _ in range(32) for x in range(64)])
    gradient.save(entry["file"])
    area, hills = _level_with_layer(workbench, entry)

    seam = get_json(workbench.base, f"/levels/seam.json?background={hills['id']}")
    assert (
        seam["background_id"] == hills["id"]
        and seam["w"] == 64
        and seam["wraps"] is False
        and seam["delta"] > 50
    )

    status, mended = post_json(
        workbench.base, "/levels/mend", {"background_id": hills["id"], "strip": 16}
    )
    assert status == 200, mended
    assert mended["seam"]["wraps"] is True
    assert mended["background"]["source"] == {
        "kind": "library",
        "ref": mended["entry_id"],
        "project": None,
    }
    library = {e["id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    made = library[mended["entry_id"]]
    assert (
        made["label"] == "far hills mended"
        and Path(made["file"]).parent == workbench.library / "levels" / area
    )
    # The picture it was made from stays, unchanged.
    assert entry["id"] in library and Image.open(entry["file"]).getpixel((0, 0)) == (0, 0, 0)
    assert get_json(workbench.base, f"/levels/seam.json?background={hills['id']}")["wraps"] is True

    _, bare = post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {"area_id": area, "name": "mist", "type": "overlay"},
    )
    status, refused = post_json(workbench.base, "/levels/mend", {"background_id": bare["id"]})
    assert (status, refused["code"]) == (400, "level.nothing_to_mend")
    status, _ = post_json(workbench.base, "/levels/mend", {"background_id": "nope"})
    assert status == 404


def test_a_split_keeps_every_saved_picture_the_workflow_answers_as_a_layer(workbench):
    workbench.fakes.comfy = LayersComfyClient
    (workbench.home.parent / "workflows" / "qwen-layered.json").write_text(
        json.dumps(LAYERED), encoding="utf-8"
    )
    entry = _kept_picture(workbench)
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave"})
    area = made["area_id"]

    workflows = get_json(workbench.base, "/levels/split.json")["workflows"]
    # Only workflows that take a picture; one named for layers first.
    assert [w["name"] for w in workflows] == [
        "qwen-layered.json",
        "image_qwen_image_2_1_edit.json",
    ]

    status, split = post_json(
        workbench.base,
        "/levels/split",
        {"area_id": area, "workflow": workflows[0]["ref"], "library_id": entry["id"]},
    )
    assert status == 200, split
    assert [(l["w"], l["h"], l["cover"]) for l in split["layers"]] == [
        (40, 20, 0.5),
        (40, 20, 0.5),
        (40, 20, 0.0),
    ]
    library = {e["id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    assert [library[l["entry_id"]]["label"] for l in split["layers"]] == [
        f"Moss Cave layer {i}" for i in (1, 2, 3)
    ]
    assert Image.open(library[split["layers"][0]["entry_id"]]["file"]).getpixel((0, 15)) == (
        90,
        140,
        200,
        255,
    )

    status, refused = post_json(
        workbench.base, "/levels/split", {"area_id": area, "workflow": workflows[0]["ref"]}
    )
    assert (status, refused["code"]) == (400, "level.split_choose_one")
    status, refused = post_json(
        workbench.base,
        "/levels/split",
        {"area_id": area, "workflow": "global:flux.json", "library_id": entry["id"]},
    )
    assert status == 400 and "takes no picture" in json.dumps(refused)
    status, _ = post_json(
        workbench.base,
        "/levels/split",
        {"area_id": "nope", "workflow": workflows[0]["ref"], "library_id": entry["id"]},
    )
    assert status == 404
