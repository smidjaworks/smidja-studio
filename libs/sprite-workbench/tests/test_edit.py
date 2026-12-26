"""The edit stage: the key drawn per frame, the originals, and a save that
bakes the page's mask and paint into the cutouts."""

from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from sprite_workbench.edit import EditStage, edit_settings
from sprite_workbench.refusals import CODES, Invalid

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
def stage(frames: Path, tmp_path: Path) -> EditStage:
    return EditStage(frames, output=tmp_path / "out" / "cutouts" / "picked")


def alpha_at(png: bytes, x: int, y: int) -> int:
    with Image.open(BytesIO(png)) as opened:
        return opened.convert("RGBA").getpixel((x, y))[3]


def data_url(image: Image.Image) -> str:
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def layer(pixels: dict[tuple[int, int], tuple[int, int, int, int]], size: int = SIZE) -> str:
    """An RGBA PNG data URL with only the given pixels set."""
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for xy, rgba in pixels.items():
        image.putpixel(xy, rgba)
    return data_url(image)


def mask_of(opaque: set[tuple[int, int]], size: int = SIZE) -> str:
    """A mask data URL: alpha 255 at the given pixels, 0 everywhere else."""
    return layer(dict.fromkeys(opaque, (255, 255, 255, 255)), size)


def pixel(path: Path, x: int, y: int) -> tuple[int, int, int, int]:
    with Image.open(path) as opened:
        return opened.convert("RGBA").getpixel((x, y))


def test_the_folder_arrives_as_frames_in_order(stage):
    payload = stage.payload()

    assert stage.count == FRAMES
    assert payload["count"] == FRAMES
    assert [frame["name"] for frame in payload["frames"]] == [
        f"frame_{index:06d}.png" for index in range(FRAMES)
    ]


@pytest.mark.parametrize(
    "knobs, complaint",
    [
        ({"tolerance": -1}, "tolerance must be >= 0"),
        ({"border": 0}, "border must be >= 1"),
        ({"color": "sparkly"}, "not a colour"),
        ({"soft": "x"}, "soft must be a whole number"),
        ({"defringe": -1}, "defringe must be >= 0"),
        ({"method": "magic"}, "method must be one of"),
        ({"sample_from": "left"}, "sample_from must be one of all, top"),
        ({"method": "pixel", "grid": "huge"}, "grid must be off, auto or a cell size"),
        ({"method": "pixel", "grid": 0}, "grid must be >= 1"),
    ],
)
def test_a_bad_knob_is_refused_rather_than_guessed_at(knobs, complaint):
    with pytest.raises(Invalid, match=complaint) as refused:
        edit_settings(knobs)
    assert refused.value.code in CODES


def test_the_defaults_sample_the_border_and_key_from_the_edge():
    settings = edit_settings({})

    assert settings.color is None
    assert settings.tolerance == 12
    assert settings.soft == 0
    assert settings.despill is False
    assert settings.defringe == 2
    assert settings.edges is True
    assert settings.border == 1


def test_the_keyed_frame_has_the_background_gone_and_the_eye_kept(stage):
    png = stage.frame_png(0, {})

    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert alpha_at(png, 0, 0) == 0  # background, reachable from the edge
    assert alpha_at(png, 18, 18) == 255  # the square
    assert alpha_at(png, 26, 26) == 255  # the eye: same colour, walled in
    cutout = stage.cutout(0, {})
    assert cutout.color == (255, 255, 255)
    assert 0 < cutout.cleared < 1


def test_everywhere_takes_the_eye_too(stage):
    png = stage.frame_png(0, {"everywhere": True})

    assert alpha_at(png, 0, 0) == 0
    assert alpha_at(png, 26, 26) == 0


def test_a_named_colour_is_the_one_used(stage):
    cutout = stage.cutout(0, {"color": "#c81e1e"})

    assert cutout.color == (200, 30, 30)
    # Red is nowhere near the border, so the edge-connected key takes nothing.
    assert cutout.cleared == 0


def test_the_source_is_the_original_shrunk_to_the_width_asked_for(stage):
    full = stage.source_png(1)
    small = stage.source_png(1, 48)

    assert alpha_at(full, 0, 0) == 255  # nothing keyed: the white is still there
    with Image.open(BytesIO(full)) as opened:
        assert opened.size == (SIZE, SIZE)
        assert opened.mode == "RGBA"
    with Image.open(BytesIO(small)) as opened:
        assert opened.size == (48, 48)
        assert opened.mode == "RGBA"
    assert stage.source_png(1, 48) is small  # cached


