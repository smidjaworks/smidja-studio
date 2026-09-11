import json
import subprocess
import sys

import av
import pytest
from PIL import Image

from frame_extractor.extract import iter_frames, write_frames

COLORS = [
    (255, 0, 0),
    (0, 255, 0),
    (0, 0, 255),
    (255, 255, 0),
    (0, 255, 255),
    (255, 0, 255),
]
HOLD = 5  # frames each colour is held for
SIZE = 64
FPS = 10
TOTAL = len(COLORS) * HOLD


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    """A mp4 holding each of six colours for five frames."""
    path = tmp_path_factory.mktemp("video") / "colors.mp4"

    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("libx264", rate=FPS)
        stream.width = SIZE
        stream.height = SIZE
        stream.pix_fmt = "yuv444p"  # no chroma subsampling, so RGB survives
        stream.options = {"crf": "0", "preset": "veryfast", "tune": "stillimage"}

        for color in COLORS:
            frame = av.VideoFrame.from_image(Image.new("RGB", (SIZE, SIZE), color))
            for _ in range(HOLD):
                container.mux(stream.encode(frame))
        container.mux(stream.encode())

    return path


def test_extracts_every_frame(video):
    frames = list(iter_frames(video))

    assert len(frames) == TOTAL
    assert [f.index for f in frames] == list(range(TOTAL))
    assert [round(f.time_s, 3) for f in frames] == [
        round(i / FPS, 3) for i in range(TOTAL)
    ]


def test_max_frames_stops_early(video):
    assert len(list(iter_frames(video, max_frames=2))) == 2


def test_time_range_limits_what_is_decoded(video):
    # Colours 2 and 3 occupy 1.0s-2.0s.
    frames = list(iter_frames(video, start=1.0, end=1.9))

    assert [f.index for f in frames] == list(range(10, 20))
    assert all(1.0 <= f.time_s <= 1.9 for f in frames)


def test_write_frames_produces_pngs_and_a_matching_manifest(video, tmp_path):
    out = tmp_path / "out"
    manifest = write_frames(video, out)

    pngs = sorted(out.glob("*.png"))
    assert len(pngs) == TOTAL
    assert manifest["frames_extracted"] == TOTAL

    on_disk = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert [r["file"] for r in on_disk["frames"]] == [p.name for p in pngs]
    assert on_disk["source"]["fps"] == FPS
    assert on_disk["source"]["width"] == SIZE

    # The saved PNGs really are the six colours, five of each. Compared with a
    # tolerance: even lossless H.264 stores YUV, and the RGB round trip is off
    # by a step or two (pure red comes back as (254, 0, 0)).
    saved = [Image.open(p).convert("RGB").getpixel((SIZE // 2, SIZE // 2)) for p in pngs]
    expected = [color for color in COLORS for _ in range(HOLD)]
    for pixel, want in zip(saved, expected):
        assert max(abs(a - b) for a, b in zip(pixel, want)) <= 3, (pixel, want)


def test_dry_run_writes_nothing(video, tmp_path):
    out = tmp_path / "nothing"
    manifest = write_frames(video, out, dry_run=True)

    assert manifest["frames_extracted"] == TOTAL
    assert not out.exists()


def test_cli_runs_end_to_end(video, tmp_path):
    out = tmp_path / "cli"
    result = subprocess.run(
        [sys.executable, "-m", "frame_extractor", str(video), "-o", str(out)],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert len(list(out.glob("*.png"))) == TOTAL


def test_cli_refuses_a_nonempty_output_dir(video, tmp_path):
    out = tmp_path / "busy"
    out.mkdir()
    (out / "keep.txt").write_text("mine")

    result = subprocess.run(
        [sys.executable, "-m", "frame_extractor", str(video), "-o", str(out)],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 2
    assert "--force" in result.stderr


def test_manifest_records_the_decode_count(video, tmp_path):
    manifest = write_frames(video, tmp_path / "counted", dry_run=True)

    assert manifest["frames_decoded"] == TOTAL
    assert manifest["frames_extracted"] == TOTAL
