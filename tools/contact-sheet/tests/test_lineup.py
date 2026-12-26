"""The one-scale layout: cut-out figures on a line, beside the one they are measured against."""

import json

import pytest
from conftest import run_cli
from PIL import Image, ImageDraw

from contact_sheet import Figure, FigureError, Stand, line_up, read_stands, write_line_up
from contact_sheet.lineup import MARK

RED, BLUE = (200, 0, 0, 255), (0, 0, 200, 255)


def _figure(high, colour=RED, *, name="one", above=0, canvas=(60, 200), **stand):
    """A figure ``high`` rows tall standing at the canvas' foot, ``above`` rows of hat on it."""
    picture = Image.new("RGBA", canvas, (0, 0, 0, 0))
    foot = canvas[1] - 10
    ImageDraw.Draw(picture).rectangle((20, foot - high - above, 39, foot - 1), fill=colour)
    return Figure(picture, name, Stand(**stand))


def _rows(sheet, colour):
    """The first and the last row ``colour`` stands in."""
    rows = [
        y
        for y in range(sheet.height)
        if any(sheet.getpixel((x, y)) == colour for x in range(sheet.width))
    ]
    return rows[0], rows[-1]


def test_each_figure_is_as_tall_as_it_is_said_to_be_and_they_stand_on_one_line():
    sheet, measures = line_up(
        [_figure(100), _figure(50, BLUE, name="two", tall=1.5)], columns=4, height=120
    )
    red, blue = _rows(sheet, RED[:3]), _rows(sheet, BLUE[:3])
    assert red[1] - red[0] + 1 == pytest.approx(120, abs=2)
    assert blue[1] - blue[0] + 1 == pytest.approx(180, abs=2)
    assert red[1] == pytest.approx(blue[1], abs=1)
    assert measures[1]["tall"] == 1.5


def test_a_figure_told_nothing_is_as_large_as_it_was_drawn():
    _, measures = line_up([_figure(100), _figure(50, name="two")], columns=4, height=200)
    assert measures[1]["tall"] == 0.5
    assert measures[0]["scale"] == measures[1]["scale"] == 2


def test_a_hat_counts_only_when_the_head_is_not_told():
    foot = 190
    hat = {"name": "two", "above": 40, "tall": 1.0}
    plain, _ = line_up([_figure(100), _figure(100, BLUE, **hat)], columns=2, height=100)
    told, measures = line_up(
        [_figure(100), _figure(100, BLUE, head=foot - 100, **hat)], columns=2, height=100
    )
    assert _rows(plain, BLUE[:3])[0] == pytest.approx(_rows(plain, RED[:3])[0], abs=1)
    assert _rows(told, RED[:3])[0] - _rows(told, BLUE[:3])[0] == pytest.approx(40, abs=1)
    assert measures[1]["head"] == 90


def test_the_first_ones_height_runs_through_every_row():
    figures = [_figure(100), *(_figure(80, BLUE, name=f"n{i}") for i in range(4))]
    sheet, _ = line_up(figures, columns=2, height=100)
    dashed = [
        y
        for y in range(sheet.height)
        if sum(sheet.getpixel((x, y)) == MARK for x in range(sheet.width)) > sheet.width / 4
    ]
    assert len(dashed) == 3


def test_one_with_its_background_is_refused_though_its_alpha_is_a_shade_under_full():
    whole = Figure(Image.new("RGBA", (40, 40), (10, 200, 10, 250)), "guest")
    with pytest.raises(FigureError, match="has its background still") as refused:
        line_up([whole], columns=1, height=100)
    assert (refused.value.name, refused.value.why) == ("guest", "uncut")
    with pytest.raises(FigureError, match="nothing shows"):
        line_up([Figure(Image.new("RGBA", (9, 9)), "none")], columns=1, height=100)


@pytest.mark.parametrize("stand", [{"head": 190}, {"soles": 900}, {"tall": 90.0}])
def test_a_height_that_cannot_be_is_refused(stand):
    with pytest.raises(FigureError) as refused:
        line_up([_figure(100), _figure(100, name="two", **stand)], columns=2, height=100)
    assert (refused.value.name, refused.value.why) == ("two", "height")


@pytest.fixture
def people(tmp_path):
    folder = tmp_path / "people"
    folder.mkdir()
    for name, high in (("emperor", 100), ("guest", 80), ("sora", 90)):
        _figure(high).picture.save(folder / f"{name}.png")
    return folder


def test_a_folder_is_lined_up_beside_the_one_named(people, tmp_path):
    out = tmp_path / "sheets" / "people.png"
    made = write_line_up(
        people, out, against="sora", stands={"emperor.png": Stand(tall=1.25)}, height=90
    )
    assert [image["file"] for image in made["images"]] == ["sora.png", "emperor.png", "guest.png"]
    assert [image["tall"] for image in made["images"]] == [100.0, 125.0, 88.9]
    assert made["settings"]["against"] == "sora.png"
    assert json.loads(out.with_suffix(".json").read_text()) == made
    with Image.open(out) as sheet:
        assert sheet.size == (made["sheet"]["width"], made["sheet"]["height"])


def test_the_heights_file_is_read_and_checked(tmp_path):
    file = tmp_path / "heights.json"
    file.write_text('{"emperor": {"head": 103, "tall": 125}}')
    assert read_stands(file) == {"emperor": Stand(103, None, 1.25)}
    for wrong, said in (
        ('{"emperor": {"hed": 1}}', "has no hed"),
        ('{"emperor": {"head": -1}}', "whole rows"),
        ('{"emperor": {"tall": "x"}}', "a percentage"),
        ("[]", "must hold an object"),
        ("{", "is not JSON"),
    ):
        file.write_text(wrong)
        with pytest.raises(ValueError, match=said):
            read_stands(file)


def test_cli_lines_figures_up(people, tmp_path):
    out, heights = tmp_path / "s.png", tmp_path / "h.json"
    heights.write_text('{"emperor": {"tall": 125}}')
    asked = [people, "--layout", "one-scale", "--against", "sora", "-o", out]
    result = run_cli(*asked, "--heights", heights)
    assert result.returncode == 0, result.stderr
    assert "at one scale beside sora.png" in result.stderr
    assert out.is_file()
    assert "no picture called nobody" in run_cli(*asked[:-3], "nobody", "-o", out, "--force").stderr


@pytest.mark.parametrize(
    "bad", [["--against", "sora"], ["--layout", "one-scale", "--caption", "seed"]]
)
def test_cli_refuses_what_belongs_to_the_other_layout(people, tmp_path, bad):
    assert run_cli(people, "-o", tmp_path / "s.png", *bad).returncode == 2