def test_the_full_frame_keeps_its_size(stage):
    png = stage.frame_png(2, {"soft": 4, "despill": True})

    with Image.open(BytesIO(png)) as opened:
        assert opened.size == (SIZE, SIZE)
        assert opened.mode == "RGBA"


def test_a_frame_that_is_not_there_is_an_index_error(stage):
    with pytest.raises(IndexError):
        stage.frame_png(FRAMES, {})
    with pytest.raises(IndexError):
        stage.source_png(FRAMES)


def test_save_writes_every_frame_keyed_ones_as_remove_background_would(stage):
    keyed = {"key": {"soft": 2}}
    summary = stage.save({0: keyed, 1: keyed})

    assert summary["images"] == FRAMES
    assert summary["keyed"] == 2
    assert summary["edited"] == 0
    assert 0 < summary["cleared"] < 1
    written = sorted(stage.output.glob("*.png"))
    assert [path.name for path in written] == [f"frame_{index:06d}.png" for index in range(FRAMES)]
    assert [Path(c["file"]).name for c in summary["cutouts"]] == [p.name for p in written]
    assert summary["cutouts"][0]["settings"]["soft"] == 2
    assert summary["cutouts"][2]["settings"] is None
    # A keyed frame is exactly the preview at full size, saved.
    with Image.open(written[0]) as cutout:
        assert cutout.mode == "RGBA"
        assert cutout.size == (SIZE, SIZE)
        assert cutout.tobytes() == Image.open(BytesIO(stage.frame_png(0, {"soft": 2}))).tobytes()
    # An untouched frame is an RGBA copy of the original.
    assert pixel(written[2], 0, 0) == (255, 255, 255, 255)
    assert summary["cutouts"][2]["cleared"] == 0
    # No manifest: remove-background writes none, so neither does the stage.
    assert not (stage.output / "manifest.json").exists()

    with pytest.raises(FileExistsError, match="save with overwrite on"):
        stage.save({})


def test_the_mask_replaces_the_alpha_and_the_paint_goes_over_it(stage):
    summary = stage.save(
        {
            "1": {
                "key": {},
                "mask": mask_of(
                    {(18, 18), (0, 0)}
                ),  # keep the square's corner, restore a background pixel
                "paint": layer({(40, 40): (0, 0, 255, 255), (2, 2): (0, 255, 0, 128)}),
            }
        }
    )

    assert summary["keyed"] == 1
    assert summary["edited"] == 1
    assert summary["cutouts"][1]["edited"] is True
    target = stage.output / "frame_000001.png"
    assert pixel(target, 18, 18)[3] == 255  # kept by the mask
    assert pixel(target, 0, 0) == (255, 255, 255, 255)  # keyed away, brought back by the mask
    assert pixel(target, 30, 30)[3] == 0  # the mask says nothing about it, so it is gone
    assert pixel(target, 40, 40) == (0, 0, 255, 255)  # painted, opaque
    assert pixel(target, 2, 2)[3] == 128  # painted over a cleared pixel, at the brush's alpha
    # The frame next door is untouched.
    assert pixel(stage.output / "frame_000000.png", 0, 0) == (255, 255, 255, 255)


def test_hand_work_without_a_key_sits_on_the_original(stage):
    stage.save({2: {"mask": mask_of({(5, 5)})}})

    target = stage.output / "frame_000002.png"
    assert pixel(target, 5, 5) == (255, 255, 255, 255)
    assert pixel(target, 6, 6)[3] == 0


def test_a_layer_of_the_wrong_size_is_refused_before_anything_is_written(stage):
    with pytest.raises(ValueError, match="mask for frame 0 is 32x32; the frame is 64x64"):
        stage.save({0: {"mask": mask_of({(1, 1)}, size=32)}})
    assert not stage.output.exists()


def test_a_layer_that_is_not_a_png_data_url_is_refused(stage):
    with pytest.raises(ValueError, match="paint for frame 0 must be a PNG data URL"):
        stage.save({0: {"paint": "nope"}})
    with pytest.raises(ValueError, match="must be a PNG data URL"):
        stage.save({0: {"paint": "data:image/jpeg;base64,AAAA"}})
    with pytest.raises(ValueError, match="mask for frame 1 is not valid base64"):
        stage.save({1: {"mask": "data:image/png;base64,@@@"}})
    junk = "data:image/png;base64," + base64.b64encode(b"junk").decode()
    with pytest.raises(ValueError, match="mask for frame 1 is not a PNG"):
        stage.save({1: {"mask": junk}})
    broken = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nxx").decode()
    with pytest.raises(ValueError, match="could not be read"):
        stage.save({1: {"mask": broken}})
    assert not stage.output.exists()


