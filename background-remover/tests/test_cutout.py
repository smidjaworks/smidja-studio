from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from background_remover.cli import main
from background_remover.cutout import cut_out, plan, remove_background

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
    assert plan(source, tmp_path / "out")[0][1] == tmp_path / "out"
    assert plan(source, f"{tmp_path}/out/")[0][1] == tmp_path / "out" / "hero.png"


def test_a_folder_keeps_its_shape(tmp_path):
    (tmp_path / "run").mkdir()
    for name in ("a.png", "run/b.png"):
        sprite_on().save(tmp_path / name)
    (tmp_path / "notes.txt").write_text("skip me")

    flat = plan(tmp_path, tmp_path / "out")
    deep = plan(tmp_path, tmp_path / "out", recursive=True)

    assert [target.name for _, target in flat] == ["a.png"]
    assert [target.parent.name for _, target in deep] == ["out", "run"]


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


def test_cli_rejects_a_colour_it_cannot_read(tmp_path, capsys):
    sprite_on().save(tmp_path / "a.png")

    assert main([str(tmp_path / "a.png"), "puce-ish"]) == 2
    assert "not a colour" in capsys.readouterr().err


def test_cli_rejects_a_missing_input(tmp_path, capsys):
    assert main([str(tmp_path / "nope.png")]) == 2
    assert "no such file" in capsys.readouterr().err


def test_cli_says_when_the_key_matched_nothing(tmp_path, capsys):
    sprite_on((255, 0, 255, 255)).save(tmp_path / "a.png")

    assert main([str(tmp_path / "a.png"), "black", "-o", str(tmp_path / "o.png")]) == 0
    assert "almost nothing matched" in capsys.readouterr().err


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
    assert "remove-background <input> --color '#ffffff' --tolerance 40" in err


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


def test_a_negative_defringe_is_refused_on_the_command_line(tmp_path, capsys):
    sprite_on().save(tmp_path / "a.png")

    assert main([str(tmp_path / "a.png"), "--defringe", "-1"]) == 2
    assert "--defringe must be >= 0" in capsys.readouterr().err
