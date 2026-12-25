"""The command end to end: what it writes, what it says, and the schema it keeps."""

import json

import jsonschema
import pytest
from conftest import blocks, run_cli
from palette_extractor import SCHEMA_ID, schema, write_palette

RED, BLUE, WHITE = (255, 0, 0), (0, 0, 255), (255, 255, 255)


@pytest.fixture
def frames(tmp_path):
    folder = tmp_path / "hero"
    folder.mkdir()
    blocks([RED, RED, WHITE]).save(folder / "frame_2.png")
    blocks([BLUE, WHITE], transparent=1).save(folder / "frame_10.png")
    return folder


def test_the_schema_is_a_valid_json_schema():
    jsonschema.Draft202012Validator.check_schema(schema())
    assert schema()["$id"] == SCHEMA_ID


def test_a_folder_gives_one_shared_palette_beside_nothing_else(frames, tmp_path):
    output = tmp_path / "out" / "hero.json"
    done = run_cli(frames, "-o", output)
    assert done.returncode == 0, done.stderr
    written = json.loads(output.read_text(encoding="utf-8"))
    jsonschema.validate(written, schema())
    # White and red cover 128 pixels each, so the hex code breaks the tie.
    assert [c["hex"] for c in written["colors"]] == ["#ff0000", "#ffffff", "#0000ff"]
    assert [i["file"] for i in written["images"]] == ["frame_2.png", "frame_10.png"]
    assert written["name"] == "hero" and written["swatch"] is None
    assert not output.with_suffix(".png").exists()
    assert "3 colours from 2 images" in done.stderr


def test_the_default_output_is_palettes_by_name(frames, tmp_path):
    done = run_cli(frames, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "palettes" / "hero.json").is_file()


def test_one_image_is_named_by_its_stem_and_listed_by_its_name(frames, tmp_path):
    output = tmp_path / "one.json"
    done = run_cli(frames / "frame_10.png", "-o", output, "--depth", "16", "--swatch")
    assert done.returncode == 0, done.stderr
    written = json.loads(output.read_text(encoding="utf-8"))
    jsonschema.validate(written, schema())
    assert written["name"] == "frame_10"
    assert written["images"] == [{"file": "frame_10.png", "width": 24, "height": 8, "pixels": 128}]
    assert written["depth"] == {"bits": 16, "name": "rgb565", "channels": [5, 6, 5]}
    blue = next(c for c in written["colors"] if c["hex"] == "#0000ff")
    assert blue["levels"] == [0, 0, 31] and blue["packed"] == 31
    assert written["swatch"] == "one.png" and (tmp_path / "one.png").is_file()


def test_every_setting_is_written_down(frames, tmp_path):
    output = tmp_path / "p.json"
    args = ["-n", "2", "-m", "kmeans", "-d", "12", "--alpha-threshold", "10", "--order", "hue"]
    assert run_cli(frames, "-o", output, *args).returncode == 0
    settings = json.loads(output.read_text(encoding="utf-8"))["settings"]
    assert settings == {
        "colors": 2,
        "method": "kmeans",
        "depth": 12,
        "alpha_threshold": 10,
        "order": "hue",
        "accents": "fold",
        "sort": "natural",
        "recursive": False,
    }


def test_dry_run_prints_the_palette_and_writes_nothing(frames, tmp_path):
    output = tmp_path / "p.json"
    done = run_cli(frames, "-o", output, "--dry-run", "--swatch")
    assert done.returncode == 0
    assert "#ff0000" in done.stderr and "dry run: nothing written" in done.stderr
    assert not output.exists() and not output.with_suffix(".png").exists()


def test_an_existing_palette_is_kept_unless_forced(frames, tmp_path):
    output = tmp_path / "p.json"
    output.write_text("{}", encoding="utf-8")
    done = run_cli(frames, "-o", output)
    assert done.returncode == 2
    assert done.stderr == f"error: {output} already exists; pass --force to overwrite it\n"
    assert run_cli(frames, "-o", output, "--force").returncode == 0


