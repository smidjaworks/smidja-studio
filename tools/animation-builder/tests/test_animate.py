"""Building the three formats, and driving the whole thing from the CLI."""

import json
import os
from pathlib import Path

import pytest
from conftest import run_cli
from PIL import Image

from animation_builder.animate import resolve_format, shared_palette, write_animation
from animation_builder.timing import parse_hold, parse_repeat


@pytest.fixture
def folder(tmp_path):
    """Six frames of a dot crossing a transparent canvas.

    Every frame differs from the one before it, which matters: the GIF encoder
    merges frames identical to their predecessor and the counts would stop
    lining up.
    """
    source = tmp_path / "run"
    source.mkdir()
    for index in range(6):
        image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        image.putpixel((index, index), (255, 0, 0, 255))
        image.save(source / f"frame_{index}.png")
    return source


def delays(path):
    """Every frame's delay, read back off the written file."""
    out = []
    with Image.open(path) as opened:
        for index in range(opened.n_frames):
            opened.seek(index)
            # WebP only fills in the delay once the frame is actually loaded.
            opened.load()
            out.append(opened.info.get("duration"))
    return out


def frame_count(path):
    with Image.open(path) as opened:
        return opened.n_frames


# --- what comes out -------------------------------------------------------


@pytest.mark.parametrize("name", ["out.gif", "out.png", "out.webp"])
def test_every_format_gets_one_frame_per_image(folder, tmp_path, name):
    output = tmp_path / name
    write_animation(folder, output, duration=100)
    assert frame_count(output) == 6


def test_the_frames_come_out_in_natural_order(tmp_path):
    source = tmp_path / "run"
    source.mkdir()
    for index in (1, 2, 10):
        Image.new("RGBA", (4, 4), (index, 0, 0, 255)).save(source / f"frame_{index}.png")

    manifest = write_animation(source, tmp_path / "out.png", duration=100)
    assert [f["name"] for f in manifest["frames"]] == ["frame_1", "frame_2", "frame_10"]


def test_a_single_image_still_makes_an_animation(tmp_path):
    source = tmp_path / "one"
    source.mkdir()
    Image.new("RGBA", (4, 4), (255, 0, 0, 255)).save(source / "only.png")

    manifest = write_animation(source, tmp_path / "out.png", duration=100)
    assert manifest["animation"]["frames"] == 1


def test_an_empty_folder_is_an_error(tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(ValueError, match="no images in"):
        write_animation(tmp_path / "empty", tmp_path / "out.gif")


def test_frames_of_different_sizes_need_a_resize_to_settle_them(tmp_path):
    source = tmp_path / "mixed"
    source.mkdir()
    Image.new("RGBA", (8, 8)).save(source / "a.png")
    Image.new("RGBA", (4, 4)).save(source / "b.png")

    with pytest.raises(ValueError, match="not all the same size"):
        write_animation(source, tmp_path / "out.gif")

    manifest = write_animation(source, tmp_path / "out.gif", resize=(6, 6))
    assert manifest["animation"]["width"] == 6


# --- timing on disk -------------------------------------------------------


def test_gif_delays_are_written_in_hundredths_and_the_manifest_says_so(folder, tmp_path):
    output = tmp_path / "out.gif"
    manifest = write_animation(folder, output, fps=12)

    assert delays(output) == [80] * 6
    assert [f["duration_ms"] for f in manifest["frames"]] == [83] * 6
    assert [f["effective_ms"] for f in manifest["frames"]] == [80] * 6
    assert manifest["animation"]["duration_ms"] == 480


@pytest.mark.parametrize("name", ["out.png", "out.webp"])
def test_apng_and_webp_keep_the_millisecond_they_were_given(folder, tmp_path, name):
    output = tmp_path / name
    manifest = write_animation(folder, output, fps=12)

    assert delays(output) == [83] * 6
    assert [f["effective_ms"] for f in manifest["frames"]] == [83] * 6


def test_a_hold_lands_on_the_frame_it_names(folder, tmp_path):
    output = tmp_path / "out.png"
    write_animation(folder, output, duration=100, holds=[parse_hold("last=400")])
    assert delays(output) == [100, 100, 100, 100, 100, 400]


def test_a_duration_pattern_tiles_across_the_folder(folder, tmp_path):
    output = tmp_path / "out.png"
    write_animation(folder, output, durations=[60, 200, 60])
    assert delays(output) == [60, 200, 60, 60, 200, 60]


def test_start_times_add_up_to_the_reported_total(folder, tmp_path):
    manifest = write_animation(folder, tmp_path / "out.png", duration=100)
    last = manifest["frames"][-1]

    assert last["start_ms"] + last["duration_ms"] == manifest["animation"]["duration_ms"]


# --- formats --------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "expected"),
    [("a.gif", "gif"), ("a.png", "apng"), ("a.apng", "apng"), ("a.webp", "webp")],
)
def test_the_format_comes_from_the_output_suffix(tmp_path, name, expected):
    assert resolve_format(tmp_path / name) == expected