def test_edits_for_a_frame_that_is_not_there_are_refused(stage):
    with pytest.raises(ValueError, match="no frame 99 to edit"):
        stage.save({99: {"key": {}}})
    with pytest.raises(ValueError, match="frame indices must be whole numbers"):
        stage.save({"one": {"key": {}}})
    with pytest.raises(ValueError, match="tolerance must be >= 0"):
        stage.save({0: {"key": {"tolerance": -1}}})
    assert not stage.output.exists()


def test_forced_save_writes_over_the_earlier_cutouts(frames, tmp_path):
    output = tmp_path / "cutouts"
    EditStage(frames, output=output).save({0: {"key": {}}})

    forced = EditStage(frames, output=output, force=True)
    summary = forced.save({0: {"key": {"everywhere": True}}})

    assert summary["images"] == FRAMES
    with Image.open(output / "frame_000000.png") as cutout:
        assert cutout.getpixel((26, 26))[3] == 0  # the eye went this time


def test_forced_save_from_fewer_frames_leaves_none_of_the_earlier_cutouts(frames, tmp_path):
    output = tmp_path / "cutouts"
    EditStage(frames, output=output).save()
    fewer = tmp_path / "fewer"
    fewer.mkdir()
    (frames / "frame_000001.png").replace(fewer / "frame_000001.png")

    summary = EditStage(fewer, output=output, force=True).save()

    assert summary["images"] == 1
    assert sorted(p.name for p in output.glob("*.png")) == ["frame_000001.png"]


def test_a_composed_set_keys_the_chosen_frames_keeps_their_paint_and_writes_nothing(stage, frames):
    before = {p.name: p.read_bytes() for p in frames.iterdir()}
    paint = layer({(40, 40): (0, 0, 255, 255)})
    images, info = stage.composed_set(
        {"1": {"mask": mask_of({(0, 0)}), "paint": paint}, "2": {"mask": mask_of({(0, 0)})}},
        key={},
        indices=[0, 1],
    )

    assert info is None
    assert len(images) == FRAMES
    assert images[0].getpixel((0, 0))[3] == 0  # keyed
    assert images[1].getpixel((0, 0))[3] == 0  # keyed: the key's alpha replaced the mask
    assert images[1].getpixel((40, 40)) == (0, 0, 255, 255)  # the paint stayed on top
    assert images[2].getpixel((30, 30))[3] == 0  # not keyed, its own mask in force
    assert images[3].getpixel((0, 0)) == (255, 255, 255, 255)  # untouched
    assert {p.name: p.read_bytes() for p in frames.iterdir()} == before
    assert not stage.output.exists()


def test_a_composed_set_resizes_every_frame_as_one(stage):
    images, info = stage.composed_set(
        key={}, size={"width": 16, "height": 16, "resample": "nearest"}
    )

    assert {image.size for image in images} == {(16, 16)}
    assert info["to"] == [16, 16]


def test_a_composed_set_refuses_a_frame_it_does_not_have(stage):
    with pytest.raises(ValueError, match="no frame 9 to key"):
        stage.composed_set(key={}, indices=[9])


def test_a_checker_key_on_a_flat_border_is_refused_with_a_code(stage):
    with pytest.raises(Invalid) as refused:
        stage.cutout(0, {"method": "checker"})

    assert refused.value.code == "edit.not_a_checkerboard"


@pytest.fixture()
def cut_stage(tmp_path: Path) -> EditStage:
    """A set already cut out: the red square on a clear ground, nothing at the edge to sample."""
    folder = tmp_path / "cut"
    folder.mkdir()
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for px in range(16, 40):
        for py in range(16, 40):
            image.putpixel((px, py), (200, 30, 30, 255))
    image.save(folder / "frame_000000.png")
    return EditStage(folder, output=tmp_path / "out" / "cutouts" / "cut")


