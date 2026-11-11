import json

import pytest
from conftest import run_cli
from PIL import Image

from animation_builder import cut_frames, is_sheet, write_animation

COLOURS = [(255, 0, 0, 255), (0, 200, 0, 255), (0, 0, 255, 255)]


@pytest.fixture
def sheet(tmp_path):
    """Three 4x4 squares side by side on a 12x4 sheet, cut from 8x8 frames: each
    square sat at (i, i) in its frame, so the atlas records it trimmed there."""
    path = tmp_path / "dots.png"
    image = Image.new("RGBA", (12, 4), (0, 0, 0, 0))
    for i, colour in enumerate(COLOURS):
        image.paste(colour, (i * 4, 0, i * 4 + 4, 4))
    image.save(path)
    atlas = {
        "sheet": {"file": "dots.png", "width": 12, "height": 4},
        "frames": [
            {
                "name": f"dot_{i}",
                "file": f"dot_{i}.png",
                "x": i * 4,
                "y": 0,
                "w": 4,
                "h": 4,
                "source": {"w": 8, "h": 8, "offset_x": i, "offset_y": i},
            }
            for i in range(3)
        ],
        "animations": [
            {"name": "pulse", "frames": [0, 1, 2, 1], "durations": [100, 200, 300, 200], "loop": 2},
            {"name": "still", "frames": [2], "durations": [500], "loop": 0},
        ],
    }
    path.with_suffix(".json").write_text(json.dumps(atlas), encoding="utf-8")
    return path


def test_a_png_with_an_atlas_beside_it_is_a_sheet(sheet, tmp_path):
    assert is_sheet(sheet)
    assert not is_sheet(tmp_path)
    lone = tmp_path / "lone.png"
    Image.new("RGBA", (2, 2)).save(lone)
    assert not is_sheet(lone)


def test_frames_are_cut_out_and_put_back_where_they_were_drawn(sheet):
    frames = cut_frames(sheet)
    assert [f.name for f in frames] == ["dot_0", "dot_1", "dot_2"]
    assert all(f.size == (8, 8) for f in frames)
    assert frames[1].image.getpixel((1, 1)) == COLOURS[1]
    assert frames[1].image.getpixel((0, 0))[3] == 0
    assert frames[2].image.getbbox() == (2, 2, 6, 6)


def test_a_named_animation_plays_its_frames_at_its_timing(sheet, tmp_path):
    out = tmp_path / "pulse.webp"
    manifest = write_animation(sheet, out, animation="pulse")

    assert [f["source_index"] for f in manifest["frames"]] == [0, 1, 2, 1]
    assert [f["duration_ms"] for f in manifest["frames"]] == [100, 200, 300, 200]
    assert manifest["animation"]["loop"] == 2
    assert manifest["sheet"] == {"file": "dots.png", "animation": "pulse"}
    assert manifest["source"]["count"] == 3
    assert out.is_file()


def test_reverse_and_boomerang_still_apply_to_a_named_animation(sheet, tmp_path):
    manifest = write_animation(
        sheet, tmp_path / "p.png", animation="pulse", reverse=True, dry_run=True
    )
    assert [f["source_index"] for f in manifest["frames"]] == [1, 2, 1, 0]


def test_without_an_animation_the_whole_sheet_plays_in_order(sheet, tmp_path):
    manifest = write_animation(sheet, tmp_path / "all.gif", fps=10, dry_run=True)
    assert [f["source_index"] for f in manifest["frames"]] == [0, 1, 2]
    assert manifest["sheet"] == {"file": "dots.png", "animation": None}


def test_timing_beside_a_named_animation_and_an_animation_of_a_folder_are_refused(sheet, tmp_path):
    with pytest.raises(ValueError, match="carries its own frames and timing"):
        write_animation(sheet, tmp_path / "x.gif", animation="pulse", fps=12)
    with pytest.raises(ValueError, match=r"no animation called 'walk'.*pulse, still"):
        write_animation(sheet, tmp_path / "x.gif", animation="walk")
    with pytest.raises(ValueError, match="give the sheet, not a folder"):
        write_animation(tmp_path, tmp_path / "x.gif", animation="pulse")


def test_cli_plays_a_sheet_animation_into_anims_by_sheet_and_name(sheet, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = run_cli(sheet, "--animation", "still", "--format", "webp")
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "anims" / "dots.still.webp").is_file()

    refused = run_cli(sheet, "--animation", "still", "--fps", "8", "--dry-run")
    assert refused.returncode == 2
    assert "timed by the sheet" in refused.stderr


def test_cli_never_writes_its_manifest_over_the_sheets_atlas(sheet):
    atlas = sheet.with_suffix(".json").read_text(encoding="utf-8")
    for extra in ([], ["--force"], ["--dry-run"]):
        result = run_cli(sheet, "-o", sheet.with_suffix(".gif"), *extra)
        assert result.returncode == 2
        assert "is the atlas of" in result.stderr
    assert sheet.with_suffix(".json").read_text(encoding="utf-8") == atlas
    assert not sheet.with_suffix(".gif").exists()


def test_cli_refuses_another_files_json_beside_the_output_without_force(sheet, tmp_path):
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    refused = run_cli(sheet, "-o", tmp_path / "other.gif")
    assert refused.returncode == 2
    assert f"{other} already exists" in refused.stderr
    assert run_cli(sheet, "-o", tmp_path / "other.gif", "--force").returncode == 0
