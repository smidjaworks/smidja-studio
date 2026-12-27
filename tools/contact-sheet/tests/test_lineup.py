"""The one-scale layout: cut-out figures on a line, beside the one they are measured against."""

import itertools
import json

import pytest
from conftest import run_cli
from PIL import Image, ImageDraw

from contact_sheet import (
    Figure,
    FigureError,
    SheetTooLarge,
    Stand,
    line_up,
    lineup,
    read_stands,
    write_line_up,
)
from contact_sheet.lineup import MARK

RED, BLUE = (200, 0, 0, 255), (0, 0, 200, 255)


def _drawn(high, colour=RED, *, above=0, canvas=(60, 200), ground=(0, 0, 0, 0)):
    """A figure ``high`` rows tall standing at the canvas' foot, ``above`` rows of hat on it."""
    picture = Image.new("RGBA", canvas, ground)
    foot = canvas[1] - 10
    ImageDraw.Draw(picture).rectangle((20, foot - high - above, 39, foot - 1), fill=colour)
    return picture


@pytest.fixture
def figure(tmp_path):
    """Makes a ``Figure`` of a file, drawn as ``_drawn`` draws it or the ``picture`` given."""
    made = itertools.count()

    def make(high=100, colour=RED, *, name="one", picture=None, above=0, ground=(0,) * 4, **stand):
        file = tmp_path / f"figure-{next(made)}.png"
        (picture or _drawn(high, colour, above=above, ground=ground)).save(file)
        return Figure(file, name, Stand(**stand))

    return make


def _rows(sheet, colour):
    """The first and the last row ``colour`` stands in."""
    rows = [
        y
        for y in range(sheet.height)
        if any(sheet.getpixel((x, y)) == colour for x in range(sheet.width))
    ]
    return rows[0], rows[-1]


def test_each_figure_is_as_tall_as_it_is_said_to_be_and_they_stand_on_one_line(figure):
    sheet, measures = line_up(
        [figure(100), figure(50, BLUE, name="two", tall=1.5)], columns=4, height=120
    )
    red, blue = _rows(sheet, RED[:3]), _rows(sheet, BLUE[:3])
    assert red[1] - red[0] + 1 == pytest.approx(120, abs=2)
    assert blue[1] - blue[0] + 1 == pytest.approx(180, abs=2)
    assert red[1] == pytest.approx(blue[1], abs=1)
    assert measures[1]["tall"] == 1.5


def test_a_figure_told_nothing_is_as_large_as_it_was_drawn(figure):
    _, measures = line_up([figure(100), figure(50, name="two")], columns=4, height=200)
    assert measures[1]["tall"] == 0.5
    assert measures[0]["scale"] == measures[1]["scale"] == 2


def test_a_haze_nobody_sees_is_no_height(figure):
    haze = figure(80, BLUE, name="two", ground=(9, 9, 9, 8))
    _, measures = line_up([figure(100), haze], columns=2, height=100)
    assert (measures[1]["head"], measures[1]["soles"], measures[1]["tall"]) == (110, 190, 0.8)


def test_a_hat_counts_only_when_the_head_is_not_told(figure):
    foot = 190
    hat = {"name": "two", "above": 40, "tall": 1.0}
    plain, _ = line_up([figure(100), figure(100, BLUE, **hat)], columns=2, height=100)
    told, measures = line_up(
        [figure(100), figure(100, BLUE, head=foot - 100, **hat)], columns=2, height=100
    )
    assert _rows(plain, BLUE[:3])[0] == pytest.approx(_rows(plain, RED[:3])[0], abs=1)
    assert _rows(told, RED[:3])[0] - _rows(told, BLUE[:3])[0] == pytest.approx(40, abs=1)
    assert measures[1]["head"] == 90


def test_the_first_ones_height_runs_through_every_row(figure):
    figures = [figure(100), *(figure(80, BLUE, name=f"n{i}") for i in range(4))]
    sheet, _ = line_up(figures, columns=2, height=100)
    dashed = [
        y
        for y in range(sheet.height)
        if sum(sheet.getpixel((x, y)) == MARK for x in range(sheet.width)) > sheet.width / 4
    ]
    assert len(dashed) == 3


