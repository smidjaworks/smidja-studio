"""The gallery's exports: what the manifest keeps of an image, and the contact sheet. How the zip and
the folder are packed is workbench-export's (libs/workbench-export/tests/test_bundle.py)."""

import io
import json
import zipfile

import pytest

from asset_workbench.exports.bundle import export_folder, export_zip


def _image(folder, name, **extra):
    file = folder / name
    file.write_bytes(b"png:" + name.encode())
    return {
        "file": str(file),
        "prompt": f"a {name}",
        "seed": 7,
        "starred": True,
        "tags": ["frost"],
        **extra,
    }


def test_the_manifest_keeps_what_an_image_is_and_not_where_it_lived(tmp_path):
    items = [
        _image(tmp_path, "deer.png", thumb=str(tmp_path / "t.webp"), id="r1"),
        _image(tmp_path, "fox.png", project="forest"),
    ]

    manifest = json.loads(
        zipfile.ZipFile(io.BytesIO(export_zip(items, source="forest"))).read("manifest.json")
    )

    assert manifest["images"][0] == {
        "file": "001_deer.png",
        "prompt": "a deer.png",
        "seed": 7,
        "starred": True,
        "tags": ["frost"],
    }
    assert manifest["images"][1]["project"] == "forest" and manifest["exported"]


def test_a_folder_export_writes_the_same_manifest_beside_the_images(tmp_path):
    result = export_folder(
        [_image(tmp_path, "deer.png", thumb="x")], tmp_path / "out", source="forest"
    )

    images = json.loads((tmp_path / "out" / result["manifest"]).read_text())["images"]
    assert images == [
        {
            "file": "001_deer.png",
            "prompt": "a deer.png",
            "seed": 7,
            "starred": True,
            "tags": ["frost"],
        }
    ]


# --- the contact sheet (drawn by the contact-sheet tool) --------------------------


def _picture(folder, name, **extra):
    from PIL import Image

    file = folder / name
    Image.new("RGBA", (64, 48), (200, 80, 40, 255)).save(file)
    return {"file": str(file), "prompt": f"a deer, {name}", "seed": 7, **extra}


def test_a_contact_sheet_carries_its_manifest_inside_the_png(tmp_path):
    from PIL import Image

    from asset_workbench.exports.bundle import contact_sheet

    items = [_picture(tmp_path, f"r{i}.png", seed=100 + i) for i in range(5)]
    png, manifest = contact_sheet(items, source="proj", columns=3, tile=128)
    sheet = Image.open(io.BytesIO(png))
    sheet.load()
    assert sheet.size == (manifest["sheet"]["width"], manifest["sheet"]["height"])
    assert json.loads(sheet.text["manifest"]) == manifest
    assert [e["seed"] for e in manifest["images"]] == [100, 101, 102, 103, 104]
    assert manifest["source"] == "proj" and manifest["skipped"] == []


def test_clips_and_missing_or_broken_files_are_left_out_and_named(tmp_path):
    from asset_workbench.exports.bundle import contact_sheet

    keep = _picture(tmp_path, "a.png")
    clip = {**_picture(tmp_path, "b.png"), "file": str(tmp_path / "b.mp4"), "media": "video"}
    gone = {"file": str(tmp_path / "gone.png"), "prompt": "", "seed": 3}
    broken = _image(tmp_path, "broken.png")
    _, manifest = contact_sheet([keep, clip, gone, broken], source="p")
    assert manifest["count"] == 1
    assert sorted(manifest["skipped"]) == ["b.mp4", "broken.png", "gone.png"]
    with pytest.raises(ValueError, match="made of pictures"):
        contact_sheet([clip], source="p")


