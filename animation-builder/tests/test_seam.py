import math

from PIL import Image, ImageDraw

from animation_builder.seam import difference, loop_seam, small


def dot_at(x: float, y: float, size: int = 96) -> Image.Image:
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(image).ellipse((x - 12, y - 12, x + 12, y + 12), fill=(220, 80, 40, 255))
    return image


def circling(count: int = 8) -> list[Image.Image]:
    """A dot going round: the last frame is one step from the first."""
    return [
        dot_at(48 + 28 * math.cos(2 * math.pi * i / count), 48 + 28 * math.sin(2 * math.pi * i / count))
        for i in range(count)
    ]


def sliding(count: int = 8) -> list[Image.Image]:
    """A dot crossing once: the loop snaps it back to where it started."""
    return [dot_at(14 + i * 9, 48) for i in range(count)]


def test_a_cycle_that_closes_does_not_jump():
    seam = loop_seam(circling())
    assert seam["jumps"] is False
    assert seam["from"] == 7 and seam["to"] == 0
    assert seam["difference"] < 2 * seam["typical"]


def test_a_one_way_slide_jumps_back_at_the_seam():
    seam = loop_seam(sliding())
    assert seam["jumps"] is True
    assert seam["difference"] >= 2 * seam["typical"]


def test_repeats_are_not_counted_as_smooth_steps():
    frames = sliding(4)
    played = [frames[0], frames[0], frames[1], frames[1], frames[2], frames[3]]
    seam = loop_seam(played, sources=[0, 0, 1, 1, 2, 3])
    # Without the zero steps between copies the typical step is the real motion.
    assert seam["typical"] > 0.01
    assert seam["from"] == 3 and seam["to"] == 0


def test_too_few_frames_or_a_seam_on_one_frame_is_not_judged():
    assert loop_seam(sliding(2)) is None
    frames = circling(4)
    assert loop_seam([frames[0], frames[1], frames[2], frames[0]], sources=[0, 1, 2, 0]) is None


def test_difference_is_zero_for_the_same_frame_and_counts_transparency():
    a = small(dot_at(30, 30))
    assert difference(a, a) == 0
    assert difference(a, small(Image.new("RGBA", (96, 96), (0, 0, 0, 0)))) > 0


def _folder(tmp_path, frames, name):
    folder = tmp_path / name
    folder.mkdir()
    for i, frame in enumerate(frames):
        frame.save(folder / f"f_{i}.png")
    return folder


def _run(*args):
    import subprocess
    import sys

    return subprocess.run(
        [sys.executable, "-m", "animation_builder", *[str(a) for a in args]],
        capture_output=True, text=True, check=False,
    )


def test_the_cli_notes_a_loop_that_jumps_and_names_the_fix(tmp_path):
    folder = _folder(tmp_path, sliding(), "slide")
    result = _run(folder, "-o", tmp_path / "slide.gif")
    assert result.returncode == 0, result.stderr
    assert "note: the loop jumps from f_7 back to f_0" in result.stderr
    assert "build-animation <folder> --boomerang" in result.stderr

    import json

    seam = json.loads((tmp_path / "slide.json").read_text(encoding="utf-8"))["loop_seam"]
    assert seam["jumps"] is True


def test_the_cli_is_quiet_about_a_loop_that_closes_and_a_boomerang(tmp_path):
    assert "loop jumps" not in _run(_folder(tmp_path, circling(), "round"), "-o", tmp_path / "r.gif").stderr
    result = _run(_folder(tmp_path, sliding(), "slide"), "-o", tmp_path / "s.gif", "--boomerang")
    assert "loop jumps" not in result.stderr
