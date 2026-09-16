"""The process stage: the key drawn per frame, the stats, and the real write."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench.process import ProcessStage, process_settings

# At least the smallest thumbnail width the stage serves, so a "full size"
# preview really is one and the pixel probes below line up.
SIZE = 64
FRAMES = 4


def drawn(seed: int) -> Image.Image:
    """A red square on flat white, with a white 4x4 "eye" walled inside it.

    The eye is the reachability case: same colour as the background, but the
    square's outline keeps the edge-connected key away from it.
    """
    image = Image.new("RGB", (SIZE, SIZE), (255, 255, 255))
    x = 16 + seed
    for px in range(x, x + 24):
        for py in range(16, 40):
            image.putpixel((px, py), (200, 30, 30))
    for px in range(x + 8, x + 12):
        for py in range(24, 28):
            image.putpixel((px, py), (255, 255, 255))
    return image


@pytest.fixture()
def frames(tmp_path: Path) -> Path:
    folder = tmp_path / "picked"
    folder.mkdir()
    for index in range(FRAMES):
        drawn(index).save(folder / f"frame_{index:06d}.png")
    return folder


@pytest.fixture()
def stage(frames: Path, tmp_path: Path) -> ProcessStage:
    return ProcessStage(frames, output=tmp_path / "out" / "cutouts" / "picked")


def alpha_at(png: bytes, x: int, y: int) -> int:
    with Image.open(BytesIO(png)) as opened:
        return opened.convert("RGBA").getpixel((x, y))[3]


def test_the_folder_arrives_as_frames_in_order(stage):
    payload = stage.payload()

    assert stage.count == FRAMES
    assert payload["count"] == FRAMES
    assert [frame["name"] for frame in payload["frames"]] == [
        f"frame_{index:06d}.png" for index in range(FRAMES)
    ]


def test_a_bad_knob_is_refused_rather_than_guessed_at():
    with pytest.raises(ValueError, match="tolerance must be >= 0"):
        process_settings({"tolerance": -1})
    with pytest.raises(ValueError, match="border must be >= 1"):
        process_settings({"border": 0})
    with pytest.raises(ValueError, match="not a colour"):
        process_settings({"color": "sparkly"})
    with pytest.raises(TypeError, match="soft must be a number"):
        process_settings({"soft": "x"})


def test_the_defaults_sample_the_border_and_key_from_the_edge():
    settings = process_settings({})

    assert settings.color is None
    assert settings.tolerance == 12
    assert settings.soft == 0
    assert settings.despill is False
    assert settings.edges is True
    assert settings.border == 1


def test_the_thumbnail_is_a_png_with_the_background_gone_and_the_eye_kept(stage):
    png, stats = stage.thumbnail(0, {}, SIZE)  # full size, so pixels line up

    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert alpha_at(png, 0, 0) == 0  # background, reachable from the edge
    assert alpha_at(png, 18, 18) == 255  # the square
    assert alpha_at(png, 26, 26) == 255  # the eye: same colour, walled in
    assert stats["color"] == "#ffffff"
    assert 0 < stats["cleared"] < 1
    assert stats["softened"] == 0


def test_everywhere_takes_the_eye_too(stage):
    png, _ = stage.thumbnail(0, {"everywhere": True}, SIZE)

    assert alpha_at(png, 0, 0) == 0
    assert alpha_at(png, 26, 26) == 0


def test_a_named_colour_is_the_one_used(stage):
    _, stats = stage.thumbnail(0, {"color": "#c81e1e"}, SIZE)

    assert stats["color"] == "#c81e1e"
    # Red is nowhere near the border, so the edge-connected key takes nothing.
    assert stats["cleared"] == 0


def test_the_thumbnail_is_shrunk_to_the_width_asked_for(stage):
    png, _ = stage.thumbnail(1, {}, 48)

    with Image.open(BytesIO(png)) as opened:
        assert opened.size == (48, 48)
        assert opened.mode == "RGBA"


def test_the_full_frame_keeps_its_size(stage):
    png = stage.frame_png(2, {"soft": 4, "despill": True})

    with Image.open(BytesIO(png)) as opened:
        assert opened.size == (SIZE, SIZE)
        assert opened.mode == "RGBA"


def test_a_frame_that_is_not_there_is_an_index_error(stage):
    with pytest.raises(IndexError):
        stage.thumbnail(FRAMES, {})


def test_save_writes_the_cutouts_remove_background_would(stage):
    summary = stage.save({"soft": 2})

    assert summary["images"] == FRAMES
    assert 0 < summary["cleared"] < 1
    assert summary["settings"]["soft"] == 2
    assert summary["settings"]["color"] is None
    written = sorted(stage.output.glob("*.png"))
    assert [path.name for path in written] == [
        f"frame_{index:06d}.png" for index in range(FRAMES)
    ]
    assert [Path(c["file"]).name for c in summary["cutouts"]] == [p.name for p in written]
    with Image.open(written[0]) as cutout:
        assert cutout.mode == "RGBA"
        assert cutout.size == (SIZE, SIZE)
        assert cutout.getpixel((0, 0))[3] == 0
    # No manifest: remove-background writes none, so neither does the stage.
    assert not (stage.output / "manifest.json").exists()

    with pytest.raises(FileExistsError, match="restart with --force"):
        stage.save({})


def test_forced_save_writes_over_the_earlier_cutouts(frames, tmp_path):
    output = tmp_path / "cutouts"
    ProcessStage(frames, output=output).save({})
    before = (output / "frame_000000.png").stat().st_mtime_ns

    forced = ProcessStage(frames, output=output, force=True)
    summary = forced.save({"everywhere": True})

    assert summary["images"] == FRAMES
    with Image.open(output / "frame_000000.png") as cutout:
        assert cutout.getpixel((26, 26))[3] == 0  # the eye went this time
    assert (output / "frame_000000.png").stat().st_mtime_ns >= before
