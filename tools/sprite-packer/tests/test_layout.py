import pytest

from sprite_packer.layout import (
    Sprite,
    expand,
    grid_layout,
    grid_shape,
    next_power_of_two,
    shelf_layout,
)


def uniform(count: int, size: int = 32) -> list[Sprite]:
    return [Sprite(size, size, name=f"s{i}") for i in range(count)]


# --- grid shape ------------------------------------------------------------


@pytest.mark.parametrize(
    "count, columns, rows, expected",
    [
        (9, None, None, (3, 3)),  # square when it can be
        (10, None, None, (4, 3)),  # near-square otherwise
        (10, 5, None, (5, 2)),
        (10, None, 2, (5, 2)),
        (10, 4, None, (4, 3)),  # last row is short
        (8, 4, 4, (4, 4)),  # an oversized grid is the caller's business
    ],
)
def test_grid_shape(count, columns, rows, expected):
    assert grid_shape(count, columns, rows) == expected


def test_grid_shape_rejects_a_grid_that_cannot_hold_everything():
    with pytest.raises(ValueError, match="holds 6"):
        grid_shape(10, 3, 2)


@pytest.mark.parametrize("kwargs", [{"columns": 0}, {"rows": -1}])
def test_grid_shape_rejects_nonsense(kwargs):
    with pytest.raises(ValueError):
        grid_shape(4, kwargs.get("columns"), kwargs.get("rows"))


# --- grid layout -----------------------------------------------------------


def test_grid_places_frames_left_to_right_then_down():
    layout = grid_layout(uniform(6), columns=3)

    assert (layout.width, layout.height) == (96, 64)
    assert [(b.x, b.y) for b in layout.boxes] == [
        (0, 0),
        (32, 0),
        (64, 0),
        (0, 32),
        (32, 32),
        (64, 32),
    ]


def test_padding_sits_between_cells_and_margin_around_the_sheet():
    layout = grid_layout(uniform(4), columns=2, padding=4, margin=10)

    # 2 cells of 32, one 4px gap, 10px of border on each side.
    assert (layout.width, layout.height) == (2 * 32 + 4 + 20, 2 * 32 + 4 + 20)
    assert [(b.x, b.y) for b in layout.boxes] == [
        (10, 10),
        (46, 10),
        (10, 46),
        (46, 46),
    ]


def test_cell_is_the_largest_source_and_smaller_frames_are_centred():
    sprites = [Sprite(32, 32), Sprite(16, 16), Sprite(20, 30)]
    layout = grid_layout(sprites, columns=3)

    assert layout.cell == (32, 32)
    # The 16x16 sits in the middle of the second cell: 32 + (32-16)//2.
    assert (layout.boxes[1].x, layout.boxes[1].y) == (40, 8)
    assert (layout.boxes[2].x, layout.boxes[2].y) == (70, 1)


def test_trimmed_frames_keep_their_original_registration():
    # Two frames from a 32x32 canvas, trimmed to different rectangles. On the
    # sheet they must land where they sat in that canvas, or the animation
    # jitters.
    sprites = [
        Sprite(10, 10, cell_width=32, cell_height=32, offset_x=4, offset_y=6),
        Sprite(8, 12, cell_width=32, cell_height=32, offset_x=20, offset_y=2),
    ]
    layout = grid_layout(sprites, columns=2)

    assert layout.cell == (32, 32)
    assert (layout.boxes[0].x, layout.boxes[0].y) == (4, 6)
    assert (layout.boxes[1].x, layout.boxes[1].y) == (32 + 20, 2)
    assert (layout.boxes[1].width, layout.boxes[1].height) == (8, 12)


def test_forced_cell_smaller_than_a_frame_is_refused():
    with pytest.raises(ValueError, match="larger than the 16x16 cell"):
        grid_layout([Sprite(32, 32, name="big.png")], cell=(16, 16))


