"""Generate with a palette: its colours go after every prompt, a strip of them fills the pipeline's
"palette" source picture, and the finished pictures are snapped to them. Off unless asked for."""

import json
from pathlib import Path

import pytest
from conftest import WORKFLOW, capture_comfy, get_json, post_json, until
from palette_extractor import extract_palette
from PIL import Image

from asset_workbench.features.make.palette_use import (
    colour_name,
    extract,
    palette_clause,
    swatch_strip,
)
from asset_workbench.model_prompts import render
from make.test_render_queue import _ended, _entry, cut_off_at
from sprite_workbench.web.errors import Invalid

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


def _paint(file, *colours):
    """Write over a render (the fake ComfyUI's is one clear pixel) with a band per colour."""
    picture = Image.new("RGBA", (8 * len(colours), 8))
    for at, colour in enumerate(colours):
        picture.paste((*colour, 255), (at * 8, 0, (at + 1) * 8, 8))
    picture.save(file)


def test_colours_are_taken_from_a_picture(workbench):
    _prompts(workbench)
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    _paint(made["images"][0]["file"], (179, 38, 46), (240, 194, 122), (46, 42, 59))

    status, data = post_json(
        workbench.base,
        "/generate/palette/extract",
        {"image_id": made["images"][0]["id"], "colors": 3},
    )

    assert status == 200, data
    assert sorted(data["colors"]) == sorted(COLOURS)


def test_the_page_says_whether_to_keep_the_accents(workbench):
    _prompts(workbench)
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    picture = made["images"][0]
    _paint(picture["file"], (232, 196, 170), (190, 40, 30), (40, 30, 50), (30, 120, 230))

    status, data = post_json(
        workbench.base,
        "/generate/palette/extract",
        {"image_id": picture["id"], "colors": 2, "accents": "nope"},
    )
    assert status == 400, data


def test_a_clear_picture_is_refused(workbench):
    _prompts(workbench)
    _, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    status, data = post_json(
        workbench.base,
        "/generate/palette/extract",
        {"image_id": made["images"][0]["id"], "colors": 3},
    )

    assert status == 400 and data["code"] == "palette.clear_picture"


def _hero(tmp_path):
    """Skin, hair, a dark outfit, a hair shade and a small blue eye, in bands."""
    picture = Image.new("RGBA", (100, 4), (0, 0, 0, 0))
    bands = [((232, 196, 170), 40), ((190, 40, 30), 30), ((40, 30, 50), 20)]
    bands += [((170, 35, 28), 8), ((30, 120, 230), 2)]
    at = 0
    for colour, width in bands:
        picture.paste((*colour, 255), (at, 0, at + width, 4))
        at += width
    file = tmp_path / "hero.png"
    picture.save(file)
    return file


@pytest.mark.parametrize("accents", ["keep", "fold"])
def test_a_picture_gives_the_colours_extract_palette_does(tmp_path, accents):
    file = _hero(tmp_path)
    with Image.open(file) as image:
        tool = extract_palette(
            [image], colors=3, method="kmeans", order="importance", accents=accents
        )
    assert extract(file, 3, accents=accents) == [c.hex for c in tool.colours]


def test_keep_has_the_eye_and_fold_has_not(tmp_path):
    file = _hero(tmp_path)
    assert "#1e78e6" in extract(file, 3, accents="keep")
    assert "#1e78e6" not in extract(file, 3, accents="fold")


def test_a_clear_picture_has_no_colours_to_take(tmp_path):
    file = tmp_path / "clear.png"
    Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(file)
    with pytest.raises(Invalid) as refused:
        extract(file, 5, accents="keep")
    assert refused.value.code == "palette.clear_picture"


def test_a_retry_sends_the_strip_and_snaps_as_its_run_did(workbench, tmp_path):
    ref = _with_palette_slot(workbench, tmp_path)
    _prompts(workbench)
    capture_comfy(workbench, fail={3})
    _, first = post_json(
        workbench.base,
        "/generate/queue",
        {"workflow": ref, "use_palette": {"colors": COLOURS, "picture": True, "snap": True}},
    )
    lost = first["failed"][0]
    clients = capture_comfy(workbench)

    # the page leaves the palette's slot out: it is not one the person chooses a picture for
    status, data = post_json(
        workbench.base,
        "/generate/retry",
        {
            "workflow": ref,
            "sources": {},
            "items": [{key: lost[key] for key in ("prompt_index", "image_index", "seed")}],
        },
    )

    assert status == 200 and data["retried"][0]["image_id"], data
    assert clients[-1].uploads[0][0].startswith("asset-workbench-ref-")
    made = next(i for i in data["images"] if i["id"] == data["retried"][0]["image_id"])
    file = Path(made["file"])
    assert file.with_name(f"{file.stem}.unsnapped{file.suffix}").is_file()


def test_a_render_cut_off_and_resumed_snaps_the_pictures_made_before_it_too(workbench):
    _prompts(workbench)
    cut_off_at(workbench, 2)
    body = {
        "workflow": "flux.json",
        "use_palette": {"colors": COLOURS, "prompt": False, "snap": True},
    }
    _, asked = post_json(workbench.base, "/renders", {"kind": "queue", "body": body})
    id = asked["render"]["id"]
    until(lambda: _entry(workbench, id)["state"] == "interrupted")

    post_json(workbench.base, "/renders/resume", {})

    made = _ended(workbench, id)["result"]["run_image_ids"]
    images = {i["id"]: i for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert len(made) > 1
    for image_id in made:
        file = Path(images[image_id]["file"])
        assert file.with_name(f"{file.stem}.unsnapped{file.suffix}").is_file(), image_id
