"""The command end to end: what it writes, says and refuses."""

import json

import pytest
from PIL import Image

from sprite_cleaner.cli import main, parse_color

RED = (200, 30, 40, 255)


def dirty(path, *, colour=(250, 250, 250, 255)):
    """A red square with a white pixel stuck to its side and a red one loose in the corner."""
    image = Image.new("RGBA", (20, 20), (0, 0, 0, 0))
    image.paste(RED, (5, 5, 15, 15))
    image.putpixel((4, 8), colour)
    image.putpixel((1, 1), RED)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    def go(*argv):
        code = main([str(arg) for arg in argv])
        return code, capsys.readouterr().err

    return go


def test_one_picture_goes_to_cleaned(run, tmp_path):
    code, said = run(dirty(tmp_path / "hero.png"), "--background", "white")
    assert code == 0
    assert "20x20: 1 leftover cleared (1 px), 1 speck cleared (1 px)" in said
    with Image.open(tmp_path / "cleaned" / "hero.png") as image:
        assert image.size == (20, 20) and image.getbbox() == (5, 5, 15, 15)


def test_a_folder_gets_a_manifest(run, tmp_path):
    dirty(tmp_path / "run" / "idle" / "a_1.png")
    dirty(tmp_path / "run" / "walk" / "a_1.png")
    code, said = run("run", "--recursive", "-b", "#fff")
    assert code == 0 and "2 images: 2 leftovers cleared (2 px), 2 specks cleared (2 px)" in said
    out = tmp_path / "cleaned" / "run"
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"dir": "../../run", "count": 2}
    assert manifest["settings"]["background"] == [255, 255, 255]
    assert [entry["file"] for entry in manifest["files"]] == ["idle/a_1.png", "walk/a_1.png"]
    assert manifest["files"][0]["finds"][1] == {"kind": "speck", "box": [1, 1, 1, 1], "pixels": 1}
    assert all((out / entry["file"]).is_file() for entry in manifest["files"])


def test_a_dry_run_reports_and_writes_nothing(run, tmp_path):
    code, said = run(dirty(tmp_path / "hero.png"), "--dry-run")
    assert code == 0 and "1 speck cleared" in said and "nothing written" in said
    assert not (tmp_path / "cleaned").exists()


def test_quiet_says_nothing(run, tmp_path):
    assert run(dirty(tmp_path / "hero.png"), "-q") == (0, "")


def test_an_existing_output_needs_force(run, tmp_path):
    hero = dirty(tmp_path / "hero.png")
    dirty(tmp_path / "set" / "a.png")
    for source in (hero, "set"):
        assert run(source, "-q")[0] == 0
        code, said = run(source)
        assert code == 2 and "--force" in said
        assert run(source, "--force")[0] == 0


def test_two_pictures_of_one_name_are_refused(run, tmp_path):
    dirty(tmp_path / "set" / "a.png")
    dirty(tmp_path / "set" / "a.webp")
    code, said = run("set")
    assert code == 2 and "rename one of them" in said


@pytest.mark.parametrize(
    ("argv", "why"),
    [
        (["--tolerance", "20"], "--tolerance needs --background"),
        (["--enclosed"], "--enclosed needs --background"),
        (["--odd-tolerance", "0"], "--odd-tolerance needs --odd"),
        (["--speck-size", "-1"], "--speck-size must be >= 0"),
        (["-b", "white", "-t", "300"], "--tolerance must be between 0 and 255"),
        (["-b", "wihte"], "not a colour: 'wihte'"),
    ],
)
def test_bad_usage_is_refused(run, tmp_path, argv, why):
    code, said = run(dirty(tmp_path / "hero.png"), *argv)
    assert code == 2 and said == f"error: {why}\n"


def test_nothing_to_read_is_refused(run, tmp_path):
    (tmp_path / "empty").mkdir()
    assert run("gone.png")[0] == 2
    code, said = run("empty")
    assert code == 2 and "no images found" in said


def test_notes_say_what_to_do_next(run, tmp_path):
    Image.new("RGB", (16, 16), "white").save(tmp_path / "uncut.png")
    assert "remove-background <input>" in run("uncut.png", "--dry-run")[1]
    eye = Image.new("RGBA", (20, 20), (0, 0, 0, 0))
    eye.paste(RED, (5, 5, 15, 15))
    eye.putpixel((9, 9), (255, 255, 255, 255))
    eye.save(tmp_path / "eye.png")
    said = run("eye.png", "-b", "white", "--dry-run")[1]
    assert "1 background-coloured patch inside the sprite stayed" in said and "--enclosed" in said


@pytest.mark.parametrize("value", ["#2b8a3e", "43,138,62", "43, 138, 62, 128"])
def test_a_colour_reads_the_ways_people_write_one(value):
    assert parse_color(value) == (43, 138, 62)