def test_forced_cell_is_honoured():
    layout = grid_layout(uniform(2, size=16), columns=2, cell=(24, 24))

    assert layout.cell == (24, 24)
    assert layout.width == 48
    assert (layout.boxes[0].x, layout.boxes[0].y) == (4, 4)


@pytest.mark.parametrize("kwargs", [{"padding": -1}, {"margin": -2}])
def test_negative_spacing_is_refused(kwargs):
    with pytest.raises(ValueError):
        grid_layout(uniform(2), **kwargs)


def test_empty_input_is_refused():
    with pytest.raises(ValueError, match="no sprites"):
        grid_layout([])


# --- shelf layout ----------------------------------------------------------


def test_shelf_packing_wraps_at_max_width():
    sprites = [Sprite(40, 10) for _ in range(3)]
    layout = shelf_layout(sprites, max_width=100)

    # Two fit on the first shelf, the third starts a second one.
    assert [(b.x, b.y) for b in layout.boxes] == [(0, 0), (40, 0), (0, 10)]
    assert (layout.width, layout.height) == (80, 20)


def test_shelf_packing_sorts_tall_first_but_reports_in_input_order():
    sprites = [Sprite(10, 5, name="short"), Sprite(10, 20, name="tall")]
    layout = shelf_layout(sprites, max_width=100)

    assert [b.index for b in layout.boxes] == [0, 1]
    # The tall one was placed first, so it owns the left edge.
    assert (layout.boxes[1].x, layout.boxes[1].y) == (0, 0)
    assert (layout.boxes[0].x, layout.boxes[0].y) == (10, 0)


def test_shelf_packing_beats_the_grid_on_mismatched_sizes():
    sprites = [Sprite(64, 64)] + [Sprite(8, 8) for _ in range(8)]

    grid = grid_layout(sprites)
    packed = shelf_layout(sprites, max_width=128)

    assert packed.width * packed.height < grid.width * grid.height
    assert packed.occupancy > grid.occupancy


def test_shelf_packing_refuses_a_sprite_wider_than_the_sheet():
    with pytest.raises(ValueError, match="wider than"):
        shelf_layout([Sprite(200, 10, name="wide.png")], max_width=128)


def test_shelf_padding_and_margin_are_respected():
    sprites = [Sprite(20, 20), Sprite(20, 20)]
    layout = shelf_layout(sprites, max_width=100, padding=5, margin=3)

    assert [(b.x, b.y) for b in layout.boxes] == [(3, 3), (28, 3)]
    # Right edge of the last sprite (48) plus the margin; the gap between the
    # two is inside the sheet, not tacked onto the end of it.
    assert (layout.width, layout.height) == (51, 26)


# --- canvas expansion ------------------------------------------------------


@pytest.mark.parametrize(
    "value, expected", [(1, 1), (2, 2), (3, 4), (100, 128), (256, 256), (257, 512)]
)
def test_next_power_of_two(value, expected):
    assert next_power_of_two(value) == expected


def test_expand_grows_the_canvas_without_moving_anything():
    layout = grid_layout(uniform(6), columns=3)  # 96x64
    grown = expand(layout, pot=True)

    assert (grown.width, grown.height) == (128, 64)
    assert grown.boxes == layout.boxes


def test_square_expansion_uses_the_longer_side():
    layout = expand(grid_layout(uniform(6), columns=3), square=True)
    assert (layout.width, layout.height) == (96, 96)


def test_pot_and_square_together():
    layout = expand(grid_layout(uniform(6), columns=3), pot=True, square=True)
    assert (layout.width, layout.height) == (128, 128)


def test_occupancy_reports_how_much_is_actually_sprite():
    layout = grid_layout(uniform(4, size=32), columns=2)
    assert layout.occupancy == 1.0

    padded = grid_layout(uniform(4, size=32), columns=2, padding=32)
    assert padded.occupancy == pytest.approx(4 * 32 * 32 / (96 * 96))
