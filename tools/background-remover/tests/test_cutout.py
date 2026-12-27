import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageFilter

from background_remover.cli import main
from background_remover.cutout import cut_out, plan, remove_background, resolve_grid, sample_key

WHITE = (255, 255, 255)


def sprite_on(color=(255, 255, 255, 255), subject=(10, 20, 30, 255), size=32):
    """An opaque square floating in a flat background."""
    image = Image.new("RGBA", (size, size), color)
    image.paste(subject, (8, 8, 24, 24))
    return image


def alpha(image):
    return np.array(image)[..., 3]


def test_the_background_becomes_transparent_and_the_subject_does_not():
    cutout = remove_background(sprite_on(), WHITE)

    assert alpha(cutout.image)[0, 0] == 0
    assert alpha(cutout.image)[16, 16] == 255
    assert cutout.removed == 32 * 32 - 16 * 16
    assert cutout.softened == 0
    assert cutout.cleared == pytest.approx(0.75)


def test_the_subjects_own_colour_is_kept_when_it_matches_the_key():
    image = sprite_on()
    image.paste((255, 255, 255, 255), (14, 14, 18, 18))  # a white eye, walled in

    kept = remove_background(image, WHITE)
    flattened = remove_background(image, WHITE, edges=False)

    assert alpha(kept.image)[16, 16] == 255
    assert alpha(flattened.image)[16, 16] == 0


def test_soft_leaves_a_partly_transparent_edge():
    image = sprite_on()
    image.paste((235, 235, 235, 255), (8, 4, 24, 8))  # an anti-aliased fringe

    cutout = remove_background(image, WHITE, tolerance=0, soft=40)

    assert alpha(cutout.image)[6, 16] == 128
    assert cutout.softened == 16 * 4


def test_despill_pulls_the_key_colour_out_of_the_fringe():
    image = Image.new("RGBA", (8, 8), (0, 255, 0, 255))
    image.paste((0, 128, 0, 255), (3, 3, 5, 5))  # half green, half black

    plain = remove_background(image, (0, 255, 0), tolerance=0, soft=255)
    clean = remove_background(image, (0, 255, 0), tolerance=0, soft=255, despill=True)

    assert alpha(plain.image)[4, 4] == alpha(clean.image)[4, 4] == 127
    assert np.array(plain.image)[4, 4, 1] == 128  # still a green rim
    assert np.array(clean.image)[4, 4, 1] < 3  # ...and now it is not


def test_the_colour_is_sampled_from_the_border_when_none_is_given(tmp_path):
    sprite_on((255, 0, 255, 255)).save(tmp_path / "a.png")

    (cutout,) = cut_out(tmp_path / "a.png", tmp_path / "out.png")

    assert cutout.color == (255, 0, 255)
    assert alpha(Image.open(tmp_path / "out.png"))[0, 0] == 0


# --- files -----------------------------------------------------------------


def test_a_file_defaults_to_the_cutouts_folder(tmp_path):
    source = tmp_path / "hero.png"
    sprite_on().save(source)

    assert plan(source) == [(source, Path("cutouts/hero.png"))]
    assert plan(source, tmp_path / "out.png")[0][1] == tmp_path / "out.png"
    # A name with no suffix is a folder, there or not, with its slash or without.
    assert plan(source, tmp_path / "out")[0][1] == tmp_path / "out" / "hero.png"
    assert plan(source, f"{tmp_path}/out/")[0][1] == tmp_path / "out" / "hero.png"


