import colorsys
import json
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image

from sprite_packer.recolour import (
    EXACT_SHADES,
    MAX_GROUPS,
    assign,
    check_look,
    check_table,
    find_groups,
    folder_groups,
    oklab,
    recolour,
    recolour_folder,
    recolour_image,
    srgb,
    tone_of,
)

# A robe in four reds, hair in three blues, an outline, a highlight and a grey buckle.
REDS = [(90, 20, 24), (140, 30, 34), (190, 44, 48), (230, 80, 80)]
BLUES = [(24, 40, 110), (40, 70, 170), (80, 120, 220)]
BLACK, WHITE, GREY = (12, 12, 14), (250, 250, 248), (128, 128, 130)


def sprite(seed: int = 0, size: int = 24) -> Image.Image:
    """A frame of pixel art: bands of the colours above on a see-through ground."""
    rng = np.random.default_rng(seed)
    pixels = np.zeros((size, size, 4), np.uint8)
    bands = [*REDS, *BLUES, BLACK, WHITE, GREY]
    for y in range(2, size - 2):
        for x in range(2, size - 2):
            pixels[y, x, :3] = bands[(y + int(rng.integers(2))) * len(bands) // size % len(bands)]
            pixels[y, x, 3] = 255
    pixels[3, 3] = (*REDS[1], 128)  # a soft edge
    return Image.fromarray(pixels, "RGBA")


def frames(count: int = 3) -> list[Image.Image]:
    return [sprite(seed) for seed in range(count)]


def group_holding(table, colour):
    wanted = "#{:02x}{:02x}{:02x}".format(*colour)
    return next(g for g in table["groups"] if wanted in [s["colour"] for s in g["shades"]])


def lightness(colours) -> np.ndarray:
    """OKLab lightness of colours given as tuples or as #rrggbb."""
    as_bytes = [
        tuple(int(c[i : i + 2], 16) for i in (1, 3, 5)) if isinstance(c, str) else c
        for c in colours
    ]
    return oklab(np.array(as_bytes, np.uint8).reshape(-1, 3))[:, 0]


def after_of(was: np.ndarray, now: np.ndarray, colour) -> tuple:
    """What an opaque pixel of ``colour`` became."""
    y, x = np.argwhere((was[..., :3] == colour).all(axis=2) & (was[..., 3] == 255))[0]
    return tuple(int(c) for c in now[y, x, :3])


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "sprite_packer.recolour_cli", *[str(a) for a in args]],
        capture_output=True,
        text=True,
        check=False,
    )


# ---- colour ----


def test_oklab_and_back_gives_the_same_bytes():
    rng = np.random.default_rng(3)
    colours = rng.integers(0, 256, (500, 3)).astype(np.uint8)
    assert np.array_equal(srgb(oklab(colours)), colours)


def test_a_tone_names_the_hue_and_greys_have_none():
    assert tone_of("#c81e1e") == "red"
    assert tone_of("#2850c8") == "blue"
    assert tone_of("#28a03c") == "green"
    assert tone_of("#808082") == "grey"
    assert tone_of("#0a0a0a") == "black"
    assert tone_of("#fafafa") == "white"
    assert tone_of("#6b4423") == "brown"


# ---- finding ----


def test_the_shades_of_one_hue_are_one_group_dark_to_light():
    table = find_groups(frames())
    reds = group_holding(table, REDS[0])
    assert [s["colour"] for s in reds["shades"]] == ["#{:02x}{:02x}{:02x}".format(*c) for c in REDS]
    assert reds["tone"] == "red"
    blues = group_holding(table, BLUES[0])
    assert len(blues["shades"]) == len(BLUES) and blues["id"] != reds["id"]
    assert list(lightness([s["colour"] for s in blues["shades"]])) == sorted(
        lightness([s["colour"] for s in blues["shades"]])
    )


def test_black_white_and_grey_are_groups_of_their_own():
    table = find_groups(frames())
    tones = {group_holding(table, c)["tone"] for c in (BLACK, WHITE, GREY)}
    assert tones == {"black", "white", "grey"}
    assert len({group_holding(table, c)["id"] for c in (BLACK, WHITE, GREY, REDS[0])}) == 4


