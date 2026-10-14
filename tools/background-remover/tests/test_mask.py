import numpy as np
import pytest

from background_remover.mask import (
    background_mask,
    checker_mask,
    distance,
    edge_connected,
    outline_mask,
    restroke,
    unmix,
)

WHITE = (255, 255, 255)


def canvas(color=(255, 255, 255, 255), size=(16, 16)):
    return np.full((size[1], size[0], 4), color, dtype=np.uint8)


def test_distance_is_the_widest_channel_gap():
    rgb = np.array([[[10, 20, 30], [255, 0, 0]]], dtype=np.uint8)

    assert distance(rgb, (10, 20, 40)).tolist() == [[10, 245]]


# --- reachability ----------------------------------------------------------


def test_a_hole_walled_off_from_the_border_is_not_reachable():
    near = np.ones((9, 9), dtype=bool)
    near[2:7, 2:7] = False  # a wall...
    near[3:6, 3:6] = True  # ...around a matching pocket

    reached = edge_connected(near)

    assert reached[0, 0]
    assert not reached[4, 4]


def test_a_gap_in_the_wall_lets_the_fill_through():
    near = np.ones((9, 9), dtype=bool)
    near[2:7, 2:7] = False
    near[3:6, 3:6] = True
    near[2, 4] = True  # a one-pixel doorway

    assert edge_connected(near)[4, 4]


def test_fills_run_diagonally_only_through_shared_sides():
    # Two blocks meeting at a corner: 4-connected, so the fill cannot cross.
    near = np.zeros((6, 6), dtype=bool)
    near[0:2, 0:2] = True
    near[2:4, 2:4] = True

    reached = edge_connected(near)

    assert reached[0, 0]
    assert not reached[2, 2]


def test_nothing_matching_reaches_nothing():
    assert not edge_connected(np.zeros((4, 4), dtype=bool)).any()


# --- the mask itself -------------------------------------------------------


def test_background_goes_and_the_subject_stays():
    image = canvas()
    image[4:12, 4:12] = (10, 20, 30, 255)

    keep = background_mask(image, WHITE)

    assert keep[0, 0] == 0.0
    assert keep[8, 8] == 1.0


def test_the_subjects_own_white_survives():
    image = canvas()
    image[4:12, 4:12] = (10, 20, 30, 255)
    image[7:9, 7:9] = (255, 255, 255, 255)  # a white eye, enclosed

    keep = background_mask(image, WHITE)

    assert keep[7, 7] == 1.0
    assert background_mask(image, WHITE, edges=False)[7, 7] == 0.0


def test_tolerance_forgives_a_background_that_is_not_quite_flat():
    image = canvas((250, 252, 255, 255))

    assert background_mask(image, WHITE, tolerance=0)[0, 0] == 1.0
    assert background_mask(image, WHITE, tolerance=8)[0, 0] == 0.0


def test_soft_fades_the_band_between_match_and_keep():
    image = canvas()
    image[:, 8:] = (235, 235, 235, 255)  # 20 away from white

    keep = background_mask(image, WHITE, tolerance=0, soft=40)

    assert keep[0, 0] == 0.0
    assert keep[0, 8] == pytest.approx(0.5)


def test_already_transparent_pixels_do_not_block_the_fill():
    image = canvas((0, 0, 0, 0))  # a transparent black border...
    image[6:10, 6:10] = (255, 255, 255, 255)  # ...around white background
    image[7:9, 7:9] = (10, 20, 30, 255)  # ...around a subject

    keep = background_mask(image, WHITE)

    assert keep[6, 6] == 0.0
    assert keep[7, 7] == 1.0


def test_a_negative_tolerance_is_refused():
    with pytest.raises(ValueError):
        background_mask(canvas(), WHITE, tolerance=-1)


# --- despill ---------------------------------------------------------------


def test_unmix_recovers_a_colour_blended_with_the_key():
    # Half red, half green key: the observed pixel is the average of the two.
    green = (0, 255, 0)
    rgb = np.array([[[128, 128, 0]]], dtype=np.uint8)
    alpha = np.array([[0.5]], dtype=np.float32)

    recovered = unmix(rgb, alpha, green, np.array([[True]]))

    assert recovered[0, 0].tolist() == [255, 1, 0]


def test_unmix_leaves_pixels_it_was_not_pointed_at():
    rgb = np.array([[[128, 128, 0]]], dtype=np.uint8)
    alpha = np.array([[0.5]], dtype=np.float32)

    untouched = unmix(rgb, alpha, (0, 255, 0), np.array([[False]]))

    assert untouched[0, 0].tolist() == [128, 128, 0]