def test_a_folder_defaults_to_a_folder_of_its_own_name(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for clip in ("walk", "jump"):
        (tmp_path / "picked" / clip).mkdir(parents=True)
        sprite_on().save(tmp_path / "picked" / clip / "frame_0.png")

        assert main([f"picked/{clip}", "-q"]) == 0

    assert plan("picked/walk") == [
        (Path("picked/walk/frame_0.png"), Path("cutouts/walk/frame_0.png"))
    ]
    assert sorted(
        p.relative_to(tmp_path).as_posix() for p in tmp_path.glob("cutouts/**/*.png")
    ) == [
        "cutouts/jump/frame_0.png",
        "cutouts/walk/frame_0.png",
    ]


def test_a_folder_named_is_written_to_as_typed(tmp_path, capsys):
    source = tmp_path / "walk"
    source.mkdir()
    sprite_on().save(source / "a.png")

    assert main([str(source), "-o", str(tmp_path / "out")]) == 0

    assert (tmp_path / "out" / "a.png").is_file()
    assert f"written to {tmp_path / 'out'}\n" in capsys.readouterr().err


def test_a_folder_that_is_not_empty_is_refused_until_forced(tmp_path, capsys):
    """Another clip's cutouts share no name with these, and are refused all the same."""
    source, out = tmp_path / "jump", tmp_path / "out"
    source.mkdir()
    out.mkdir()
    sprite_on().save(source / "jump_0.png")
    (out / "walk_0.png").write_bytes(b"another clip's")

    assert main([str(source), "-o", str(out)]) == 2
    assert (
        "is not empty; pass --force to replace what the last run left there"
        in capsys.readouterr().err
    )
    with pytest.raises(FileExistsError, match="is not empty"):
        cut_out(source, out)
    assert [p.name for p in out.iterdir()] == ["walk_0.png"]

    assert main([str(source), "-o", str(out), "--dry-run"]) == 0
    assert main([str(source), "-o", str(out), "--force"]) == 0
    assert (out / "jump_0.png").is_file()

    assert main([str(source), "-o", str(source / "jump_0.png"), "--force"]) == 2
    assert "is a file, not a folder" in capsys.readouterr().err


def test_a_folder_keeps_its_shape(tmp_path):
    (tmp_path / "run").mkdir()
    for name in ("a.png", "run/b.png"):
        sprite_on().save(tmp_path / name)
    (tmp_path / "notes.txt").write_text("skip me")

    flat = plan(tmp_path, tmp_path / "out")
    deep = plan(tmp_path, tmp_path / "out", recursive=True)

    assert [target.name for _, target in flat] == ["a.png"]
    assert [target.parent.name for _, target in deep] == ["out", "run"]


def test_two_images_of_one_name_are_refused_not_written_over_each_other(tmp_path, capsys):
    source = tmp_path / "in"
    source.mkdir()
    sprite_on().save(source / "idle.png")
    sprite_on().convert("RGB").save(source / "idle.jpg")
    with pytest.raises(ValueError, match="would both be written to"):
        plan(source, tmp_path / "out")

    assert main([str(source), "-o", str(tmp_path / "out")]) == 2
    assert "idle.jpg and idle.png would both be written to" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_a_folder_is_cut_out_image_by_image(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    sprite_on((255, 0, 255, 255)).save(source / "a.png")
    sprite_on((0, 255, 0, 255)).save(source / "b.png")

    cutouts = cut_out(source, tmp_path / "out")

    # Each image keyed on its own background, not the first one's.
    assert [c.color for c in cutouts] == [(255, 0, 255), (0, 255, 0)]
    assert all(alpha(Image.open(c.output))[0, 0] == 0 for c in cutouts)


def test_an_existing_output_is_protected_until_forced(tmp_path):
    sprite_on().save(tmp_path / "a.png")
    (tmp_path / "out.png").write_bytes(b"precious")

    with pytest.raises(FileExistsError):
        cut_out(tmp_path / "a.png", tmp_path / "out.png")

    cut_out(tmp_path / "a.png", tmp_path / "out.png", force=True)
    assert Image.open(tmp_path / "out.png").size == (32, 32)


def folder_of(path, *names):
    path.mkdir(parents=True, exist_ok=True)
    for name in names:
        sprite_on().save(path / name)
    return path


def names_in(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def test_a_folder_gets_a_manifest_and_a_picture_none(tmp_path):
    source, out = folder_of(tmp_path / "in", "a.png"), tmp_path / "out"

    cut_out(source, out, method="pixel", grid=resolve_grid(np.zeros((8, 8, 4), np.uint8), 4))
    cut_out(source / "a.png", tmp_path / "alone" / "a.png")

    raw = (out / "manifest.json").read_bytes()
    assert b"\r\n" not in raw
    manifest = json.loads(raw)
    assert manifest["source"] == {"dir": "../in", "count": 1}
    assert manifest["settings"] == {
        "color": None,
        "border": 1,
        "sample_from": "all",
        "method": "pixel",
        "grid": 4,
    }
    (entry,) = manifest["files"]
    assert (entry["source"], entry["file"], entry["color"]) == ("a.png", "a.png", "#ffffff")
    assert names_in(tmp_path / "alone") == ["a.png"]


def test_force_replaces_the_cutouts_of_the_run_before_and_nothing_else(tmp_path, capsys):
    source, out = folder_of(tmp_path / "in", "a.png", "b.png", "c.png"), tmp_path / "out"
    assert main([str(source), "-o", str(out)]) == 0
    (source / "b.png").unlink()
    (source / "c.png").unlink()
    folder_of(out, "mine.png")

    assert main([str(source), "-o", str(out), "--force", "--dry-run"]) == 0
    assert names_in(out) == ["a.png", "b.png", "c.png", "manifest.json", "mine.png"]
    said = capsys.readouterr().err
    assert "2 files of the last run would be taken out of" in said and "other picture" not in said

    assert main([str(source), "-o", str(out), "--force"]) == 0
    assert names_in(out) == ["a.png", "manifest.json", "mine.png"]
    said = capsys.readouterr().err
    assert "2 files of the last run taken out of" in said and "1 other picture is in" in said


def test_force_over_a_folder_without_a_manifest_deletes_nothing_and_says_so(tmp_path, capsys):
    """What this command wrote before it kept a manifest."""
    source = folder_of(tmp_path / "in", "a.png")
    out = folder_of(tmp_path / "out", "a.png", "b.png", "c.png")

    assert main([str(source), "-o", str(out), "--force"]) == 0

    assert names_in(out) == ["a.png", "b.png", "c.png", "manifest.json"]
    said = capsys.readouterr().err
    assert "note: 2 other pictures are in" in said and "they stay" in said


def test_force_deletes_only_frames_its_own_manifest_lists_in_the_folder(tmp_path):
    source, out = folder_of(tmp_path / "in", "a.png"), tmp_path / "out"
    folder_of(tmp_path, "outside.png")
    folder_of(out, "other.png")
    (out / "anchors.json").write_text("{}")
    listed = [
        "../outside.png",
        "..\\outside.png",
        (tmp_path / "outside.png").as_posix(),
        "../in/a.png",
        "sub/../../outside.png",
        "anchors.json",
        "",
        3,
    ]
    rows = [{"file": name, "softened": 0} for name in listed]
    (out / "manifest.json").write_text(json.dumps({"files": rows}))
    cut_out(source, out, force=True)
    assert (tmp_path / "outside.png").exists() and (out / "anchors.json").exists()
    assert (source / "a.png").exists()

    # sprite-cleaner's manifest lists its files the same way; they are not this command's.
    row = {"file": "other.png", "finds": []}
    (out / "manifest.json").write_text(json.dumps({"files": [row]}))
    cut_out(source, out, force=True)
    assert (out / "other.png").exists()


def test_a_forced_run_that_fails_has_deleted_nothing(tmp_path):
    source, out = folder_of(tmp_path / "in", "a.png", "b.png"), tmp_path / "out"
    cut_out(source, out)
    (source / "a.png").rename(source / "c.png")
    (source / "d.png").write_bytes((source / "b.png").read_bytes()[:60])

    with pytest.raises(OSError):
        cut_out(source, out, force=True)

    assert {"a.png", "b.png", "manifest.json"} <= set(names_in(out))


def test_force_into_the_folder_read_keeps_what_it_read(tmp_path):
    """The last run's cutouts are this run's pictures."""
    out = tmp_path / "out"
    cut_out(folder_of(tmp_path / "in" / "walk", "a.png").parent, out, recursive=True)

    cut_out(out / "walk", out, force=True, color=WHITE)

    assert names_in(out) == ["a.png", "manifest.json", "walk/a.png"]


def test_nothing_forces_the_pictures_read_to_be_replaced(tmp_path, capsys):
    source = folder_of(tmp_path / "in", "a.png")
    folder_of(source / "walk", "b.png")
    before = {name: (source / name).read_bytes() for name in names_in(source)}

    for asked in (["-o", str(source)], ["-o", str(source / "walk"), "--recursive"]):
        for more in ([], ["--force"], ["--force", "--dry-run"]):
            assert main([str(source), "white", *asked, *more]) == 2
            said = capsys.readouterr().err
            assert "cannot be written into the folder they are read from" in said
    assert main([str(source / "a.png"), "white", "-o", str(source), "--force"]) == 2
    assert "the picture it is cut from" in capsys.readouterr().err

    assert {name: (source / name).read_bytes() for name in names_in(source)} == before


def test_another_tools_manifest_is_never_written_over(tmp_path, capsys):
    source, renders = folder_of(tmp_path / "in", "a.png"), folder_of(tmp_path / "exp", "r.png")
    told = '{"images": [{"file": "r.png", "prompt": "a fox", "seed": 7}]}'
    (renders / "manifest.json").write_text(told)

    assert main([str(source), "-o", str(renders), "--force"]) == 2

    assert "is not one this command wrote" in capsys.readouterr().err
    assert (renders / "manifest.json").read_text() == told
    assert names_in(renders) == ["manifest.json", "r.png"]


def test_dry_run_writes_nothing_but_still_reports(tmp_path):
    sprite_on().save(tmp_path / "a.png")

    (cutout,) = cut_out(tmp_path / "a.png", tmp_path / "out.png", dry_run=True)

    assert cutout.cleared == pytest.approx(0.75)
    assert not (tmp_path / "out.png").exists()


def test_an_empty_folder_is_an_error(tmp_path):
    with pytest.raises(ValueError):
        cut_out(tmp_path, tmp_path / "out")


# --- cli -------------------------------------------------------------------


def test_cli_end_to_end(tmp_path):
    sprite_on().save(tmp_path / "a.png")
    out = tmp_path / "out.png"

    assert main([str(tmp_path / "a.png"), "white", "-o", str(out), "-q"]) == 0
    assert alpha(Image.open(out))[0, 0] == 0
    assert alpha(Image.open(out))[16, 16] == 255


def test_cli_puts_one_picture_into_a_folder_that_is_not_there_yet(tmp_path, capsys):
    sprite_on().save(tmp_path / "hero.png")

    assert main([str(tmp_path / "hero.png"), "-o", f"{tmp_path}/newdir/"]) == 0
    assert (tmp_path / "newdir" / "hero.png").is_file()
    assert f"written to {tmp_path / 'newdir' / 'hero.png'}" in capsys.readouterr().err


def test_cli_names_the_folder_asked_for_after_a_recursive_run(tmp_path, capsys):
    source, out = tmp_path / "in", tmp_path / "out"
    (source / "idle").mkdir(parents=True)
    sprite_on().save(source / "idle" / "a.png")

    assert main([str(source), "--recursive", "-o", str(out)]) == 0
    assert f"written to {out}\n" in capsys.readouterr().err
    assert (out / "idle" / "a.png").is_file()


def test_cli_rejects_a_missing_input(tmp_path, capsys):
    assert main([str(tmp_path / "nope.png")]) == 2
    assert "no such file" in capsys.readouterr().err


def test_cli_says_when_the_key_matched_nothing(tmp_path, cli):
    code, err = cli("black", "-o", str(tmp_path / "o.png"), image=sprite_on((255, 0, 255, 255)))

    assert code == 0
    assert "almost nothing matched" in err


def _busy(path):
    from PIL import ImageDraw

    image = Image.new("RGBA", (64, 64), (255, 255, 255, 255))
    ImageDraw.Draw(image).rectangle((0, 40, 63, 63), fill=(60, 120, 40, 255))
    ImageDraw.Draw(image).ellipse((20, 10, 44, 34), fill=(200, 60, 40, 255))
    image.save(path)


def test_cli_notes_a_border_that_is_not_one_flat_colour(tmp_path, capsys):
    _busy(tmp_path / "a.png")
    assert main([str(tmp_path / "a.png"), "-o", str(tmp_path / "o.png")]) == 0
    err = capsys.readouterr().err
    assert "note: the border of 1 of 1 image is not one flat colour (a.png:" in err
    assert "remove-background <input> '#ffffff' --tolerance 40" in err


def test_cli_says_nothing_of_the_border_when_the_colour_is_named_or_flat(tmp_path, capsys):
    _busy(tmp_path / "a.png")
    assert main([str(tmp_path / "a.png"), "white", "-o", str(tmp_path / "o.png")]) == 0
    sprite_on().save(tmp_path / "b.png")
    assert main([str(tmp_path / "b.png"), "-o", str(tmp_path / "p.png")]) == 0
    assert "not one flat colour" not in capsys.readouterr().err


def test_a_sampled_cutout_records_how_busy_its_border_was(tmp_path):
    _busy(tmp_path / "a.png")
    [cutout] = cut_out(tmp_path / "a.png", tmp_path / "o.png")
    assert cutout.border_off > 0.25
    [named] = cut_out(tmp_path / "a.png", tmp_path / "p.png", color=(255, 255, 255))
    assert named.border_off is None


def rimmed_sprite():
    """A dark square wrapped in a one-pixel rim that is half white, half subject."""
    image = sprite_on()
    image.paste((132, 137, 142, 255), (7, 7, 25, 25))  # beyond the default tolerance
    image.paste((10, 20, 30, 255), (8, 8, 24, 24))
    return image


def test_defringe_clears_the_pale_rim_the_key_left_opaque():
    plain = remove_background(rimmed_sprite(), WHITE, defringe=0)
    clean = remove_background(rimmed_sprite(), WHITE)

    assert alpha(plain.image)[7, 16] == 255
    assert np.array(plain.image)[7, 16, 0] == 132
    assert 100 < alpha(clean.image)[7, 16] < 140
    assert np.array(clean.image)[7, 16, 0] < 20  # the subject's colour, not grey
    assert alpha(clean.image)[16, 16] == 255


def test_defringe_leaves_a_white_detail_inside_the_subject_alone():
    image = sprite_on()
    image.paste((255, 255, 255, 255), (14, 14, 18, 18))

    cutout = remove_background(image, WHITE)

    assert (alpha(cutout.image)[14:18, 14:18] == 255).all()
    assert (np.array(cutout.image)[14:18, 14:18, 0] == 255).all()


def test_defringe_of_zero_changes_nothing_on_a_clean_cut():
    off = remove_background(sprite_on(), WHITE, defringe=0)
    on = remove_background(sprite_on(), WHITE)

    assert np.array_equal(np.array(off.image), np.array(on.image))


def blocky_sprite(cell=8):
    """Pixel art upscaled by ``cell`` and blurred, the way an image model paints it."""
    # Shaded all over, as pixel art is: its many edges are what show the grid.
    art = Image.new("RGBA", (24, 24), (255, 255, 255, 255))
    shades = [(30, 30, 30, 255), (190, 120, 60, 255), (240, 220, 190, 255)]
    for y in range(4, 20):
        for x in range(5, 19):
            art.putpixel((x, y), shades[(x * 7 + y * 3) % 3])
    big = art.resize((24 * cell, 24 * cell), Image.Resampling.NEAREST)
    return big.filter(ImageFilter.GaussianBlur(1.2))


def test_smooth_fades_a_blurred_block_edge_but_pixel_does_not():
    image = blocky_sprite()

    smooth = remove_background(image, WHITE, tolerance=20)
    hard = remove_background(image, WHITE, method="pixel", tolerance=20)

    assert len(np.unique(alpha(smooth.image))) > 2
    assert set(np.unique(alpha(hard.image)).tolist()) == {0, 255}
    assert hard.softened == 0


def test_a_grid_snaps_the_cut_to_whole_blocks():
    cutout = remove_background(blocky_sprite(), WHITE, method="pixel", grid="auto", tolerance=20)

    assert cutout.grid is not None and cutout.grid.cell == 8
    kept = alpha(cutout.image) > 0
    assert kept.sum() == (14 * 8) * (16 * 8)
    assert kept[32:160, 40:152].all()


def test_a_named_grid_size_starts_where_the_blocks_do():
    image = Image.fromarray(np.roll(np.array(blocky_sprite()), (3, 5), axis=(0, 1)))

    found = remove_background(image, WHITE, method="pixel", grid="auto", tolerance=20)
    named = remove_background(image, WHITE, method="pixel", grid=8, tolerance=20)

    assert found.grid is not None and (found.grid.x0, found.grid.y0) == (5, 3)
    assert named.grid == found.grid
    assert named.image.tobytes() == found.image.tobytes()


def test_halo_repaints_the_rim_a_hard_key_leaves():
    image = sprite_on()
    image.paste((225, 225, 225, 255), (7, 7, 25, 25))
    image.paste((10, 20, 30, 255), (8, 8, 24, 24))

    plain = remove_background(image, WHITE, method="pixel")
    halo = remove_background(image, WHITE, method="halo")

    assert np.array(plain.image)[7, 16, :3].tolist() == [225, 225, 225]
    assert np.array(halo.image)[7, 16, :3].tolist() == [10, 20, 30]
    assert halo.repainted == 18 * 18 - 16 * 16


def test_checker_clears_a_painted_checkerboard():
    image = Image.new("RGBA", (32, 32), (255, 255, 255, 255))
    for y in range(0, 32, 4):
        for x in range(0, 32, 4):
            if (x // 4 + y // 4) % 2:
                image.paste((204, 204, 204, 255), (x, y, x + 4, y + 4))
    image.paste((10, 20, 30, 255), (8, 8, 24, 24))

    cutout = remove_background(image, sample_key(image, "checker"), method="checker")

    assert cutout.removed == 32 * 32 - 16 * 16


def test_outline_takes_no_colour_and_keeps_the_ringed_body():
    image = Image.new("RGBA", (32, 32), (90, 160, 220, 255))
    image.paste((15, 15, 15, 255), (8, 8, 24, 24))
    image.paste((240, 200, 60, 255), (9, 9, 23, 23))

    cutout = remove_background(image, sample_key(image, "outline"), method="outline")

    assert cutout.color is None
    assert cutout.removed == 32 * 32 - 16 * 16


@pytest.mark.parametrize(
    ("method", "knobs"),
    [
        ("pixel", {"soft": 10}),
        ("pixel", {"despill": True}),
        ("halo", {"defringe": 2}),
        ("smooth", {"grid": "auto"}),
        ("outline", {"edges": False}),
    ],
)
def test_a_setting_the_method_would_ignore_is_refused(method, knobs):
    color = None if method == "outline" else WHITE
    with pytest.raises(ValueError):
        remove_background(sprite_on(), color, method=method, **knobs)


def test_an_unknown_method_is_refused():
    with pytest.raises(ValueError, match="unknown method"):
        remove_background(sprite_on(), WHITE, method="magic")


def test_a_named_colour_is_refused_for_outline_and_checker():
    for method in ("outline", "checker"):
        with pytest.raises(ValueError):
            sample_key(sprite_on(), method, color=WHITE)


def test_cut_out_samples_the_key_each_method_wants(tmp_path):
    blocky_sprite().save(tmp_path / "a.png")

    (cutout,) = cut_out(tmp_path / "a.png", tmp_path / "o.png", method="halo", grid="auto")

    assert cutout.method == "halo"
    assert cutout.color == (255, 255, 255)
    assert (tmp_path / "o.png").exists()


def test_cli_keys_a_render_hard_on_its_grid(tmp_path, capsys):
    blocky_sprite().save(tmp_path / "a.png")
    out = tmp_path / "o.png"

    assert main([str(tmp_path / "a.png"), "-o", str(out), "-m", "pixel", "--grid", "auto"]) == 0

    assert "pixel, 8px grid" in capsys.readouterr().err
    assert set(np.unique(alpha(Image.open(out))).tolist()) == {0, 255}


def test_cli_dry_run_writes_nothing_for_a_hard_method(tmp_path):
    blocky_sprite().save(tmp_path / "a.png")

    assert (
        main([str(tmp_path / "a.png"), "-o", str(tmp_path / "o"), "-m", "halo", "--dry-run"]) == 0
    )

    assert not (tmp_path / "o").exists()


def test_cli_protects_an_existing_output_for_a_hard_method(tmp_path, capsys):
    blocky_sprite().save(tmp_path / "a.png")
    (tmp_path / "o.png").write_bytes(b"keep me")

    assert main([str(tmp_path / "a.png"), "-o", str(tmp_path / "o.png"), "-m", "pixel"]) == 2

    assert "--force" in capsys.readouterr().err
    assert (tmp_path / "o.png").read_bytes() == b"keep me"


def test_cli_suggests_a_hard_method_for_upscaled_pixel_art(tmp_path, cli):
    code, err = cli("-o", str(tmp_path / "o.png"), image=blocky_sprite())

    assert code == 0
    assert "--method pixel --grid auto" in err


def test_cli_says_when_no_grid_was_found(tmp_path, cli):
    code, err = cli("-o", str(tmp_path / "o.png"), "-m", "pixel", "--grid", "auto")

    assert code == 0
    assert "no pixel grid found" in err


@pytest.mark.parametrize(
    "argv, complaint",
    [
        (["puce-ish"], "not a colour"),
        (["--defringe", "-1"], "--defringe must be >= 0"),
        (["white", "-m", "outline"], "leave the colour out"),
        (["-m", "pixel", "--soft", "4"], "--soft is the smooth method's"),
        (["-m", "halo", "--despill"], "--despill is the smooth method's"),
        (["--grid", "auto"], "--grid needs a hard method"),
        (["-m", "pixel", "--halo-width", "1"], "--halo-width needs --method halo"),
        (["-m", "halo", "--outline-dark", "40"], "--outline-dark needs --method outline"),
        (["-m", "outline", "--everywhere"], "drop --everywhere"),
        (["-m", "outline", "--outline-dark", "300"], "between 0 and 255"),
        (["-m", "halo", "--halo-width", "-1"], "--halo-width must be >= 0"),
        (["#00ff00", "--sample-from", "top"], "--sample-from is for a colour that is sampled"),
        (["-m", "outline", "--sample-from", "top"], "--sample-from"),
    ],
)
def test_cli_refuses_a_setting_it_cannot_honour(cli, argv, complaint):
    code, err = cli(*argv)

    assert code == 2
    assert complaint in err


@pytest.mark.parametrize("value", ["0", "big", "-3"])
def test_cli_refuses_a_grid_that_is_not_auto_or_a_size(tmp_path, value):
    sprite_on().save(tmp_path / "a.png")

    with pytest.raises(SystemExit) as exit_:
        main([str(tmp_path / "a.png"), "-m", "pixel", "--grid", value])

    assert exit_.value.code == 2