def test_the_format_flag_and_a_clashing_suffix_are_refused(tmp_path):
    with pytest.raises(ValueError, match="disagree"):
        resolve_format(tmp_path / "a.gif", "webp")


def test_an_unknown_suffix_needs_the_format_flag(tmp_path):
    with pytest.raises(ValueError, match="cannot tell the format"):
        resolve_format(tmp_path / "a.bin")

    assert resolve_format(tmp_path / "a.bin", "gif") == "gif"


def test_a_transparent_gif_holds_a_palette_slot_back_for_the_hole(folder, tmp_path):
    output = tmp_path / "out.gif"
    write_animation(folder, output, duration=100)

    with Image.open(output) as opened:
        assert opened.info["transparency"] == 255


def test_one_palette_serves_every_gif_frame(folder, tmp_path):
    """Palette flicker is the defect this guards.

    A frame carrying its own idea of the colours makes the animation shimmer,
    so every table in the file has to be the same bytes.
    """
    output = tmp_path / "out.gif"
    write_animation(folder, output, duration=100)
    assert len(set(_colour_tables(output))) == 1


@pytest.mark.parametrize("name", ["out.png", "out.webp"])
def test_apng_and_webp_keep_their_alpha(folder, tmp_path, name):
    output = tmp_path / name
    write_animation(folder, output, duration=100)

    with Image.open(output) as opened:
        assert opened.convert("RGBA").getchannel("A").getextrema()[0] == 0


def test_a_background_flattens_every_frame(folder, tmp_path):
    output = tmp_path / "out.png"
    write_animation(folder, output, duration=100, background=(0, 0, 255, 255))

    with Image.open(output) as opened:
        assert opened.convert("RGBA").getpixel((7, 0)) == (0, 0, 255, 255)


def test_a_webp_wider_than_the_format_allows_is_refused(tmp_path):
    source = tmp_path / "huge"
    source.mkdir()
    Image.new("RGBA", (4, 4)).save(source / "a.png")

    with pytest.raises(ValueError, match="webp cannot store a side"):
        write_animation(source, tmp_path / "out.webp", resize=(20000, 4))


# --- order and size, end to end -------------------------------------------


def test_the_record_names_its_source_folder_from_the_animation(folder, tmp_path):
    manifest = write_animation(folder, tmp_path / "out" / "run.gif", duration=100)

    expected = Path(os.path.relpath(folder, tmp_path / "out")).as_posix()
    assert manifest["source"]["dir"] == expected
    assert (tmp_path / "out" / manifest["source"]["dir"]).resolve() == folder.resolve()


def test_a_boomerang_writes_more_frames_than_there_are_images(folder, tmp_path):
    output = tmp_path / "out.png"
    manifest = write_animation(folder, output, duration=100, boomerang=True)

    assert frame_count(output) == 10
    assert manifest["source"]["count"] == 6
    assert [f["source_index"] for f in manifest["frames"]] == [
        0,
        1,
        2,
        3,
        4,
        5,
        4,
        3,
        2,
        1,
    ]


def test_a_repeated_frame_lands_in_the_file_where_it_stood(folder, tmp_path):
    output = tmp_path / "out.png"
    manifest = write_animation(folder, output, duration=100, repeats=[parse_repeat("2=2")])

    assert frame_count(output) == 7
    assert [f["source_index"] for f in manifest["frames"]] == [
        0,
        1,
        2,
        2,
        3,
        4,
        5,
    ]
    assert [f["name"] for f in manifest["frames"]][2:4] == ["frame_2", "frame_2"]


def test_each_copy_of_a_repeated_frame_lasts_as_long_as_the_frame(folder, tmp_path):
    output = tmp_path / "out.png"
    write_animation(folder, output, duration=100, repeats=[parse_repeat("last=3")])

    assert delays(output) == [100] * 8