@pytest.mark.parametrize("method", ["smooth", "pixel", "halo"])
def test_a_sampled_key_on_a_frame_already_cut_is_refused_with_a_code(cut_stage, method):
    with pytest.raises(Invalid) as refused:
        cut_stage.cutout(0, {"method": method})

    assert refused.value.code == "edit.edge_clear"


def test_a_frame_already_cut_still_keys_by_a_named_colour_or_the_outline(cut_stage):
    cut_stage.cutout(0, {"method": "pixel", "color": "#c81e1e"})
    cut_stage.cutout(0, {"method": "outline"})


def test_a_checker_key_on_a_frame_already_cut_is_no_checkerboard(cut_stage):
    with pytest.raises(Invalid) as refused:
        cut_stage.cutout(0, {"method": "checker"})

    assert refused.value.code == "edit.not_a_checkerboard"


def test_on_a_flat_white_border_only_the_checker_key_is_refused(stage):
    refused = stage.methods_refused(0)

    assert list(refused) == ["checker"]
    assert refused["checker"]["code"] == "edit.not_a_checkerboard"


def test_on_a_frame_already_cut_only_outline_keys_until_a_colour_is_named(cut_stage):
    refused = cut_stage.methods_refused(0)
    assert sorted(refused) == ["checker", "halo", "pixel", "smooth"]
    assert refused["smooth"]["code"] == "edit.edge_clear"

    assert list(cut_stage.methods_refused(0, color="#c81e1e")) == ["checker"]


def test_the_method_defaults_to_smooth():
    assert edit_settings({}).method == "smooth"


def test_a_hard_method_drops_the_fades_the_page_still_holds():
    settings = edit_settings({"method": "pixel", "soft": 8, "despill": True, "defringe": 3})

    assert (settings.soft, settings.despill, settings.defringe) == (0, False, 0)


def test_smooth_drops_the_grid_and_outline_drops_the_colour():
    assert edit_settings({"grid": "auto"}).grid is None
    outline = edit_settings({"method": "outline", "color": "#ffffff", "everywhere": True})
    assert outline.color is None
    assert outline.edges is True


@pytest.mark.parametrize(
    ("raw", "grid"), [("off", None), ("", None), ("auto", "auto"), ("8", 8), (8, 8), (1, None)]
)
def test_the_grid_arrives_as_off_auto_or_a_cell_size(raw, grid):
    assert edit_settings({"method": "pixel", "grid": raw}).grid == grid


def test_the_pixel_method_keys_hard_and_keeps_the_eye(stage):
    png = stage.frame_png(0, {"method": "pixel", "soft": 10})

    with Image.open(BytesIO(png)) as opened:
        assert {v for v, n in enumerate(opened.getchannel("A").histogram()) if n} == {0, 255}
    assert alpha_at(png, 26, 26) == 255


def test_the_outline_method_samples_no_colour(stage):
    cutout = stage.cutout(0, {"method": "outline", "outline_dark": 80})

    assert cutout.color is None
    assert cutout.method == "outline"


def test_a_save_records_the_method_its_key_used(stage):
    summary = stage.save({0: {"key": {"method": "halo", "grid": "auto"}}})

    settings = summary["cutouts"][0]["settings"]
    assert settings["method"] == "halo"
    assert settings["grid"] == "auto"


def test_a_save_with_a_size_writes_the_whole_set_at_it_and_says_how(stage):
    keyed = {"key": {"everywhere": True}}
    size = {"width": 12, "height": 12, "resample": "nearest", "anchor": "feet"}
    summary = stage.save(dict.fromkeys(range(FRAMES), keyed), size=size)

    resize = summary["resize"]
    assert resize["size"] == "12x12" and resize["to"] == [12, 12]
    # The squares sit at x 16..39, 17..40 and so on: one box holds the set.
    assert resize["content"] == [24 + FRAMES - 1, 24]
    for path in sorted(stage.output.glob("*.png")):
        with Image.open(path) as cutout:
            assert cutout.size == (12, 12)
            assert cutout.getchannel("A").getbbox()[3] == 12


def test_the_resize_preview_is_the_frame_a_save_writes(stage, tmp_path):
    edits = {0: {"key": {"everywhere": True}}, 2: {"key": {"everywhere": True}}}
    size = {"width": 20, "resample": "nearest"}
    png, info = stage.resized_preview(2, edits, size)
    assert info["to"] == [20, 20]
    stage.save(edits, size=size)
    with (
        Image.open(BytesIO(png)) as preview,
        Image.open(stage.output / "frame_000002.png") as saved,
    ):
        assert preview.tobytes() == saved.tobytes()
    # The keyed frame came from the cache the second time; a save does not change it.
    again, _ = stage.resized_preview(2, edits, size)
    assert again == png


