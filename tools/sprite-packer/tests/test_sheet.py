import json

import pytest
from conftest import run_cli
from PIL import Image

from sprite_packer.sheet import compose, pack, write_sheet

SIZE = 16
COUNT = 12


def color(index: int) -> tuple[int, int, int, int]:
    return (index * 20 % 256, index * 7 % 256, index * 13 % 256, 255)


@pytest.fixture
def frames(tmp_path):
    """Twelve 16x16 squares, one colour each, named without zero padding.

    The unpadded names are the point: natural sorting has to keep frame_2
    ahead of frame_10, or the animation comes out shuffled.
    """
    folder = tmp_path / "frames"
    folder.mkdir()
    for i in range(1, COUNT + 1):
        Image.new("RGBA", (SIZE, SIZE), color(i)).save(folder / f"frame_{i}.png")
    return folder


def sheet_of(path):
    return Image.open(path).convert("RGBA")


# --- the default grid ------------------------------------------------------


def test_grid_sheet_is_near_square_and_in_natural_order(frames, tmp_path):
    out = tmp_path / "sheet.png"
    atlas = write_sheet(frames, out)

    assert (atlas["sheet"]["columns"], atlas["sheet"]["rows"]) == (4, 3)
    assert (atlas["sheet"]["width"], atlas["sheet"]["height"]) == (64, 48)
    assert [f["name"] for f in atlas["frames"]][:3] == [
        "frame_1",
        "frame_2",
        "frame_3",
    ]

    sheet = sheet_of(out)
    assert sheet.size == (64, 48)
    for i, frame in enumerate(atlas["frames"], start=1):
        centre = (frame["x"] + SIZE // 2, frame["y"] + SIZE // 2)
        assert sheet.getpixel(centre) == color(i), frame["name"]


def test_columns_and_padding_shape_the_sheet(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "s.png", columns=COUNT, padding=2, margin=1)

    assert atlas["sheet"]["rows"] == 1
    # 12 cells of 16, 11 gaps of 2, 1px border either side.
    assert atlas["sheet"]["width"] == 12 * SIZE + 11 * 2 + 2
    assert atlas["sheet"]["height"] == SIZE + 2


def test_the_gaps_stay_transparent(frames, tmp_path):
    out = tmp_path / "s.png"
    write_sheet(frames, out, columns=COUNT, padding=2, margin=1)

    assert sheet_of(out).getpixel((0, 0)) == (0, 0, 0, 0)


def test_a_background_fills_them_instead(frames, tmp_path):
    out = tmp_path / "s.png"
    write_sheet(frames, out, columns=COUNT, padding=2, margin=1, background=(0, 0, 255, 255))

    assert sheet_of(out).getpixel((0, 0)) == (0, 0, 255, 255)


def test_power_of_two_pads_the_canvas_without_moving_frames(frames, tmp_path):
    plain = write_sheet(frames, tmp_path / "a.png")
    potted = write_sheet(frames, tmp_path / "b.png", pot=True, square=True)

    assert (potted["sheet"]["width"], potted["sheet"]["height"]) == (64, 64)
    assert [(f["x"], f["y"]) for f in potted["frames"]] == [
        (f["x"], f["y"]) for f in plain["frames"]
    ]


# --- the atlas -------------------------------------------------------------


def test_atlas_lands_next_to_the_sheet_and_describes_every_frame(frames, tmp_path):
    out = tmp_path / "run.png"
    atlas = write_sheet(frames, out)

    on_disk = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    assert on_disk == atlas
    assert on_disk["sheet"]["file"] == "run.png"
    assert on_disk["source"]["count"] == COUNT
    assert len(on_disk["frames"]) == COUNT
    assert on_disk["frames"][0] == {
        "name": "frame_1",
        "file": "frame_1.png",
        "index": 0,
        "x": 0,
        "y": 0,
        "w": SIZE,
        "h": SIZE,
        "source": {"w": SIZE, "h": SIZE, "offset_x": 0, "offset_y": 0},
    }


def test_frame_data_rides_in_the_atlas_under_the_frames_it_names(frames, tmp_path):
    atlas = write_sheet(frames, tmp_path / "d.png", frame_data={"frame_1": {"pivot": [4, 8]}})

    assert atlas["frames"][0]["data"] == {"pivot": [4, 8]}
    assert all("data" not in frame for frame in atlas["frames"][1:])
    assert json.loads((tmp_path / "d.json").read_text(encoding="utf-8")) == atlas


def test_the_atlas_names_its_source_folder_from_where_it_lies(frames, tmp_path):
    beside = write_sheet(frames, tmp_path / "out" / "run.png")
    assert beside["source"]["dir"] == "../frames"

    elsewhere = write_sheet(frames, tmp_path / "s.png", atlas=tmp_path / "meta" / "deep" / "s.json")
    assert elsewhere["source"]["dir"] == "../../frames"


def test_atlas_can_be_put_somewhere_else_or_skipped(frames, tmp_path):
    write_sheet(frames, tmp_path / "a.png", atlas=tmp_path / "meta" / "a.json")
    assert (tmp_path / "meta" / "a.json").is_file()

    write_sheet(frames, tmp_path / "b.png", write_atlas=False)
    assert not (tmp_path / "b.json").exists()


def test_dry_run_reports_the_sheet_without_writing_it(frames, tmp_path):
    out = tmp_path / "nothing" / "s.png"
    atlas = write_sheet(frames, out, dry_run=True)

    assert atlas["sheet"]["width"] == 64
    assert atlas["occupancy"] == 1.0
    assert not out.parent.exists()


def test_an_empty_folder_is_an_error(tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(ValueError, match="no images"):
        write_sheet(tmp_path / "empty", tmp_path / "s.png")


# --- trimming, end to end --------------------------------------------------


@pytest.fixture
def wandering(tmp_path):
    """Six frames of an 8x8 dot moving around a 32x32 canvas."""
    folder = tmp_path / "wander"
    folder.mkdir()
    spots = [(0, 0), (12, 4), (24, 8), (16, 20), (4, 24), (20, 16)]
    for i, (x, y) in enumerate(spots):
        image = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        image.paste(color(i + 1), (x, y, x + 8, y + 8))
        image.save(folder / f"f{i}.png")
    return folder


def test_trimmed_grid_draws_exactly_where_the_untrimmed_one_did(wandering, tmp_path):
    plain = tmp_path / "plain.png"
    trimmed = tmp_path / "trimmed.png"
    write_sheet(wandering, plain, columns=3)
    write_sheet(wandering, trimmed, columns=3, trim=True)

    # Same cells, same pixels: trimming changed what is stored per frame, not
    # where the art sits, so the animation cannot drift.
    assert Image.open(plain).tobytes() == Image.open(trimmed).tobytes()


def test_the_atlas_records_what_trimming_took_off(wandering, tmp_path):
    atlas = write_sheet(wandering, tmp_path / "s.png", columns=3, trim=True)

    second = atlas["frames"][1]
    assert (second["w"], second["h"]) == (8, 8)
    assert second["source"] == {"w": 32, "h": 32, "offset_x": 12, "offset_y": 4}


def test_trimming_only_pays_off_once_the_layout_can_use_it(wandering, tmp_path):
    plain = write_sheet(wandering, tmp_path / "a.png", columns=3, dry_run=True)
    trimmed = write_sheet(wandering, tmp_path / "b.png", columns=3, trim=True, dry_run=True)
    packed = write_sheet(wandering, tmp_path / "c.png", trim=True, mode="packed", dry_run=True)

    # A grid is sized by its cells, so trimming alone buys no space -- it only
    # shrinks what each cell actually claims.
    assert {k: v for k, v in plain["sheet"].items() if k != "file"} == {
        k: v for k, v in trimmed["sheet"].items() if k != "file"
    }
    assert plain["occupancy"] == 1.0
    assert trimmed["occupancy"] == pytest.approx(6 * 64 / (96 * 64))

    # Packing the trimmed frames is what collapses the sheet.
    assert packed["sheet"]["width"] * packed["sheet"]["height"] < 96 * 64 / 10
    assert packed["occupancy"] == 1.0


# --- packed layout ---------------------------------------------------------


def test_packed_layout_beats_the_grid_on_mismatched_sizes(tmp_path):
    folder = tmp_path / "mixed"
    folder.mkdir()
    Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(folder / "big.png")
    for i in range(8):
        Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(folder / f"small_{i}.png")

    grid = write_sheet(folder, tmp_path / "g.png", dry_run=True)
    packed = write_sheet(folder, tmp_path / "p.png", mode="packed", dry_run=True)

    assert packed["occupancy"] > grid["occupancy"]
    assert packed["sheet"]["layout"] == "packed"
    assert "columns" not in packed["sheet"]


def test_packed_sprites_do_not_overlap(tmp_path):
    folder = tmp_path / "mixed"
    folder.mkdir()
    for i in range(1, 15):
        Image.new("RGBA", (i * 3, i * 2), color(i)).save(folder / f"s_{i}.png")

    atlas = write_sheet(folder, tmp_path / "p.png", mode="packed", max_width=64)

    boxes = [(f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) for f in atlas["frames"]]
    for i, a in enumerate(boxes):
        assert a[2] <= atlas["sheet"]["width"] and a[3] <= atlas["sheet"]["height"]
        for b in boxes[i + 1 :]:
            apart = a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
            assert apart, (a, b)


# --- library surface -------------------------------------------------------


def test_pack_and_compose_can_be_driven_directly(frames):
    from sprite_packer.images import find_images, load

    sources = [load(p) for p in find_images(frames)]
    layout = pack(sources, columns=6)
    sheet = compose(sources, layout)

    assert sheet.size == (layout.width, layout.height) == (96, 32)


def test_unknown_mode_is_refused(frames):
    from sprite_packer.images import find_images, load

    sources = [load(p) for p in find_images(frames)]
    with pytest.raises(ValueError, match="mode must be"):
        pack(sources, mode="maxrects")


# --- the CLI ---------------------------------------------------------------


def test_cli_runs_end_to_end(frames, tmp_path):
    out = tmp_path / "cli.png"
    result = run_cli(frames, "-o", out, "-c", 4)

    assert result.returncode == 0, result.stderr
    assert Image.open(out).size == (64, 48)
    assert (tmp_path / "cli.json").is_file()
    assert "12 sprites packed into 64x48" in result.stderr


def test_cli_refuses_to_overwrite_without_force(frames, tmp_path):
    out = tmp_path / "cli.png"
    out.write_bytes(b"mine")

    result = run_cli(frames, "-o", out)
    assert result.returncode == 2
    assert "--force" in result.stderr

    assert run_cli(frames, "-o", out, "--force").returncode == 0


def test_cli_never_packs_a_sheet_into_itself(frames):
    out = frames / "sheet.png"
    assert run_cli(frames, "-o", out).returncode == 0
    before = out.read_bytes()
    for more in ((), ("--force",)):
        again = run_cli(frames, "-o", out, *more)
        assert again.returncode == 2 and "a picture it is packed from" in again.stderr
    assert out.read_bytes() == before


def test_cli_refuses_to_overwrite_an_atlas_without_force(frames, tmp_path):
    for flags, atlas in (((), "cli.json"), (("--atlas", tmp_path / "other.json"), "other.json")):
        (tmp_path / atlas).write_text("mine", encoding="utf-8")
        result = run_cli(frames, "-o", tmp_path / "cli.png", *flags)
        assert result.returncode == 2
        assert f"{atlas} already exists" in result.stderr
        assert (tmp_path / atlas).read_text(encoding="utf-8") == "mine"
        assert not (tmp_path / "cli.png").exists()

    assert run_cli(frames, "-o", tmp_path / "cli.png", "--no-atlas").returncode == 0


def test_cli_dry_run_writes_nothing(frames, tmp_path):
    out = tmp_path / "cli.png"
    result = run_cli(frames, "-o", out, "--dry-run")

    assert result.returncode == 0
    assert "nothing written" in result.stderr
    assert not out.exists()


def test_cli_reports_a_missing_folder(tmp_path):
    result = run_cli(tmp_path / "nope", "-o", tmp_path / "s.png")

    assert result.returncode == 2
    assert "no such folder" in result.stderr


def test_cli_reports_a_grid_that_is_too_small(frames, tmp_path):
    result = run_cli(frames, "-o", tmp_path / "s.png", "-c", 2, "-r", 2)

    assert result.returncode == 1
    assert "holds 4 sprites" in result.stderr


def test_cli_accepts_a_cell_and_a_colour(frames, tmp_path):
    out = tmp_path / "s.png"
    result = run_cli(frames, "-o", out, "-c", 4, "--cell", "20x20", "--background", "#ff0000")

    assert result.returncode == 0, result.stderr
    sheet = Image.open(out).convert("RGBA")
    assert sheet.size == (80, 60)
    assert sheet.getpixel((0, 0)) == (255, 0, 0, 255)  # cell padding, not sprite


@pytest.mark.parametrize(
    "bad",
    [
        ["--cell", "64"],
        ["--background", "octarine"],
        ["--export", "flash"],
        ["--export", "godot", "--fps", "0"],
        ["--pixel-snap", "zero"],
        ["--pixel-snap", "0"],
        ["--colors", "0"],
        ["--colors", "300"],
        ["--keep-size"],
    ],
)
def test_cli_rejects_a_bad_value(frames, tmp_path, bad):
    result = run_cli(frames, "-o", tmp_path / "s.png", *bad)

    assert result.returncode == 2
    assert "error" in result.stderr


# --- the low-occupancy hint ------------------------------------------------


def atlas_stub(*, layout="grid", count=8, occupancy=0.2):
    return {
        "sheet": {"layout": layout},
        "source": {"count": count},
        "occupancy": occupancy,
    }


@pytest.mark.parametrize(
    "kwargs, expected",
    [
        ({}, True),  # a grid mostly made of empty cells
        ({"occupancy": 0.95}, False),  # tight enough
        ({"layout": "packed"}, False),  # already as tight as this packer gets
        ({"count": 2}, False),  # too few frames to conclude anything
    ],
)
def test_low_occupancy_detection(kwargs, expected):
    from sprite_packer.cli import _wasteful

    assert _wasteful(atlas_stub(**kwargs)) is expected


def test_the_hint_fires_on_a_grid_of_mismatched_frames(tmp_path):
    folder = tmp_path / "mixed"
    folder.mkdir()
    Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(folder / "big.png")
    for i in range(8):
        Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(folder / f"small_{i}.png")

    wasteful = run_cli(folder, "-o", tmp_path / "s.png")
    tidy = run_cli(folder, "-o", tmp_path / "p.png", "--layout", "packed")

    assert "--layout packed" in wasteful.stderr
    assert "note:" not in tidy.stderr


# --- pixel snap -----------------------------------------------------------------


def _painted_frames(folder, count=3, block=8):
    """Pixel art as an image model paints it: blocks of `block`, soft at the edges."""
    from PIL import ImageFilter

    folder.mkdir()
    for n in range(count):
        art = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
        for y in range(4, 20):
            for x in range(5, 19):
                art.putpixel(
                    (x, y),
                    [(30, 30, 30, 255), (190, 120, 60, 255), (240, 220, 190, 255)][
                        (x * 7 + y * 3 + n) % 3
                    ],
                )
        big = art.resize((24 * block, 24 * block), Image.Resampling.NEAREST)
        big.filter(ImageFilter.GaussianBlur(0.8)).save(folder / f"walk_{n}.png")
    return folder


def test_pixel_snap_packs_the_frames_at_their_true_size(tmp_path):
    frames = _painted_frames(tmp_path / "painted")
    atlas = write_sheet(frames, tmp_path / "s.png", pixel_size="auto", colors=3)

    assert atlas["pixel_snap"]["size"] == 8
    assert atlas["pixel_snap"]["from"] == [192, 192]
    assert atlas["frames"][0]["source"]["w"] <= 24
    assert len(atlas["pixel_snap"]["palette"]) <= 3
    assert (
        json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))["pixel_snap"]
        == atlas["pixel_snap"]
    )