def test_fewer_colours_than_asked_for_get_a_note(frames, tmp_path):
    done = run_cli(frames, "-o", tmp_path / "p.json")
    assert "only 3 distinct colours at 24-bit" in done.stderr


def test_quiet_says_nothing(frames, tmp_path):
    assert run_cli(frames, "-o", tmp_path / "q.json", "-q").stderr == ""


def test_an_unreadable_file_is_skipped_and_named(frames, tmp_path):
    (frames / "broken.png").write_bytes(b"not a png")
    output = tmp_path / "p.json"
    done = run_cli(frames, "-o", output)
    assert done.returncode == 0, done.stderr
    assert json.loads(output.read_text(encoding="utf-8"))["skipped"] == ["broken.png"]
    assert "1 could not be read as images and were left out: broken.png" in done.stderr


@pytest.mark.parametrize(
    "args,message",
    [
        (["missing"], "error: no such image or folder: missing"),
        (["{in}", "-n", "0"], "error: --colors must be 1 to 256"),
        (["{in}", "--alpha-threshold", "300"], "error: --alpha-threshold must be 0 to 255"),
        (["{in}", "-o", "p.txt"], "error: --output must end in .json: p.txt"),
    ],
)
def test_bad_usage_exits_2(frames, args, message):
    done = run_cli(*[str(frames) if a == "{in}" else a for a in args])
    assert done.returncode == 2
    assert done.stderr.strip() == message


def test_exact_with_too_few_colours_exits_2(frames, tmp_path):
    done = run_cli(frames, "-o", tmp_path / "p.json", "-m", "exact", "-n", "2")
    assert done.returncode == 2
    assert "3 distinct colours and --colors is 2" in done.stderr


def test_a_folder_with_no_images_exits_2(tmp_path):
    (tmp_path / "empty").mkdir()
    done = run_cli(tmp_path / "empty", "-o", tmp_path / "p.json")
    assert done.returncode == 2
    assert "no images could be read" in done.stderr


def test_the_library_writes_what_the_command_does(frames, tmp_path):
    manifest = write_palette(frames, tmp_path / "lib.json", colors=4, depth=15)
    on_disk = json.loads((tmp_path / "lib.json").read_text(encoding="utf-8"))
    assert manifest == on_disk
    jsonschema.validate(on_disk, schema())


def test_accents_keep_is_written_down(frames, tmp_path):
    output = tmp_path / "p.json"
    assert run_cli(frames, "-o", output, "--accents", "keep", "-n", "2").returncode == 0
    written = json.loads(output.read_text(encoding="utf-8"))
    jsonschema.validate(written, schema())
    assert written["settings"]["accents"] == "keep"


def test_a_swatch_never_replaces_the_picture_read_nor_another_unforced(frames, tmp_path):
    picture = frames / "frame_2.png"
    before = picture.read_bytes()
    beside = frames / "frame_2.json"
    for source in (picture, frames):
        done = run_cli(source, "-o", beside, "--swatch")
        assert done.returncode == 2
        assert done.stderr == f"error: {picture} already exists; pass --force to overwrite it\n"
        forced = run_cli(source, "-o", beside, "--swatch", "--force")
        assert forced.returncode == 2 and "a picture the palette is read from" in forced.stderr
    assert picture.read_bytes() == before and not beside.exists()

    other = tmp_path / "p.png"
    other.write_bytes(b"mine")
    assert run_cli(frames, "-o", tmp_path / "p.json", "--swatch").returncode == 2
    assert other.read_bytes() == b"mine"
    assert run_cli(frames, "-o", tmp_path / "p.json").returncode == 0  # no swatch, no clash
    assert run_cli(frames, "-o", tmp_path / "p.json", "--swatch", "--force").returncode == 0
    assert other.read_bytes() != b"mine"