def test_a_repeated_frame_is_timed_by_the_knobs_not_the_copies(folder, tmp_path):
    output = tmp_path / "out.png"
    write_animation(
        folder,
        output,
        duration=100,
        holds=[parse_hold("2=400")],
        repeats=[parse_repeat("2=2")],
    )

    assert delays(output) == [100, 100, 400, 400, 100, 100, 100]


def test_scaling_changes_the_canvas_and_the_manifest_agrees(folder, tmp_path):
    output = tmp_path / "out.png"
    manifest = write_animation(folder, output, duration=100, scale=4)

    assert manifest["animation"]["width"] == 32
    with Image.open(output) as opened:
        assert opened.size == (32, 32)


# --- the manifest ---------------------------------------------------------


def test_the_manifest_lands_next_to_the_animation(folder, tmp_path):
    output = tmp_path / "out.gif"
    write_animation(folder, output, duration=100)

    written = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    assert written["animation"]["file"] == "out.gif"
    assert len(written["frames"]) == 6


def test_the_manifest_records_the_settings_it_was_given(folder, tmp_path):
    manifest = write_animation(
        folder, tmp_path / "out.gif", duration=100, holds=[parse_hold("last=400")]
    )
    assert manifest["settings"]["duration"] == 100
    assert manifest["settings"]["holds"] == ["last=400"]


def test_the_manifest_records_repeats_as_written(folder, tmp_path):
    manifest = write_animation(
        folder, tmp_path / "out.gif", duration=100, repeats=[parse_repeat("last=3")]
    )
    assert manifest["settings"]["repeats"] == ["last=3"]


def test_dry_run_reports_the_animation_without_writing_it(folder, tmp_path):
    output = tmp_path / "out.gif"
    manifest = write_animation(folder, output, duration=100, dry_run=True)

    assert manifest["animation"]["frames"] == 6
    assert manifest["animation"]["stored_frames"] is None
    assert not output.exists()
    assert not (tmp_path / "out.json").exists()


# --- the CLI --------------------------------------------------------------


def test_cli_writes_an_animation_and_its_manifest(folder, tmp_path):
    output = tmp_path / "out.gif"
    result = run_cli(folder, "-o", output, "--fps", "8")

    assert result.returncode == 0, result.stderr
    assert output.exists()
    assert (tmp_path / "out.json").exists()
    assert "6 frames" in result.stderr


def test_cli_repeats_a_frame_into_the_animation(folder, tmp_path):
    output = tmp_path / "out.png"
    result = run_cli(folder, "-o", output, "--fps", "8", "--repeat", "2=2")

    assert result.returncode == 0, result.stderr
    assert "7 frames" in result.stderr
    assert frame_count(output) == 7


def test_the_cli_says_when_a_gif_merged_the_repeated_copies(folder, tmp_path):
    """A repeated frame is identical to its twin, and gif drops the twin.

    The summary still counts the frames asked for, and the advisory note says
    where the copies went -- honest about it rather than letting the count
    imply they all reached the file.
    """
    output = tmp_path / "out.gif"
    result = run_cli(folder, "-o", output, "--fps", "8", "--repeat", "2=2")

    assert result.returncode == 0, result.stderr
    assert frame_count(output) == 6
    assert "only 6 of 7 frames reached the file" in result.stderr


def test_cli_refuses_to_overwrite_without_force(folder, tmp_path):
    output = tmp_path / "out.gif"
    assert run_cli(folder, "-o", output).returncode == 0

    again = run_cli(folder, "-o", output)
    assert again.returncode == 2
    assert "already exists" in again.stderr
    assert run_cli(folder, "-o", output, "--force").returncode == 0


def test_cli_never_builds_an_animation_into_itself(folder):
    output = folder / "out.gif"
    assert run_cli(folder, "-o", output).returncode == 0
    before = output.read_bytes()
    for more in ((), ("--force",)):
        again = run_cli(folder, "-o", output, *more)
        assert again.returncode == 2 and "a picture it is built from" in again.stderr
    assert output.read_bytes() == before


def test_cli_dry_run_writes_nothing(folder, tmp_path):
    output = tmp_path / "out.gif"
    result = run_cli(folder, "-o", output, "--dry-run")

    assert result.returncode == 0
    assert "nothing written" in result.stderr
    assert not output.exists()


