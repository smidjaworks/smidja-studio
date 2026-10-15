import io

import pytest
from conftest import write_clip, write_track
from PIL import Image, UnidentifiedImageError

from asset_workbench.thumbs import flatten_over_white, jpeg_thumbnail, thumbnail_of_file


def test_transparency_is_flattened_over_white():
    transparent = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
    flat = flatten_over_white(transparent)
    assert flat.mode == "RGB"
    assert flat.getpixel((0, 0)) == (255, 255, 255)


def test_a_thumbnail_keeps_its_aspect_and_is_a_jpeg():
    image = Image.new("RGB", (200, 100), (10, 20, 30))
    data = jpeg_thumbnail(image, 50)
    assert data[:2] == b"\xff\xd8"  # JPEG magic
    assert Image.open(io.BytesIO(data)).size == (50, 25)


def test_thumbnail_of_file_reads_an_image_off_disk(tmp_path):
    path = tmp_path / "a.png"
    Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(path)
    data = thumbnail_of_file(path, 32)
    assert data[:2] == b"\xff\xd8"


def test_a_clips_thumbnail_is_its_first_frame(tmp_path):
    clip = write_clip(tmp_path / "wan.mp4", colour=(30, 160, 60))

    thumb = Image.open(io.BytesIO(thumbnail_of_file(clip, 32)))

    assert thumb.size == (32, 24)
    r, g, b = thumb.getpixel((16, 12))
    assert g > 120 and r < 80 and b < 100


def test_a_tracks_thumbnail_is_its_waveform_in_the_audio_colour(tmp_path):
    track = write_track(tmp_path / "song.wav")

    thumb = Image.open(io.BytesIO(thumbnail_of_file(track, 320))).convert("RGB")

    # Every bar crosses the middle row, in teal; the corner above them is the dark panel.
    middle = [thumb.getpixel((x, 90)) for x in range(320)]
    assert max(g for _, g, _ in middle) > 180
    assert all(r < g for r, g, _ in middle if g > 120)
    assert max(thumb.getpixel((2, 2))) < 60


def test_an_unreadable_clip_is_refused_as_an_unreadable_picture(tmp_path):
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(b"not a video")

    with pytest.raises(UnidentifiedImageError):
        thumbnail_of_file(broken, 32)