def test_a_preview_without_a_size_or_a_frame_is_refused(stage):
    with pytest.raises(ValueError, match="needs a size"):
        stage.resized_preview(0, {}, None)
    with pytest.raises(IndexError):
        stage.resized_preview(FRAMES, {}, {"width": 8})


def test_a_bad_size_is_refused_before_anything_is_written(stage):
    with pytest.raises(ValueError, match="fit must be"):
        stage.save({}, size={"width": 8, "fit": "squash"})
    assert not stage.output.exists()


def test_a_save_without_a_size_says_no_resize(stage):
    assert stage.save({})["resize"] is None


def test_two_frames_with_one_stem_are_refused_before_anything_is_written(tmp_path):
    folder = tmp_path / "mixed"
    folder.mkdir()
    drawn(0).save(folder / "walk.png")
    drawn(1).save(folder / "walk.jpg")
    stage = EditStage(folder, output=tmp_path / "cutouts")

    with pytest.raises(ValueError, match=r"both be written as walk\.png"):
        stage.save()

    assert not stage.output.exists()


def test_every_operation_runs_through_the_registry_and_an_unknown_one_names_them(stage):
    from sprite_workbench import operations

    assert set(operations.REGISTRY) == {
        "edit",
        "remove-background",
        "resize",
        "normalise",
        "recolour",
        "crop",
        "redraw",
        "clean",
        "place",
        "warp",
        "sequence",
    }
    images, info = operations.run(stage, "resize", {}, {"width": 8})
    assert images[0].size == (8, 8) and tuple(info["to"]) == (8, 8)
    with pytest.raises(ValueError, match="a resize needs a size"):
        operations.run(stage, "resize", {}, None)
    with pytest.raises(
        ValueError,
        match="op must be one of edit, remove-background, resize, normalise, recolour, crop, redraw, "
        "clean, place, warp, sequence",
    ):
        operations.get("blur")


def stack_spec(mask=None, paint=None, key=None, **extra):
    layers = []
    if mask is not None:
        layers.append({"id": "mask", "kind": "mask", "png": mask, **extra})
    if paint is not None:
        layers.append({"id": "paint", "kind": "pixels", "png": paint})
    return {"source": {"op": "remove-background", "knobs": key} if key else None, "layers": layers}


def test_a_layer_stack_writes_the_same_cutouts_as_the_first_format(frames, tmp_path):
    mask = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 255))
    mask.paste((255, 255, 255, 0), (0, 0, 8, 8))
    paint = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    paint.paste((0, 200, 0, 128), (20, 20, 30, 30))
    key = {"method": "smooth", "color": "", "tolerance": 12}
    first = EditStage(frames, output=tmp_path / "v1")
    second = EditStage(frames, output=tmp_path / "v2")

    first.save(
        {
            0: {"mask": data_url(mask), "paint": data_url(paint)},
            1: {"key": key, "paint": data_url(paint)},
        }
    )
    second.save(
        {
            0: stack_spec(data_url(mask), data_url(paint)),
            1: stack_spec(paint=data_url(paint), key=key),
        }
    )

    for path in first.paths:
        with Image.open(first.output / path.name) as a, Image.open(second.output / path.name) as b:
            assert a.tobytes() == b.tobytes()


def test_a_hidden_or_faded_layer_counts_for_nothing_or_part(stage):
    mask = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 0))
    hidden, _ = stage.composed_set({0: stack_spec(data_url(mask), visible=False)})
    half, _ = stage.composed_set({0: stack_spec(data_url(mask), opacity=0.5)})

    assert hidden[0].getpixel((0, 0))[3] == 255
    assert half[0].getpixel((0, 0))[3] in (127, 128)


@pytest.mark.parametrize(
    "layers, said",
    [
        ([{"id": "a", "kind": "blur", "png": "x"}], "layer kind must be one of mask, pixels"),
        ([{"id": "A b", "kind": "mask", "png": "x"}], "no usable id"),
        ([{"id": "a", "kind": "mask", "png": "x", "opacity": 2}], "opacity of a on frame 0"),
        ("nope", "layers of frame 0 must be a list"),
    ],
)
def test_a_bad_layer_is_refused_by_name(stage, layers, said):
    with pytest.raises(ValueError, match=said):
        stage.save({0: {"source": None, "layers": layers}})


