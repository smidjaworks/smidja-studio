import json
from fractions import Fraction
from pathlib import Path

import av
import pytest
from conftest import run_cli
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
    assert [round(f.time_s, 3) for f in frames] == [round(i / FPS, 3) for i in range(TOTAL)]


def test_max_frames_stops_early(video):
    assert len(list(iter_frames(video, max_frames=2))) == 2


def test_time_range_limits_what_is_decoded(video):
    # Colours 2 and 3 occupy 1.0s-2.0s.
    frames = list(iter_frames(video, start=1.0, end=1.9))

    assert [f.index for f in frames] == list(range(10, 20))
    assert all(1.0 <= f.time_s <= 1.9 for f in frames)


@pytest.fixture(scope="module")
def keyed_video(tmp_path_factory):
    """Six seconds at 10 fps with a keyframe every five frames, so a seek lands
    well after the first frame."""
    path = tmp_path_factory.mktemp("keyed") / "keyed.mp4"
    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("libx264", rate=FPS)
        stream.width = SIZE
        stream.height = SIZE
        stream.pix_fmt = "yuv420p"
        stream.codec_context.gop_size = 5
        stream.options = {"preset": "veryfast", "keyint_min": "5", "sc_threshold": "0"}
        for index in range(60):
            shade = index * 4
            image = Image.new("RGB", (SIZE, SIZE), (shade, shade, shade))
            container.mux(stream.encode(av.VideoFrame.from_image(image)))
        container.mux(stream.encode())
    return path


def test_a_frame_after_a_seek_keeps_its_source_frame_number(keyed_video):
    frames = list(iter_frames(keyed_video, start=4.0, end=4.4))

    assert [f.index for f in frames] == list(range(40, 45))
    assert [round(f.time_s, 3) for f in frames] == [round(i / FPS, 3) for i in range(40, 45)]


def test_max_frames_below_one_is_refused(video, tmp_path):
    with pytest.raises(ValueError, match="1 or more"):
        list(iter_frames(video, max_frames=0))
    for bad in ("0", "-3"):
        result = run_cli(video, "--max-frames", bad, "-o", tmp_path / "none")
        assert result.returncode == 2
        assert "--max-frames must be 1 or more" in result.stderr
    assert not (tmp_path / "none").exists()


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

    assert manifest["frames_decoded"] == TOTAL
    assert manifest["frames_extracted"] == TOTAL
    assert not out.exists()


def test_cli_runs_end_to_end(video, tmp_path):
    out = tmp_path / "cli"
    result = run_cli(video, "-o", out)

    assert result.returncode == 0, result.stderr
    assert len(list(out.glob("*.png"))) == TOTAL


def test_cli_refuses_a_nonempty_output_dir(video, tmp_path):
    out = tmp_path / "busy"
    out.mkdir()
    (out / "keep.txt").write_text("mine")

    result = run_cli(video, "-o", out)

    assert result.returncode == 2
    assert "--force" in result.stderr


def test_the_manifest_names_the_video_from_its_own_folder_with_lf(video, tmp_path):
    out = tmp_path / "frames" / "colors"
    write_frames(video, out, max_frames=2)

    raw = (out / "manifest.json").read_bytes()
    assert b"\r\n" not in raw and b"\\\\" not in raw
    seen = json.loads(raw)["source"]["path"]
    assert not Path(seen).is_absolute() or video.drive != out.drive
    assert (out / seen).resolve() == video.resolve()


LATE = 2.0  # seconds the late video's first frame sits after 0


@pytest.fixture(scope="module")
def late_video(tmp_path_factory):
    """Three seconds whose stream starts at 2.0 s, as a clip cut with its timestamps kept."""
    path = tmp_path_factory.mktemp("late") / "late.mkv"
    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("libx264", rate=FPS)
        stream.width = SIZE
        stream.height = SIZE
        stream.pix_fmt = "yuv420p"
        stream.codec_context.gop_size = 5
        stream.options = {"preset": "veryfast", "keyint_min": "5", "sc_threshold": "0"}
        for index in range(30):
            frame = av.VideoFrame.from_image(Image.new("RGB", (SIZE, SIZE), (index * 8, 0, 0)))
            frame.pts = index + round(LATE * FPS)
            frame.time_base = Fraction(1, FPS)
            container.mux(stream.encode(frame))
        container.mux(stream.encode())
    return path


def test_times_count_from_the_first_frame_of_a_stream_that_starts_late(late_video):
    with av.open(str(late_video)) as container:
        stream = container.streams.video[0]
        assert float(stream.start_time * stream.time_base) == pytest.approx(LATE)

    first = next(iter_frames(late_video))
    assert first.filename == "frame_000000_t0.000s.png"
    assert [f.index for f in iter_frames(late_video, end=1.0)] == list(range(11))
    late = list(iter_frames(late_video, start=2.5, end=2.7))
    assert [f.index for f in late] == [25, 26, 27]
    assert [round(f.time_s, 3) for f in late] == [2.5, 2.6, 2.7]


def test_a_range_with_no_frame_is_an_error_and_leaves_no_folder(video, tmp_path):
    out = tmp_path / "past"
    result = run_cli(video, "--start", "50", "-o", out)

    assert result.returncode == 1
    assert "no frame of" in result.stderr
    assert not out.exists()


def test_force_replaces_the_frames_of_the_run_before_and_nothing_else(video, tmp_path):
    out = tmp_path / "again"
    assert run_cli(video, "--max-frames", "6", "-o", out).returncode == 0
    (out / "mine.png").write_bytes(b"mine")

    asked = (video, "--start", "0.4", "--end", "0.6", "-o", out, "--force")
    dry = run_cli(*asked, "--dry-run")
    assert "4 files of the last run would be taken out of" in dry.stderr
    result = run_cli(*asked)

    assert result.returncode == 0, result.stderr
    assert "4 files of the last run taken out of" in result.stderr
    assert "1 other picture is in" in result.stderr
    assert sorted(p.name for p in out.iterdir()) == [
        "frame_000004_t0.400s.png",
        "frame_000005_t0.500s.png",
        "frame_000006_t0.600s.png",
        "manifest.json",
        "mine.png",
    ]


def test_force_deletes_only_what_its_own_manifest_lists_in_the_folder(video, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"outside")
    (out / "other.png").write_bytes(b"other")

    # Another tool's manifest: its files are not this tool's to take out.
    (out / "manifest.json").write_text('{"frames_picked": 1, "frames": [{"file": "other.png"}]}')
    write_frames(video, out, max_frames=1, replace=True)
    assert (out / "other.png").exists()

    # This tool's own, pointing out of the folder.
    listed = {"frames_extracted": 1, "frames": [{"file": "../outside.png"}]}
    (out / "manifest.json").write_text(json.dumps(listed))
    write_frames(video, out, max_frames=1, replace=True)
    assert outside.exists()

    # Its own, naming the video it reads.
    clip = out / "clip.mp4"
    clip.write_bytes(video.read_bytes())
    (out / "manifest.json").write_text('{"frames_extracted": 1, "frames": [{"file": "clip.mp4"}]}')
    write_frames(clip, out, max_frames=1, replace=True)
    assert clip.exists()


def test_another_tools_manifest_is_never_written_over(video, tmp_path):
    out = tmp_path / "exp"
    out.mkdir()
    (out / "manifest.json").write_text('{"images": [{"file": "r.png", "seed": 7}]}')
    result = run_cli(video, "-o", out, "--force")
    assert result.returncode == 2 and "is not one this command wrote" in result.stderr
    assert [p.name for p in out.iterdir()] == ["manifest.json"]
    assert "seed" in (out / "manifest.json").read_text()
