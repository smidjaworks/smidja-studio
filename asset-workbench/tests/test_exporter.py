import io
import json
import zipfile

import pytest

from asset_workbench.services.exporter import export_zip


def _image(folder, name, **extra):
    file = folder / name
    file.write_bytes(b"png:" + name.encode())
    return {"file": str(file), "prompt": f"a {name}", "seed": 7, "starred": True, "tags": ["frost"], **extra}


def _open(body):
    return zipfile.ZipFile(io.BytesIO(body))


def test_the_zip_holds_each_image_and_a_manifest_saying_where_it_came_from(tmp_path):
    items = [_image(tmp_path, "deer.png"), _image(tmp_path, "fox.png", project="forest")]

    archive = _open(export_zip(items, source="forest"))

    assert archive.namelist() == ["001_deer.png", "002_fox.png", "manifest.json"]
    assert archive.read("001_deer.png") == b"png:deer.png"
    manifest = json.loads(archive.read("manifest.json"))
    assert manifest["source"] == "forest" and manifest["count"] == 2
    assert manifest["images"][0] == {
        "file": "001_deer.png", "prompt": "a deer.png", "seed": 7, "starred": True, "tags": ["frost"],
    }
    assert manifest["images"][1]["project"] == "forest"


def test_two_renders_with_the_same_file_name_do_not_overwrite_each_other(tmp_path):
    (tmp_path / "run-1").mkdir()
    (tmp_path / "run-2").mkdir()
    items = [_image(tmp_path / "run-1", "prompt-000_0.png"), _image(tmp_path / "run-2", "prompt-000_0.png")]

    archive = _open(export_zip(items, source="forest"))

    assert archive.namelist()[:2] == ["001_prompt-000_0.png", "002_prompt-000_0.png"]


def test_an_image_gone_from_disk_is_named_in_the_manifest_not_fatal(tmp_path):
    here = _image(tmp_path, "deer.png")
    gone = {**here, "file": str(tmp_path / "gone.png")}

    manifest = json.loads(_open(export_zip([here, gone], source="forest")).read("manifest.json"))

    assert manifest["count"] == 1 and manifest["skipped"] == ["gone.png"]


def test_exporting_nothing_that_exists_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="none of those images"):
        export_zip([{"file": str(tmp_path / "gone.png")}], source="forest")


def test_a_file_name_with_odd_characters_is_made_safe_for_the_zip(tmp_path):
    item = _image(tmp_path, "deer (final) ä.png")

    assert _open(export_zip([item], source="x")).namelist()[0] == "001_deer_final_.png"


def test_a_folder_export_copies_the_images_and_writes_the_manifest_beside_them(tmp_path):
    from asset_workbench.services.exporter import export_folder

    items = [_image(tmp_path, "deer.png"), _image(tmp_path, "fox.png")]
    target = tmp_path / "out" / "deer-set"

    result = export_folder(items, target, source="forest")

    assert result["written"] == 2 and result["renamed"] == 0 and result["manifest"] == "manifest.json"
    assert sorted(p.name for p in target.iterdir()) == ["001_deer.png", "002_fox.png", "manifest.json"]
    assert (target / "001_deer.png").read_bytes() == b"png:deer.png"
    assert json.loads((target / "manifest.json").read_text())["count"] == 2


def test_exporting_into_a_folder_twice_keeps_the_first_export_and_numbers_the_second(tmp_path):
    from asset_workbench.services.exporter import export_folder

    items = [_image(tmp_path, "deer.png")]
    target = tmp_path / "out"
    export_folder(items, target, source="forest")
    (target / "001_deer.png").write_bytes(b"changed by hand")

    second = export_folder(items, target, source="forest")

    assert second["renamed"] == 1 and second["manifest"] == "manifest-2.json"
    assert (target / "001_deer.png").read_bytes() == b"changed by hand"
    assert (target / "001_deer-2.png").read_bytes() == b"png:deer.png"


def test_a_folder_export_refuses_a_file_a_blank_path_and_nothing_to_copy(tmp_path):
    from asset_workbench.services.exporter import export_folder

    item = _image(tmp_path, "deer.png")
    (tmp_path / "afile").write_text("x")

    with pytest.raises(ValueError, match="is a file"):
        export_folder([item], tmp_path / "afile", source="x")
    with pytest.raises(ValueError, match="choose a folder"):
        export_folder([item], "  ", source="x")
    with pytest.raises(ValueError, match="none of those images"):
        export_folder([{"file": str(tmp_path / "gone.png")}], tmp_path / "out", source="x")
    assert not (tmp_path / "out").exists()