def test_pixel_snap_then_trim_crops_on_the_new_pixels(tmp_path):
    frames = _painted_frames(tmp_path / "painted")
    atlas = write_sheet(frames, tmp_path / "s.png", pixel_size=8, trim=True, mode="packed")
    frame = atlas["frames"][0]
    assert frame["source"]["w"] <= 24 and frame["w"] <= 15
    assert atlas["pixel_snap"]["detected"] is False


def test_without_pixel_snap_the_atlas_has_no_such_key(frames, tmp_path):
    assert "pixel_snap" not in write_sheet(frames, tmp_path / "s.png")


def test_cli_pixel_snap_says_what_it_did(tmp_path):
    frames = _painted_frames(tmp_path / "painted")
    result = run_cli(frames, "-o", tmp_path / "s.png", "--pixel-snap", "--colors", "4")
    assert result.returncode == 0, result.stderr
    assert "pixel snap: 8px blocks (found), 192x192 frames now" in result.stderr
    assert "colours shared" in result.stderr


def test_cli_pixel_snap_notes_a_grid_it_could_not_find(frames, tmp_path):
    result = run_cli(frames, "-o", tmp_path / "s.png", "--pixel-snap")
    assert result.returncode == 0
    assert "no pixel grid found" in result.stderr
    assert "--pixel-snap 8" in result.stderr


# --- frames from several folders ---------------------------------------------


def test_paths_pack_files_from_several_folders_in_the_order_given(frames, tmp_path):
    other = tmp_path / "run"
    other.mkdir()
    Image.new("RGBA", (SIZE, SIZE), (255, 0, 0, 255)).save(other / "frame_1.png")
    paths = [frames / "frame_2.png", other / "frame_1.png", frames / "frame_1.png"]

    atlas = write_sheet(frames, tmp_path / "sheet.png", paths=paths, columns=3)

    assert [f["file"] for f in atlas["frames"]] == ["frame_2.png", "frame_1.png", "frame_1.png"]
    sheet = sheet_of(tmp_path / "sheet.png")
    assert sheet.getpixel((SIZE + 1, 1)) == (255, 0, 0, 255)
    assert sheet.getpixel((1, 1)) == color(2)
