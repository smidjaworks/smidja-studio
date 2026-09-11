import numpy as np
import pytest

from background_remover.mask import background_mask, distance, edge_connected, unmix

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