def test_one_with_its_background_is_refused_though_its_alpha_is_a_shade_under_full(figure):
    whole = figure(name="guest", picture=Image.new("RGBA", (40, 40), (10, 200, 10, 250)))
    with pytest.raises(FigureError, match="has its background still") as refused:
        line_up([whole], columns=1, height=100)
    assert (refused.value.name, refused.value.why) == ("guest", "uncut")
    with pytest.raises(FigureError, match="nothing shows"):
        line_up([figure(picture=Image.new("RGBA", (9, 9)))], columns=1, height=100)


def test_a_sheet_too_large_is_refused_before_anything_is_scaled(figure, monkeypatch):
    monkeypatch.setattr(lineup, "_scaled", lambda one: pytest.fail("nothing is scaled yet"))
    tall = [figure(100), *(figure(100, tall=20.0, name=f"n{i}") for i in range(3))]
    with pytest.raises(SheetTooLarge, match="make the figures smaller") as refused:
        line_up(tall, columns=1, height=512)
    assert refused.value.size[1] > lineup.MAX_SIDE
    with pytest.raises(SheetTooLarge):  # each side would do, the whole would not
        line_up(tall[:2] * 6, columns=12, height=512)


def test_a_long_name_is_cut_short_and_never_how_tall_its_figure_is(figure, monkeypatch):
    said = []
    text = ImageDraw.ImageDraw.text

    def heard(draw, at, words, **how):
        if draw.mode == "RGB":  # the sheet, not a letter looked up in the typeface
            said.append(words)
        text(draw, at, words, **how)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", heard)
    long = figure(100, name="emperor of the northern isles", tall=1.25)
    line_up([figure(100, name="Jiří"), long], columns=2, height=160)
    assert said[0] == "Jiří" and said[1].startswith("emp") and said[1].endswith("… · 125 %")
    said.clear()
    line_up([figure(100), long], columns=2, height=160, names=False)
    assert said == []


@pytest.mark.parametrize("stand", [{"head": 190}, {"soles": 900}, {"tall": 90.0}, {"tall": 0.0}])
def test_a_height_that_cannot_be_is_refused(figure, stand):
    with pytest.raises(FigureError) as refused:
        line_up([figure(100), figure(100, name="two", **stand)], columns=2, height=100)
    assert (refused.value.name, refused.value.why) == ("two", "height")


@pytest.fixture
def people(tmp_path):
    folder = tmp_path / "people"
    folder.mkdir()
    for name, high in (("emperor", 100), ("guest", 80), ("sora", 90)):
        _drawn(high).save(folder / f"{name}.png")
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


@pytest.mark.parametrize(
    ("stands", "said"),
    [
        ({"emperor": Stand(tall=1.2), "emperor.png": Stand(tall=1.3)}, "told of twice"),
        ({"sora": Stand(tall=0.5)}, "so it is 100 % tall"),
    ],
)
def test_what_would_be_passed_over_is_refused(people, tmp_path, stands, said):
    with pytest.raises(ValueError, match=said):
        write_line_up(people, tmp_path / "s.png", against="sora", stands=stands)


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


def test_cli_never_lines_a_sheet_up_with_its_own_figures(people):
    out = people / "line.png"
    asked = [people, "--layout", "one-scale", "-o", out]
    assert run_cli(*asked).returncode == 0
    before = out.read_bytes()
    again = run_cli(*asked, "--force")
    assert again.returncode == 2 and "a picture it is made from" in again.stderr
    assert out.read_bytes() == before


def test_cli_never_writes_over_the_heights_it_read(people, tmp_path):
    heights = tmp_path / "line.json"
    heights.write_text('{"emperor": {"tall": 125}}')
    asked = [people, "--layout", "one-scale", "--heights", heights, "-o", tmp_path / "line.png"]
    result = run_cli(*asked, "--force")
    assert result.returncode == 2 and "would replace it" in result.stderr
    assert "emperor" in heights.read_text()


@pytest.mark.parametrize(
    "bad", [["--against", "sora"], ["--layout", "one-scale", "--caption", "seed"]]
)
def test_cli_refuses_what_belongs_to_the_other_layout(people, tmp_path, bad):
    assert run_cli(people, "-o", tmp_path / "s.png", *bad).returncode == 2