def test_finding_is_the_same_every_time_and_counts_every_opaque_pixel():
    first, again = find_groups(frames()), find_groups(frames())
    assert first == again
    assert first["frames"] == 3 and not first["reduced"] and first["merged"] == 0
    opaque = sum(int((np.asarray(f)[..., 3] > 0).sum()) for f in frames())
    assert first["pixels"] == opaque == sum(g["count"] for g in first["groups"])
    assert [g["id"] for g in first["groups"]] == [f"g{n + 1}" for n in range(len(first["groups"]))]
    counts = [g["count"] for g in first["groups"]]
    assert counts == sorted(counts, reverse=True)


def test_a_group_stands_for_itself_by_one_of_its_own_shades():
    for group in find_groups(frames())["groups"]:
        assert group["colour"] in [s["colour"] for s in group["shades"]]


def test_a_set_with_no_opaque_pixel_has_no_groups():
    table = find_groups([Image.new("RGBA", (8, 8), (255, 0, 0, 0))])
    assert table["groups"] == [] and table["pixels"] == 0 and table["frames"] == 1


def test_a_render_with_thousands_of_colours_is_gathered_into_few_shades():
    rng = np.random.default_rng(7)
    pixels = np.zeros((96, 96, 4), np.uint8)
    pixels[..., 3] = 255
    pixels[:48, :, :3] = np.array(REDS[2]) + rng.integers(-30, 31, (48, 96, 3))
    pixels[48:, :, :3] = np.array(BLUES[1]) + rng.integers(-20, 21, (48, 96, 3))
    table = find_groups([Image.fromarray(pixels, "RGBA")])
    shades = sum(len(g["shades"]) for g in table["groups"])
    assert table["colours"] > EXACT_SHADES and shades <= EXACT_SHADES
    assert len(table["groups"]) <= MAX_GROUPS
    assert sum(g["count"] for g in table["groups"]) == 96 * 96
    assert {"red", "blue"} <= {g["tone"] for g in table["groups"]}
    assert table == find_groups([Image.fromarray(pixels, "RGBA")])