def test_a_mask_without_soft_is_only_keep_or_erase():
    image = canvas()
    image[4:12, 4:12] = (10, 10, 10, 255)
    image[3, 4:12] = (240, 240, 240, 255)  # a blend a smooth key would fade

    keep = background_mask(image, WHITE, tolerance=20)

    assert set(np.unique(keep).tolist()) <= {0.0, 1.0}


LIGHT, DARK = (255, 255, 255), (204, 204, 204)


def checkerboard(size=16, square=4):
    y, x = np.mgrid[0:size, 0:size]
    light = ((x // square + y // square) % 2) == 0
    image = np.zeros((size, size, 4), dtype=np.uint8)
    image[light] = (*LIGHT, 255)
    image[~light] = (*DARK, 255)
    return image


def test_a_checker_mask_clears_both_squares_and_keeps_the_sprite():
    image = checkerboard()
    image[5:11, 5:11] = (180, 40, 40, 255)

    keep = checker_mask(image, (LIGHT, DARK))

    assert keep[0, 0] == 0 and keep[0, 4] == 0
    assert keep[8, 8] == 1
    assert keep.sum() == 36


def test_a_checker_colour_walled_inside_the_sprite_is_kept():
    image = checkerboard()
    image[4:12, 4:12] = (180, 40, 40, 255)
    image[7:9, 7:9] = (*DARK, 255)  # a grey detail the same as a square

    assert checker_mask(image, (LIGHT, DARK))[8, 8] == 1


def outlined(background):
    """A red body inside a dark ring, on ``background``."""
    image = background.copy()
    image[4:12, 4:12] = (20, 20, 20, 255)
    image[5:11, 5:11] = (200, 60, 40, 255)
    return image


def test_an_outline_mask_keeps_what_the_outline_encloses_on_a_gradient():
    ramp = np.linspace(120, 250, 16).astype(np.uint8)
    gradient = np.zeros((16, 16, 4), dtype=np.uint8)
    gradient[..., 0] = ramp[None, :]
    gradient[..., 1] = ramp[:, None]
    gradient[..., 2] = 180
    gradient[..., 3] = 255

    keep = outline_mask(outlined(gradient))

    assert keep[4:12, 4:12].all()
    assert keep.sum() == 64


def test_an_outline_mask_closes_a_one_pixel_break():
    image = outlined(canvas())
    image[4, 7] = (255, 255, 255, 255)  # a gap in the top of the ring

    closed = outline_mask(image, gap=1)
    leaky = outline_mask(image, gap=0)

    assert closed[8, 8] == 1
    assert closed[0, 0] == 0
    assert leaky[8, 8] == 0


def test_an_outline_mask_refuses_a_darkness_off_the_scale():
    with pytest.raises(ValueError):
        outline_mask(canvas(), dark=300)


def haloed():
    """A sprite after a hard key: dark outline, red body, and a pale rim the
    key left on the outline's outer side."""
    rgb = np.full((16, 16, 3), 255, dtype=np.uint8)
    alpha = np.zeros((16, 16), dtype=np.uint8)
    alpha[3:13, 3:13] = 255
    rgb[3:13, 3:13] = (230, 230, 230)  # the halo
    rgb[4:12, 4:12] = (20, 20, 20)
    rgb[5:11, 5:11] = (200, 60, 40)
    return rgb, alpha


def test_restroke_repaints_the_pale_rim_with_the_outline_colour():
    rgb, alpha = haloed()

    out, repainted = restroke(rgb, alpha, WHITE, width=2, tolerance=64)

    assert out[3, 8].tolist() == [20, 20, 20]
    assert repainted == 10 * 10 - 8 * 8


def test_restroke_brings_in_no_colour_the_sprite_did_not_have():
    rgb, alpha = haloed()
    kept = alpha > 0
    before = {tuple(c) for c in rgb[kept].tolist()} - {(230, 230, 230)}

    out, _ = restroke(rgb, alpha, WHITE)

    assert {tuple(c) for c in out[kept].tolist()} == before


def test_restroke_leaves_pixels_far_from_the_key_alone():
    rgb, alpha = haloed()

    out, _ = restroke(rgb, alpha, WHITE, width=2)

    assert np.array_equal(out[4:12, 4:12], rgb[4:12, 4:12])


def test_restroke_of_zero_width_changes_nothing():
    rgb, alpha = haloed()

    out, repainted = restroke(rgb, alpha, WHITE, width=0)

    assert repainted == 0
    assert np.array_equal(out, rgb)