def _figure(folder, name, high):
    """A cut-out figure ``high`` rows tall, on a see-through canvas."""
    from PIL import Image, ImageDraw

    file = folder / f"{name}.png"
    image = Image.new("RGBA", (40, 120), (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((10, 110 - high, 29, 109), fill=(200, 80, 40, 255))
    image.save(file)
    return {"id": name, "file": str(file), "prompt": "", "seed": 1}


def test_figures_are_lined_up_beside_the_one_named_as_tall_as_told(tmp_path):
    from PIL import Image

    from asset_workbench.exports.bundle import line_up_sheet

    items = [_figure(tmp_path, "r1", 50), _figure(tmp_path, "r2", 100)]
    told = {"r1": {"name": "sora", "tall": 80}, "r2": {"name": "sora", "tall": 50}}
    png, manifest = line_up_sheet(items, source="p", figures=told, against="r2", tile=100)
    # Two of one name stay two, and how tall the measure is said to be is not read.
    stood = [
        [one[key] for key in ("file", "name", "head", "soles", "tall")]
        for one in manifest["images"]
    ]
    assert stood == [["r2.png", "sora", 10, 110, 100.0], ["r1.png", "sora", 60, 110, 80.0]]
    sheet = Image.open(io.BytesIO(png))
    sheet.load()
    assert json.loads(sheet.text["manifest"]) == manifest


@pytest.mark.parametrize(
    "told, code",
    [({"head": 200}, "export.sheet_height"), ({"tall": 1}, "export.sheet_height")],
)
def test_a_figure_that_cannot_stand_so_is_refused_by_name(tmp_path, told, code):
    from asset_workbench.exports.bundle import line_up_sheet

    items = [_figure(tmp_path, "r1", 50), _figure(tmp_path, "r2", 100)]
    with pytest.raises(ValueError, match="guest") as refused:
        line_up_sheet(items, source="p", figures={"r2": {"name": "guest", **told}})
    assert refused.value.code == code


def test_nothing_else_becomes_the_measure_when_the_one_asked_for_cannot_be_drawn(tmp_path):
    from asset_workbench.exports.bundle import line_up_sheet

    items = [
        _figure(tmp_path, "r1", 50),
        _figure(tmp_path, "gone", 100),
        _figure(tmp_path, "r2", 60),
    ]
    (tmp_path / "gone.png").unlink()
    for against in ("gone", "elsewhere"):
        with pytest.raises(ValueError, match="nothing is measured against it") as refused:
            line_up_sheet(items, source="p", figures={"gone": {"name": "sora"}}, against=against)
        assert refused.value.code == "export.sheet_against"
        assert refused.value.params == {"name": "sora" if against == "gone" else "elsewhere"}
    _, manifest = line_up_sheet(items, source="p", figures={}, against="r2")
    assert manifest["skipped"] == ["gone.png"]


def test_a_sheet_no_one_could_open_is_refused(tmp_path):
    from asset_workbench.exports.bundle import line_up_sheet

    items = [_figure(tmp_path, f"r{at}", 50) for at in range(3)]
    told = {"r1": {"tall": 2000}, "r2": {"tall": 2000}}
    with pytest.raises(ValueError, match="make the figures smaller") as refused:
        line_up_sheet(items, source="p", figures=told, tile=1024)
    assert refused.value.code == "export.sheet_too_large"


def test_where_figures_stand_is_found_as_the_sheet_finds_it(tmp_path):
    from asset_workbench.exports.bundle import figures_found

    cut, uncut = _figure(tmp_path, "r1", 50), {**_picture(tmp_path, "a.png"), "id": "a"}
    clip = {**cut, "id": "c", "kind": "clip"}
    gone = {"id": "g", "file": str(tmp_path / "gone.png")}
    assert figures_found([cut]) == [
        {"id": "r1", "head": 60, "soles": 110, "rows": 120, "why": None}
    ]
    assert [one["why"] for one in figures_found([uncut, clip, gone])] == ["uncut", "gone", "gone"]


def test_a_figure_with_its_background_is_refused(tmp_path):
    from asset_workbench.exports.bundle import line_up_sheet

    with pytest.raises(ValueError, match="has its background still") as refused:
        line_up_sheet([_picture(tmp_path, "a.png")], source="p", figures={})
    assert refused.value.code == "export.sheet_uncut"


@pytest.mark.parametrize(
    "bad, message",
    [({"columns": 0}, "columns"), ({"tile": 10}, "tile"), ({"caption": "all"}, "caption")],
)
def test_bad_contact_sheet_settings_are_refused(tmp_path, bad, message):
    from asset_workbench.exports.bundle import contact_sheet

    with pytest.raises(ValueError, match=message):
        contact_sheet([_picture(tmp_path, "a.png")], source="p", **bad)