def test_cli_reports_a_missing_folder(tmp_path):
    result = run_cli(tmp_path / "nowhere", "-o", tmp_path / "out.gif")
    assert result.returncode == 2
    assert "no such folder" in result.stderr


@pytest.mark.parametrize(
    "args, message",
    [
        (["--durations", "abc"], "error:"),
        (["--durations", "100x0"], "error:"),
        (["--hold", "x=1"], "error:"),
        (["--repeat", "x=1"], "error:"),
        (["--repeat", "3=0"], "error:"),
        (["--background", "not-a-colour"], "error:"),
        (["--resize", "wide"], "error:"),
        (["--durations", "80,90,100,110"], "does not fit 6 frames"),
        (["--fps", "8", "-d", "100"], "not allowed with"),
        (["--colors", "1"], "error:"),
        (["--quality", "101"], "error:"),
        (["--loop", "-1"], "error:"),
    ],
)
def test_cli_rejects_a_bad_value(folder, tmp_path, args, message):
    result = run_cli(folder, "-o", tmp_path / "out.gif", *args)
    assert result.returncode == 2
    assert message in result.stderr


def test_cli_says_what_gif_did_to_the_timings(folder, tmp_path):
    result = run_cli(folder, "-o", tmp_path / "out.gif", "--fps", "12")
    assert "hundredths of a second" in result.stderr


def test_cli_says_when_the_whole_thing_is_a_flicker(tmp_path):
    source = tmp_path / "blink"
    source.mkdir()
    for index in range(3):
        Image.new("RGBA", (4, 4), (index * 80, 0, 0, 255)).save(source / f"frame_{index}.png")

    result = run_cli(source, "-o", tmp_path / "out.png", "-d", "40")
    assert "reads as a flicker" in result.stderr


def test_cli_suggests_a_smoother_filter_when_scaling_down(folder, tmp_path):
    result = run_cli(folder, "-o", tmp_path / "out.png", "--scale", "0.5")
    assert "ragged" in result.stderr


def _colour_tables(path):
    """Every colour table in a GIF: the global one, then any local ones.

    Pillow will not read these back, so the file is walked by hand.
    """
    data = path.read_bytes()
    flags = data[10]
    size = 2 << (flags & 7)
    tables = [bytes(data[13 : 13 + size * 3])]
    index = 13 + size * 3

    def skip(at):
        while data[at]:
            at += 1 + data[at]
        return at + 1

    while index < len(data) and data[index] != 0x3B:
        if data[index] == 0x21:
            index = skip(index + 2)
        elif data[index] == 0x2C:
            local = data[index + 9]
            index += 10
            if local & 0x80:
                entries = (2 << (local & 7)) * 3
                tables.append(bytes(data[index : index + entries]))
                index += entries
            index = skip(index + 1)
        else:
            break
    return tables


def _palette_colours(master):
    flat = master.getpalette() or []
    return {tuple(flat[i : i + 3]) for i in range(0, len(flat), 3)}


def test_the_shared_palette_spends_no_slot_on_the_colour_under_the_holes():
    frame = Image.new("RGBA", (8, 8), (255, 0, 255, 0))  # a magenta key, fully clear
    frame.paste((255, 0, 0, 255), (0, 0, 4, 8))
    frame.paste((0, 0, 255, 255), (4, 0, 8, 4))
    colours = _palette_colours(shared_palette([frame], 255))
    assert (255, 0, 255) not in colours
    assert {(255, 0, 0), (0, 0, 255)} <= colours


def test_the_shared_palette_samples_the_whole_animation_not_its_first_64_frames():
    frames = [Image.new("RGBA", (2, 2), (index, 255 - index, 7, 255)) for index in range(100)]
    colours = _palette_colours(shared_palette(frames, 255))
    assert (98, 157, 7) in colours


@pytest.mark.parametrize(("plays", "gif_loop"), [(0, 0), (1, None), (3, 2)])
def test_loop_counts_plays_in_every_format(folder, tmp_path, plays, gif_loop):
    gif, apng = tmp_path / "a.gif", tmp_path / "a.png"
    write_animation(folder, gif, duration=100, loop=plays)
    write_animation(folder, apng, duration=100, loop=plays)
    with Image.open(gif) as opened:
        assert opened.info.get("loop") == gif_loop
    with Image.open(apng) as opened:
        assert opened.info["loop"] == plays
