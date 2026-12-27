import json
import unicodedata

import pytest
from conftest import run_cli
from PIL import Image, ImageFont

from contact_sheet.lineup import Figure, line_up
from contact_sheet.sheet import (
    GAP,
    Tile,
    compose,
    drawable,
    font_of,
    sheet_size,
    wrapped,
    write_contact_sheet,
)


@pytest.fixture
def renders(tmp_path):
    """Five renders and the manifest asset-workbench's export writes beside them."""
    folder = tmp_path / "renders"
    folder.mkdir()
    images = []
    for i in range(5):
        name = f"{i + 1:03d}_deer.png"
        Image.new("RGBA", (300, 200), (40 * i, 120, 80, 255)).save(folder / name)
        images.append({"file": name, "prompt": f"a 2D pixel art deer, pose {i}", "seed": 100 + i})
    (folder / "manifest.json").write_text(json.dumps({"images": images}))
    return folder


def test_the_sheet_lays_out_every_image_with_its_prompt(renders, tmp_path):
    out = tmp_path / "sheet.png"
    manifest = write_contact_sheet(renders, out, columns=3, tile=128)

    with Image.open(out) as sheet:
        assert sheet.width == GAP + 3 * (128 + GAP)
        assert (sheet.width, sheet.height) == (
            manifest["sheet"]["width"],
            manifest["sheet"]["height"],
        )
    assert [e["seed"] for e in manifest["images"]] == [100, 101, 102, 103, 104]
    assert manifest["settings"]["caption"] == "prompt"
    assert json.loads(out.with_suffix(".json").read_text()) == manifest


def test_each_caption_takes_its_own_room(renders):
    tiles = [Tile(p) for p in sorted(renders.glob("*.png"))[:2]]
    heights = {
        c: sheet_size(2, columns=2, tile=128, caption=c)[1]
        for c in ("none", "seed", "name", "prompt")
    }
    assert heights["none"] == GAP + 128 + GAP
    assert heights["none"] < heights["seed"] == heights["name"] < heights["prompt"]
    assert compose(tiles, columns=2, tile=128, caption="none").size == (
        GAP + 2 * (128 + GAP),
        heights["none"],
    )


def test_without_a_manifest_auto_captions_with_file_names(renders, tmp_path):
    (renders / "manifest.json").unlink()
    manifest = write_contact_sheet(renders, tmp_path / "s.png")
    assert manifest["settings"]["caption"] == "name"
    assert manifest["settings"]["captions_from"] is None


def test_a_file_that_is_not_an_image_is_left_out_and_named(renders, tmp_path):
    (renders / "006_broken.png").write_bytes(b"not a png")
    manifest = write_contact_sheet(renders, tmp_path / "s.png")
    assert manifest["count"] == 5 and manifest["skipped"] == ["006_broken.png"]


def test_a_dry_run_sizes_the_sheet_and_writes_nothing(renders, tmp_path):
    manifest = write_contact_sheet(renders, tmp_path / "out" / "s.png", dry_run=True)
    assert manifest["sheet"]["width"] > 0
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "bad, message",
    [
        ({"columns": 0}, "columns"),
        ({"columns": 13}, "columns"),
        ({"tile": 10}, "tile"),
        ({"caption": "all"}, "caption"),
    ],
)
def test_bad_settings_are_refused(renders, tmp_path, bad, message):
    with pytest.raises(ValueError, match=message):
        write_contact_sheet(renders, tmp_path / "s.png", **bad)


def test_a_long_prompt_wraps_and_ends_in_an_ellipsis():
    font = ImageFont.load_default(size=12)
    lines = wrapped("a 2D pixel art sprite of a deer " * 10, font, 120, 3)
    assert len(lines) == 3 and lines[-1].endswith("…")
    assert all(font.getlength(line) <= 120 for line in lines)
    assert wrapped("a deer", font, 120, 3) == ["a deer"]


def test_a_word_wider_than_the_tile_is_cut_short_with_an_ellipsis():
    font = ImageFont.load_default(size=12)
    name = "a_very_long_render_name_without_any_spaces_at_all_000123.png"
    (line,) = wrapped(name, font, 120, 1)
    assert line.endswith("…") and font.getlength(line) <= 120
    lines = wrapped(f"a {name} deer", font, 120, 3)
    assert lines[0] == "a" and lines[1].endswith("…") and lines[2] == "deer"
    assert all(font.getlength(line) <= 120 for line in lines)


# --- the command line -----------------------------------------------------------


def test_cli_runs_end_to_end(renders, tmp_path):
    out = tmp_path / "s.png"
    result = run_cli(renders, "-o", out, "-c", 5)
    assert result.returncode == 0, result.stderr
    assert "5 images on a" in result.stderr and "captioned by prompt" in result.stderr
    assert out.is_file() and out.with_suffix(".json").is_file()


def test_cli_refuses_to_overwrite_without_force(renders, tmp_path):
    out = tmp_path / "s.png"
    out.write_bytes(b"mine")
    result = run_cli(renders, "-o", out)
    assert result.returncode == 2 and "--force" in result.stderr
    assert run_cli(renders, "-o", out, "--force").returncode == 0


def test_cli_never_shows_a_sheet_on_itself(renders):
    out = renders / "s.png"
    assert run_cli(renders, "-o", out).returncode == 0
    before = out.read_bytes()
    for more in ((), ("--force",)):
        again = run_cli(renders, "-o", out, *more)
        assert again.returncode == 2 and "a picture it is made from" in again.stderr
    assert out.read_bytes() == before