def test_more_hues_than_the_cap_are_folded_into_their_nearest():
    # A wheel of thirty saturated hues, 12 degrees apart.
    pixels = np.zeros((1, 360, 4), np.uint8)
    for x in range(360):
        r, g, b = colorsys.hsv_to_rgb((x // 12) * 12 / 360, 1.0, 0.85)
        pixels[0, x] = (round(r * 255), round(g * 255), round(b * 255), 255)
    table = find_groups([Image.fromarray(pixels, "RGBA")])
    assert len(table["groups"]) <= MAX_GROUPS
    assert sum(g["count"] for g in table["groups"]) == 360


def test_progress_hears_each_frame():
    heard = []
    find_groups(frames(), on_progress=lambda done, total: heard.append((done, total)), total=3)
    assert heard == [(1, 3), (2, 3), (3, 3)]


# ---- membership ----


def test_a_pixel_is_in_the_group_of_its_nearest_shade():
    table = find_groups(frames())
    reds = table["groups"].index(group_holding(table, REDS[0]))
    blues = table["groups"].index(group_holding(table, BLUES[0]))
    asked = np.array([REDS[1], (150, 36, 40), BLUES[2], (70, 110, 215)], np.uint8)
    assert list(assign(asked, table)) == [reds, reds, blues, blues]


# ---- recolouring ----


def test_a_hue_turn_moves_one_group_and_keeps_its_shading():
    table = find_groups(frames())
    reds = group_holding(table, REDS[0])
    before = frames()[0]
    after = recolour_image(before, table, {"groups": {reds["id"]: {"hue": 120.0}}})
    was, now = np.asarray(before), np.asarray(after)
    assert np.array_equal(was[..., 3], now[..., 3])
    moved = (was[..., :3] != now[..., :3]).any(axis=2)
    in_reds = np.isin(
        was[..., 0].astype(int) << 16 | was[..., 1].astype(int) << 8 | was[..., 2],
        [r << 16 | g << 8 | b for r, g, b in REDS],
    ) & (was[..., 3] > 0)
    assert np.array_equal(moved, in_reds)
    # Each shade keeps its lightness, so the ramp still runs dark to light, in the new hue.
    shades = [after_of(was, now, colour) for colour in REDS]
    assert list(lightness(shades)) == sorted(lightness(shades))
    assert np.allclose(lightness(shades), lightness(REDS), atol=0.02)
    assert {tone_of("#{:02x}{:02x}{:02x}".format(*s)) for s in shades} == {"green"}


def test_groups_the_look_leaves_alone_are_byte_for_byte():
    table = find_groups(frames())
    before = frames()[1]
    assert recolour_image(before, table, {"groups": {}}).tobytes() == before.tobytes()
    still = {"groups": {g["id"]: {"hue": 0.0, "saturation": 1.0} for g in table["groups"]}}
    assert recolour_image(before, table, still).tobytes() == before.tobytes()


def test_a_see_through_pixel_keeps_its_hidden_colour():
    image = Image.new("RGBA", (2, 1), (*REDS[1], 0))
    image.putpixel((1, 0), (*REDS[1], 255))
    table = find_groups([image])
    after = recolour_image(image, table, {"groups": {"g1": {"hue": 90.0}}})
    assert after.getpixel((0, 0)) == (*REDS[1], 0)
    assert after.getpixel((1, 0))[:3] != REDS[1]


def test_a_target_colour_takes_the_group_there_and_keeps_the_steps():
    table = find_groups(frames())
    reds = group_holding(table, REDS[0])
    target = "#2a8a3a"
    strip = Image.new("RGBA", (len(REDS), 1))
    strip.putdata([(*c, 255) for c in REDS])
    after = recolour_image(strip, table, {"groups": {reds["id"]: {"target": target}}})
    got = [after.getpixel((x, 0))[:3] for x in range(len(REDS))]
    assert {tone_of("#{:02x}{:02x}{:02x}".format(*c)) for c in got} == {"green"}
    assert list(lightness(got)) == sorted(lightness(got))
    # The shade standing for the group lands on the target itself.
    place = [s["colour"] for s in reds["shades"]].index(reds["colour"])
    assert "#{:02x}{:02x}{:02x}".format(*got[place]) == target


def test_flat_fills_the_group_with_the_target():
    table = find_groups(frames())
    reds = group_holding(table, REDS[0])
    strip = Image.new("RGBA", (len(REDS), 1))
    strip.putdata([(*c, 200) for c in REDS])
    look = {"groups": {reds["id"]: {"target": "#102030", "flat": True}}}
    after = recolour_image(strip, table, look)
    assert [after.getpixel((x, 0)) for x in range(len(REDS))] == [(16, 32, 48, 200)] * len(REDS)


def test_saturation_and_lightness_move_a_group():
    table = find_groups(frames())
    reds = group_holding(table, REDS[0])
    strip = Image.new("RGBA", (1, 1), (*REDS[2], 255))
    grey = recolour_image(strip, table, {"groups": {reds["id"]: {"saturation": 0.0}}})
    r, g, b, _ = grey.getpixel((0, 0))
    assert max(r, g, b) - min(r, g, b) <= 1
    lighter = recolour_image(strip, table, {"groups": {reds["id"]: {"lightness": 20.0}}})
    assert lightness([lighter.getpixel((0, 0))[:3]])[0] > lightness([REDS[2]])[0] + 0.1


def test_recolour_does_every_frame_and_says_how_far_it_is():
    table = find_groups(frames())
    reds = group_holding(table, REDS[0])
    heard = []
    out = recolour(
        frames(),
        table,
        {"groups": {reds["id"]: {"hue": 60.0}}},
        on_progress=lambda done, total: heard.append(done),
        total=3,
    )
    assert len(out) == 3 and heard == [1, 2, 3]
    assert all(a.tobytes() != b.tobytes() for a, b in zip(out, frames()))


# ---- JSON ----


def test_a_table_read_back_is_the_table_and_keeps_a_name_and_a_lock():
    table = find_groups(frames())
    table["groups"][0]["name"] = "robe"
    table["groups"][1]["locked"] = True
    assert check_table(json.loads(json.dumps(table))) == table


def test_a_table_joined_by_hand_reads_as_one_found():
    table = find_groups(frames())
    reds, blues = group_holding(table, REDS[0]), group_holding(table, BLUES[0])
    joined = {**reds, "shades": blues["shades"] + reds["shades"]}
    rest = [g for g in table["groups"] if g["id"] not in (reds["id"], blues["id"])]
    read = check_table({**table, "groups": [joined, *rest]})
    group = next(g for g in read["groups"] if g["id"] == reds["id"])
    assert group["count"] == reds["count"] + blues["count"]
    assert list(lightness([s["colour"] for s in group["shades"]])) == sorted(
        lightness([s["colour"] for s in group["shades"]])
    )


@pytest.mark.parametrize(
    "broken, says",
    [
        ([], "must be an object"),
        ({"groups": [{"id": "robe", "shades": [{"colour": "#000000"}]}]}, "id must look like g1"),
        ({"groups": [{"id": "g1", "shades": []}]}, "at least one shade"),
        ({"groups": [{"id": "g1", "shades": [{"colour": "red"}]}]}, "a colour like"),
        (
            {
                "groups": [
                    {"id": "g1", "shades": [{"colour": "#000000"}]},
                    {"id": "g2", "shades": [{"colour": "#000000"}]},
                ]
            },
            "in two groups",
        ),
    ],
)
def test_a_broken_table_is_refused(broken, says):
    with pytest.raises(ValueError, match=says):
        check_table(broken)


@pytest.mark.parametrize(
    "broken, says",
    [
        ({}, "a look is"),
        ({"groups": {"g1": {"hue": 400}}}, "hue must be a number from -180 to 180"),
        ({"groups": {"g1": {"tint": 1}}}, "unknown tint"),
        ({"groups": {"g1": {"flat": True}}}, "needs one"),
        ({"groups": {"g99": {"hue": 10}}}, "do not have"),
    ],
)
def test_a_broken_look_is_refused(broken, says):
    with pytest.raises(ValueError, match=says):
        check_look(broken, find_groups(frames()))


# ---- a folder, and the command ----


@pytest.fixture
def folder(tmp_path):
    source = tmp_path / "fox"
    source.mkdir()
    for index, frame in enumerate(frames()):
        frame.save(source / f"frame_{index}.png")
    return source


def test_a_folder_is_recoloured_into_a_copy_with_a_manifest(folder, tmp_path):
    table = folder_groups(folder)
    reds = group_holding(table, REDS[0])
    out = tmp_path / "fox-green"
    manifest = recolour_folder(folder, out, {"groups": {reds["id"]: {"hue": 120.0}}})
    assert sorted(p.name for p in out.iterdir()) == [
        "frame_0.png",
        "frame_1.png",
        "frame_2.png",
        "manifest.json",
    ]
    assert manifest == json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source"] == "../fox" and manifest["count"] == 3
    assert all(file["changed"] > 0 for file in manifest["files"])
    assert manifest["table"] == table
    # The source is as it was.
    assert Image.open(folder / "frame_0.png").tobytes() == frames()[0].tobytes()


def test_a_source_no_relative_path_reaches_is_named_in_full(folder, tmp_path, monkeypatch):
    """On Windows a folder on another drive than the copy has no relative path to it."""
    import os

    def no_path(*_: object) -> str:
        raise ValueError("path is on mount 'D:', start on mount 'C:'")

    monkeypatch.setattr(os.path, "relpath", no_path)
    table = folder_groups(folder)
    manifest = recolour_folder(folder, tmp_path / "copy", {"groups": {}}, table=table)

    assert manifest["source"] == str(folder.resolve())


def test_a_dry_run_counts_and_writes_nothing(folder, tmp_path):
    out = tmp_path / "nowhere"
    manifest = recolour_folder(folder, out, {"groups": {"g1": {"hue": 30.0}}}, dry_run=True)
    assert manifest["count"] == 3 and not out.exists()


def test_the_command_prints_the_groups_as_json(folder):
    done = run_cli(folder, "--groups")
    assert done.returncode == 0
    assert json.loads(done.stdout) == folder_groups(folder)
    assert "groups in 3 frames" in done.stderr
    quiet = run_cli(folder, "--groups", "-q")
    assert quiet.stderr == "" and json.loads(quiet.stdout) == folder_groups(folder)


def test_the_command_writes_a_copy_from_a_look_file(folder, tmp_path):
    table = folder_groups(folder)
    reds = group_holding(table, REDS[0])
    look = tmp_path / "green.json"
    look.write_text(json.dumps({"table": table, "groups": {reds["id"]: {"hue": 120}}}))
    out = tmp_path / "out"
    done = run_cli(folder, "--look", look, "-o", out)
    assert done.returncode == 0, done.stderr
    assert f"3 frames recoloured ({reds['id']})" in done.stderr
    assert f"written to {out}" in done.stderr
    assert (out / "frame_2.png").is_file()
    again = run_cli(folder, "--look", look, "-o", out)
    assert again.returncode == 2 and "is not empty; pass --force" in again.stderr
    assert run_cli(folder, "--look", look, "-o", out, "--force").returncode == 0


def test_force_replaces_the_frames_of_the_run_before_and_nothing_else(folder, tmp_path):
    (folder / "side").mkdir()
    (folder / "frame_1.png").rename(folder / "side" / "frame_1.png")
    look, out = tmp_path / "same.json", tmp_path / "out"
    look.write_text('{"groups": {}}')
    asked = (folder, "--look", look, "-o", out, "--recursive")
    assert run_cli(*asked).returncode == 0
    (out / "mine.png").write_bytes(b"mine")
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"outside")
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"].append({"file": "../outside.png", "changed": 0})
    (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (folder / "side" / "frame_1.png").unlink()

    dry = run_cli(*asked, "--force", "--dry-run")
    assert dry.returncode == 0
    assert "1 file of the last run would be taken out of" in dry.stderr
    assert (out / "side" / "frame_1.png").exists()
    forced = run_cli(*asked, "--force")
    assert forced.returncode == 0
    assert "1 file of the last run taken out of" in forced.stderr
    assert "1 other picture is in" in forced.stderr

    assert sorted(p.name for p in out.rglob("*") if p.is_file()) == [
        "frame_0.png",
        "frame_2.png",
        "manifest.json",
        "mine.png",
    ]
    assert outside.exists()


def test_neither_the_frames_read_nor_another_tools_manifest_is_written_over(folder, tmp_path):
    look = tmp_path / "same.json"
    look.write_text('{"groups": {}}')
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    for more in ((), ("--force",), ("--force", "--dry-run")):
        result = run_cli(folder, "--look", look, "-o", folder, *more)
        assert result.returncode == 2
        assert "cannot be written into the folder they are read from" in result.stderr
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before

    out = tmp_path / "exp"
    out.mkdir()
    (out / "manifest.json").write_text('{"images": [{"file": "r.png", "seed": 7}]}')
    result = run_cli(folder, "--look", look, "-o", out, "--force")
    assert result.returncode == 2 and "is not one this command wrote" in result.stderr
    assert [p.name for p in out.iterdir()] == ["manifest.json"]
    assert "seed" in (out / "manifest.json").read_text()


def test_the_command_refuses_bad_usage(folder, tmp_path):
    assert run_cli(tmp_path / "none", "--groups").returncode == 2
    missing = run_cli(folder, "--look", tmp_path / "none.json")
    assert missing.returncode == 2 and "no such file" in missing.stderr
    bad = tmp_path / "bad.json"
    bad.write_text('{"groups": {"g1": {"hue": 999}}}')
    refused = run_cli(folder, "--look", bad, "--dry-run")
    assert refused.returncode == 2 and "hue must be a number" in refused.stderr
    assert run_cli(folder).returncode == 2