def test_two_layers_with_one_id_and_an_unknown_source_are_refused(stage):
    blank = data_url(Image.new("RGBA", (SIZE, SIZE)))
    twice = [
        {"id": "a", "kind": "pixels", "png": blank},
        {"id": "a", "kind": "pixels", "png": blank},
    ]
    with pytest.raises(ValueError, match="two layers called a"):
        stage.save({0: {"layers": twice}})
    with pytest.raises(
        ValueError, match="source of frame 0 must be one of remove-background, transform"
    ):
        stage.save({0: {"source": {"op": "upscale"}, "layers": []}})


def test_the_first_format_upgrades_to_a_stack():
    from sprite_workbench.layers import upgrade

    assert upgrade({"key": {"method": "pixel"}, "mask": "m", "paint": None}) == {
        "source": {"op": "remove-background", "knobs": {"method": "pixel"}},
        "layers": [{"id": "mask", "kind": "mask", "png": "m"}],
    }
    stack = {"source": None, "layers": []}
    assert upgrade(stack) is stack


def turned(index: int) -> Image.Image:
    """Frame ``index`` as the page turns it right: what a transform sends as the source."""
    return drawn(index).convert("RGBA").transpose(Image.Transpose.ROTATE_270)


def test_a_turned_frame_is_its_own_source_at_its_own_size(frames, tmp_path):
    stage = EditStage(frames, output=tmp_path / "out", force=True)
    wide = Image.new("RGBA", (SIZE + 8, SIZE), (0, 0, 0, 0))
    wide.paste(turned(0), (4, 0))
    paint = Image.new("RGBA", wide.size, (0, 0, 0, 0))
    paint.putpixel((1, 1), (0, 0, 255, 255))
    work = {
        "source": {"op": "transform", "png": data_url(wide)},
        "layers": [{"id": "paint", "kind": "pixels", "png": data_url(paint)}],
    }
    marks = {"frames": {"0": {"pivot": [SIZE + 6, 10]}}}
    summary = stage.save({0: work}, anchors=marks)

    with Image.open(stage.output / "frame_000000.png") as written:
        assert written.size == (SIZE + 8, SIZE)
        assert written.getpixel((1, 1)) == (0, 0, 255, 255)  # the paint, on the turned frame
        assert written.getpixel((34, 20)) == wide.getpixel((34, 20))
    assert summary["keyed"] == 0
    # The anchors are checked against the turned frame's size, not the original's.
    assert summary["anchors"] == 1


def test_a_layer_must_be_the_turned_frames_size(stage):
    wide = data_url(Image.new("RGBA", (SIZE + 8, SIZE)))
    square = data_url(Image.new("RGBA", (SIZE, SIZE)))
    work = {
        "source": {"op": "transform", "png": wide},
        "layers": [{"id": "paint", "kind": "pixels", "png": square}],
    }
    with pytest.raises(ValueError, match="paint for frame 0 is 64x64; the frame is 72x64"):
        stage.save({0: work})


def test_a_key_on_a_turned_frame_keys_the_turned_picture(stage):
    work = {"source": {"op": "transform", "png": data_url(turned(1))}, "layers": []}
    images, _ = stage.composed_set({"1": work}, key={}, indices=[1])

    # The square stands where the turn put it, and the white around it is keyed away.
    reference = turned(1)
    assert images[1].size == reference.size
    assert images[1].getpixel((0, 0))[3] == 0
    every = [(x, y) for x in range(SIZE) for y in range(SIZE)]
    solid = next(xy for xy in every if reference.getpixel(xy)[:3] == (200, 30, 30))
    assert images[1].getpixel(solid)[3] == 255


def test_an_edit_is_the_hand_work_laid_on_and_nothing_else(stage):
    from sprite_workbench import operations

    paint = {0: {"paint": layer({(2, 3): (10, 20, 30, 255)})}}
    images, info = operations.run(stage, "edit", paint, paint)

    assert len(images) == FRAMES and images[0].getpixel((2, 3)) == (10, 20, 30, 255)
    assert images[1].getpixel((2, 3)) == (255, 255, 255, 255)
    assert operations.get("edit").suffix(paint, info) == "edit"
    # A set with no hand work is still one to make: a copy of its frames.
    assert len(operations.run(stage, "edit", {}, {})[0]) == FRAMES