def test_cli_dry_run_writes_nothing(renders, tmp_path):
    result = run_cli(renders, "-o", tmp_path / "s.png", "--dry-run")
    assert result.returncode == 0 and "nothing written" in result.stderr
    assert not (tmp_path / "s.png").exists()


def test_cli_reports_a_missing_folder_and_manifest(tmp_path, renders):
    assert run_cli(tmp_path / "nope").returncode == 2
    result = run_cli(renders, "--manifest", tmp_path / "nope.json")
    assert result.returncode == 2 and "no such manifest" in result.stderr


@pytest.mark.parametrize("bad", [["-c", "0"], ["--tile", "9000"], ["--caption", "all"]])
def test_cli_rejects_bad_values(renders, tmp_path, bad):
    result = run_cli(renders, "-o", tmp_path / "s.png", *bad)
    assert result.returncode == 2 and "error" in result.stderr


def test_cli_notes_captions_from_file_names(renders, tmp_path):
    (renders / "manifest.json").unlink()
    result = run_cli(renders, "-o", tmp_path / "s.png")
    assert "--manifest path/to/manifest.json" in result.stderr


def test_a_png_with_a_bad_checksum_that_still_loads_is_laid_out(renders, tmp_path):
    import base64

    # A real 1x1 PNG whose IDAT checksum is off: browsers and Pillow's loader show it,
    # only a strict verify refuses it.
    (renders / "006_lax.png").write_bytes(
        base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        )
    )
    (renders / "007_cut.png").write_bytes((renders / "001_deer.png").read_bytes()[:80])
    manifest = write_contact_sheet(renders, tmp_path / "s.png")
    assert manifest["count"] == 6 and manifest["skipped"] == ["007_cut.png"]


def test_the_sidecar_names_its_folders_from_its_own_folder_with_lf(renders, tmp_path):
    out = tmp_path / "sheets" / "sheet.png"
    write_contact_sheet(renders, out)

    raw = out.with_suffix(".json").read_bytes()
    assert b"\r\n" not in raw and b"\\\\" not in raw
    written = json.loads(raw)
    assert written["source"] == "../renders"
    assert written["settings"]["captions_from"] == "../renders/manifest.json"


def test_a_recursive_sheet_names_each_image_by_its_path_with_its_own_prompt(tmp_path):
    runs = tmp_path / "runs"
    for i, name in enumerate(("idle", "walk")):
        (runs / name).mkdir(parents=True)
        Image.new("RGB", (16, 16)).save(runs / name / "p_0.png")
        entry = {"file": "p_0.png", "prompt": name.upper(), "seed": i}
        (runs / name / "manifest.json").write_text(json.dumps({"images": [entry]}))

    result = run_cli(runs, "--recursive", "-o", tmp_path / "s.png")

    assert result.returncode == 0, result.stderr
    assert "captions from 2 manifests" in result.stderr
    written = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    assert written["images"] == [
        {"tile": 1, "file": "idle/p_0.png", "prompt": "IDLE", "seed": 0},
        {"tile": 2, "file": "walk/p_0.png", "prompt": "WALK", "seed": 1},
    ]
    assert written["settings"]["captions_from"] == [
        "runs/idle/manifest.json",
        "runs/walk/manifest.json",
    ]


def test_cli_never_writes_its_json_over_the_manifest_it_reads(renders):
    manifest = renders / "manifest.json"
    before = manifest.read_bytes()

    refused = run_cli(renders, "-o", renders / "manifest.png")
    assert refused.returncode == 2 and "manifest.json already exists" in refused.stderr
    forced = run_cli(renders, "-o", renders / "manifest.png", "--force")
    assert forced.returncode == 1 and "pick another output" in forced.stderr

    assert manifest.read_bytes() == before
    assert not (renders / "manifest.png").exists()


def test_a_name_keeps_its_accents():
    czech, polish = "Příšerně žluťoučký kůň úpěl ďábelské ódy", "zażółć gęślą jaźń"
    assert drawable(czech) == czech and drawable(polish) == polish
    assert drawable("Ľúbica Vŕšková, Gößl, Søren – 90 °") == "Ľúbica Vŕšková, Gößl, Søren – 90 °"
    # A name read from a Mac's disk has its accents apart from the letters.
    assert drawable(unicodedata.normalize("NFD", czech)) == czech

    font = font_of(24)
    assert bytes(font.getmask("ž")) not in (bytes(font.getmask("z")), bytes(font.getmask("\uffff")))


def test_a_letter_the_typeface_lacks_is_written_plain_when_it_can_be():
    assert drawable("Ａnna ① Việt") == "Anna 1 Viet"
    # Another script has no plain letter here: it stays, and is drawn as a box.
    assert drawable("лиса 狐") == "лиса 狐"


def test_an_accent_is_drawn_on_the_sheet_and_in_a_line_up(tmp_path):
    figure = Image.new("RGBA", (60, 90))
    figure.paste((200, 60, 60, 255), (10, 10, 50, 80))
    figure.save(tmp_path / "picture.png")

    def sheet(name: str) -> bytes:
        return compose([Tile(tmp_path / "picture.png", label=name)], tile=160).tobytes()

    def lined_up(name: str) -> bytes:
        return line_up([Figure(tmp_path / "picture.png", name)], columns=1, height=160)[0].tobytes()

    assert sheet("žena") != sheet("zena") and lined_up("žena") != lined_up("zena")
