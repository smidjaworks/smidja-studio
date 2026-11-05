"""Generate with a palette: its colours go after every prompt, a strip of them fills the pipeline's
"palette" source picture, and the finished pictures are snapped to them. Off unless asked for."""

import json
from pathlib import Path

from conftest import WORKFLOW, capture_comfy, get_json, post_json
from PIL import Image

from asset_workbench.features.make.palette_use import colour_name, palette_clause, swatch_strip
from asset_workbench.model_prompts import render

COLOURS = ["#b3262e", "#f0c27a", "#2e2a3b"]


def _with_palette_slot(workbench, tmp_path):
    graph = json.loads(json.dumps(WORKFLOW))
    graph["10"] = {
        "class_type": "LoadImage",
        "inputs": {"image": "example.png", "upload": "image"},
        "_meta": {"title": "palette"},
    }
    graph["11"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["10", 0], "vae": ["4", 2]}}
    graph["3"]["inputs"]["latent_image"] = ["11", 0]
    path = tmp_path / "edit-palette.json"
    path.write_text(json.dumps(graph), encoding="utf-8")
    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(path), "scope": "project"}
    )
    assert status == 200, data
    return data["imported"]["ref"]


def _prompts(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})


def test_colours_are_named_by_their_nearest_everyday_name():
    assert colour_name("#b3262e") == "crimson"
    assert colour_name("#ffffff") == "white"
    assert (
        palette_clause(["#b3262e", "#000000"], prompts=render)
        == "colour palette: crimson (#b3262e), black (#000000)"
    )


def test_the_swatch_strip_is_one_square_a_colour(tmp_path):
    out = tmp_path / "strip.png"
    out.write_bytes(swatch_strip(COLOURS))
    with Image.open(out) as strip:
        assert strip.size == (128 * 3, 128)
        assert strip.getpixel((64, 64)) == (0xB3, 0x26, 0x2E)
        assert strip.getpixel((128 * 3 - 1, 127)) == (0x2E, 0x2A, 0x3B)


def test_without_a_palette_nothing_is_added(workbench):
    _prompts(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert status == 200 and data["failed"] == []
    texts = [n["inputs"].get("text") for g in clients[-1].graphs for n in g.values()]
    assert not any(isinstance(t, str) and "palette" in t for t in texts)


def test_the_colours_are_written_after_every_prompt(workbench):
    _prompts(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "flux.json", "use_palette": {"colors": COLOURS}},
    )

    assert status == 200 and data["failed"] == []
    texts = [n["inputs"].get("text") for g in clients[-1].graphs for n in g.values()]
    assert any(
        isinstance(t, str)
        and t.endswith("colour palette: crimson (#b3262e), gold (#f0c27a), ink (#2e2a3b)")
        for t in texts
    )
    prompts = {i["prompt"] for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert all(p.endswith("(#2e2a3b)") for p in prompts)


def test_a_palette_that_is_off_for_the_prompt_leaves_the_words_alone(workbench):
    _prompts(workbench)

    post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "flux.json", "use_palette": {"colors": COLOURS, "prompt": False}},
    )

    prompts = {i["prompt"] for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert not any("palette" in p for p in prompts)


def test_a_colour_that_is_not_a_hex_is_refused(workbench):
    _prompts(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "flux.json", "use_palette": {"colors": ["crimson"]}},
    )

    assert status in (400, 422) and "colour" in json.dumps(data)


def test_the_strip_fills_the_pipelines_palette_slot(workbench, tmp_path):
    ref = _with_palette_slot(workbench, tmp_path)
    _prompts(workbench)
    clients = capture_comfy(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "use_palette": {"colors": COLOURS, "picture": True}},
    )

    assert status == 200 and data["failed"] == [], data
    client = clients[-1]
    assert len(client.uploads) == 1 and client.uploads[0][0].startswith("asset-workbench-ref-")
    assert all(g["10"]["inputs"]["image"] == client.uploads[0][0] for g in client.graphs)
    assert list((workbench.project / "references").glob("*.png"))


def test_a_palette_slot_with_no_palette_is_refused_rather_than_left_empty(workbench, tmp_path):
    ref = _with_palette_slot(workbench, tmp_path)
    _prompts(workbench)

    status, data = post_json(workbench.base, "/generate/queue", {"workflow": ref})
    assert status == 400 and "palette picture slot" in data["message"]

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "use_palette": {"colors": COLOURS, "picture": False}},
    )
    assert status == 400 and "palette picture slot" in data["message"]


def test_a_picture_is_refused_by_a_pipeline_without_a_palette_slot(workbench):
    _prompts(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": "flux.json", "use_palette": {"colors": COLOURS, "picture": True}},
    )

    assert status == 400 and "titled 'palette'" in data["message"]


def test_snapping_moves_every_pixel_to_the_palette_and_keeps_the_original(workbench):
    _prompts(workbench)

    status, data = post_json(
        workbench.base,
        "/generate/queue",
        {
            "workflow": "flux.json",
            "use_palette": {"colors": COLOURS, "prompt": False, "snap": True},
        },
    )

    assert status == 200 and data["failed"] == [], data
    held = get_json(workbench.base, "/generate/images.json")["images"]
    assert held
    allowed = {(0xB3, 0x26, 0x2E), (0xF0, 0xC2, 0x7A), (0x2E, 0x2A, 0x3B)}
    for image in held:
        file = Path(image["file"])
        with Image.open(file) as snapped:
            used = snapped.convert("RGBA").getcolors(maxcolors=1 << 20)
            assert {rgba[:3] for _, rgba in used if rgba[3]} <= allowed
        assert file.with_name(f"{file.stem}.unsnapped{file.suffix}").is_file()


def test_colours_are_taken_from_a_picture(workbench):
    _prompts(workbench)
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    status, data = post_json(
        workbench.base,
        "/generate/palette/extract",
        {"image_id": made["images"][0]["id"], "colors": 3},
    )

    assert status == 200 and 1 <= len(data["colors"]) <= 3
    assert all(c.startswith("#") and len(c) == 7 for c in data["colors"])
