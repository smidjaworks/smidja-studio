"""cut-list: a JSON list of pictures cut into pieces, each by the same chain of the tools."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
from PIL import Image, ImageDraw

from sprite_workbench.cut_list import ListError, cut_list, read_list

GREEN, SHADOW, COAT = (0, 200, 0), (0, 90, 0), (120, 40, 160)


def _picture(path, *, sky=GREEN):
    """A coat on green: a gap closed in by it, its shadow beside it, and a loose speck."""
    image = Image.new("RGB", (64, 48), GREEN)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 63, 2), fill=sky)
    draw.rectangle((20, 8, 43, 39), fill=COAT)
    draw.rectangle((30, 20, 33, 23), fill=GREEN)
    draw.rectangle((44, 30, 53, 39), fill=SHADOW)
    draw.rectangle((5, 40, 6, 41), fill=COAT)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


@pytest.fixture
def folder(tmp_path):
    _picture(tmp_path / "pictures" / "guest.png")
    _picture(tmp_path / "pictures" / "80ad.png")
    return tmp_path


def _list(folder, *pieces, **settings):
    told = {"pictures": "pictures", "output": "art", "pieces": list(pieces), **settings}
    file = folder / "list.json"
    file.write_text(json.dumps(told), encoding="utf-8")
    return file


def _cut(folder, *pieces, **settings):
    return cut_list(read_list(_list(folder, *pieces, **settings)), at_once=1)


def _open(folder, name):
    return Image.open(folder / "art" / f"{name}.png")


def _colours(image):
    return {pixel[:3] for _, pixel in image.getcolors(9999) if pixel[3]}


def test_a_piece_is_cut_of_its_background_gaps_specks_and_shadow_then_trimmed_and_sized(folder):
    done = _cut(
        folder,
        {"name": "people/guest", "picture": "80ad.png", "shadows": ["#005a00"], "size": "x64"},
        trim=True,
    )
    piece = done["pieces"][0]
    assert piece["file"] == "people/guest.png"
    assert piece["color"] == "#00c800"
    assert (piece["shadows"], piece["size"]) == (1, [48, 64])
    made = _open(folder, "people/guest")
    assert made.size == (48, 64)
    assert _colours(made) == {COAT}
    assert made.getpixel((24, 28))[3] == 0, "the gap the coat closes in"
    assert (done["written"], done["refused"], done["left"]) == (1, [], [])


def test_what_a_piece_says_goes_over_what_the_list_says_of_all(folder):
    listed = read_list(
        _list(
            folder,
            {"name": "guest", "cut": {"tolerance": 30}, "inside": False, "speck_size": 0},
            {"name": "80ad"},
            cut={"halo_width": 1, "tolerance": 50},
            edge={"tolerance": 80},
            trim=True,
        )
    )
    one, other = listed.pieces
    assert (one.cut.tolerance, one.cut.halo_width) == (30, 1)
    assert (other.cut.tolerance, other.cut.halo_width) == (50, 1)
    assert one.inside is None and other.inside is not None
    assert one.edge == other.edge and one.edge.tolerance == 80
    assert (one.speck_size, one.trim) == (0, True)


def test_a_step_left_out_for_all_comes_back_for_the_piece_that_says_how(folder):
    listed = read_list(
        _list(folder, {"name": "guest", "edge": {"tolerance": 10}}, {"name": "80ad"}, edge=False)
    )
    assert [piece.edge and piece.edge.tolerance for piece in listed.pieces] == [10, None]


def test_a_picture_not_cut_is_only_brought_to_its_size(folder):
    done = _cut(folder, {"name": "guest", "cut": False, "size": 32})
    assert done["pieces"][0]["color"] is None
    made = _open(folder, "guest")
    assert made.size == (32, 24)
    assert made.getchannel("A").getextrema() == (255, 255)


def test_the_background_is_read_off_the_top_when_the_piece_stands_on_the_other_edges(folder):
    picture = folder / "pictures" / "hill.png"
    image = Image.new("RGB", (64, 48), COAT)
    ImageDraw.Draw(image).rectangle((0, 0, 63, 9), fill=GREEN)
    image.save(picture)
    done = _cut(folder, {"name": "hill", "cut": {"sample_from": "top"}, "inset": [2, 0, 2, 0]})
    assert done["pieces"][0]["color"] == "#00c800"
    made = _open(folder, "hill")
    assert made.size == (60, 48)
    assert _colours(made) == {COAT}


def test_one_that_fails_is_named_and_the_others_are_cut(folder):
    empty = folder / "pictures" / "empty.png"
    Image.new("RGB", (16, 16), GREEN).save(empty)
    done = _cut(folder, {"name": "gone"}, {"name": "empty"}, {"name": "guest"})
    assert done["refused"] == ["gone", "empty"]
    assert "is not there" in done["pieces"][0]["error"]
    assert "nothing is left" in done["pieces"][1]["error"]
    assert done["written"] == 1 and _open(folder, "guest").size == (64, 48)


def test_what_is_there_is_written_over_only_when_the_list_or_the_call_says_so(folder):
    (folder / "art").mkdir()
    (folder / "art" / "guest.png").write_bytes(b"mine")
    listed = read_list(_list(folder, {"name": "guest"}, {"name": "80ad"}))
    with pytest.raises(ListError, match=r"guest\.png in .* would be written over"):
        cut_list(listed, at_once=1)
    assert not (folder / "art" / "80ad.png").exists(), "nothing is cut"
    cut_list(listed, only=["80ad"], at_once=1)
    cut_list(listed, only=["guest"], overwrite=True, at_once=1)
    assert _open(folder, "guest").size == (64, 48)
    _cut(folder, {"name": "guest"}, overwrite=True)


def test_a_dry_run_says_what_would_come_and_writes_nothing(folder):
    done = cut_list(
        read_list(_list(folder, {"name": "guest", "trim": True})), dry_run=True, steps=folder / "s"
    )
    assert done["pieces"][0]["size"][0] < 64 and done["written"] == 0
    assert not (folder / "art").exists() and not (folder / "s").exists()


def test_the_steps_are_kept_in_order(folder):
    cut_list(read_list(_list(folder, {"name": "guest", "trim": True})), steps=folder / "steps")
    kept = sorted(path.name for path in (folder / "steps" / "guest").iterdir())
    assert kept == ["1-cut.png", "2-inside.png", "3-edge.png", "4-trim.png"]


def test_no_piece_is_begun_when_the_time_is_up(folder):
    listed = read_list(_list(folder, {"name": "guest"}, {"name": "80ad"}))
    assert cut_list(listed, seconds=0)["left"] == ["guest", "80ad"]


@pytest.mark.parametrize(
    ("piece", "said"),
    [
        ({"name": "guest", "sixe": 3}, "has no sixe; it takes name, picture"),
        ({"name": "guest", "cut": {"tolerence": 3}}, "cut has no tolerence"),
        ({"name": "guest", "cut": {"color": "greenish"}}, "piece 'guest': cut: color"),
        ({"name": "guest", "cut": {"tolerance": 300}}, "must be 0 to 255"),
        ({"name": "guest", "cut": False, "shadows": ["#005a00"]}, "is not cut, so no shadow"),
        ({"name": "guest", "size": "wide"}, 'must be a width (512), "230x26" or "x300"'),
        ({"name": "guest", "size": 0}, "must be 1 to"),
        ({"name": "guest", "inset": [1, 2]}, "[left, top, right, bottom]"),
        ({"name": "../guest"}, "is no name for a file in the output folder"),
        ({"name": "C:/guest"}, "is a name not every system takes"),
        ({"picture": "guest.png"}, 'piece 1 has no "name"'),
    ],
)
def test_a_list_told_wrongly_is_refused_whole(folder, piece, said):
    with pytest.raises(ListError) as refused:
        read_list(_list(folder, piece))
    assert said in str(refused.value)


def test_two_pieces_of_one_file_and_one_over_its_picture_are_refused(folder):
    with pytest.raises(ListError, match="both be written"):
        read_list(_list(folder, {"name": "guest"}, {"name": "Guest", "picture": "80ad.png"}))
    with pytest.raises(ListError, match="written over a picture of the list"):
        read_list(_list(folder, {"name": "guest"}, output="pictures"))


# ---- the command ---------------------------------------------------------------------------


def _command(*args):
    return subprocess.run(
        [sys.executable, "-m", "sprite_workbench.cut_list_cli", *map(str, args)],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )


def test_the_command_cuts_at_once_says_each_piece_and_ends_with_what_failed(folder):
    listed = _list(folder, {"name": "guest", "trim": True}, {"name": "80ad"}, {"name": "gone"})
    done = _command(listed, "--json")
    assert done.returncode == 1, done.stderr
    answer = json.loads(done.stdout)
    assert [piece["name"] for piece in answer["pieces"]] == ["guest", "80ad", "gone"]
    assert "cut #00c800, trimmed" in done.stderr
    assert "2 of 3 pieces written to" in done.stderr and "1 refused: gone" in done.stderr
    again = _command(listed, "--only", "guest", "--force", "-q")
    assert (again.returncode, again.stdout, again.stderr) == (0, "", "")


def test_the_command_refuses_a_list_that_is_not_there_or_not_json(folder):
    assert "no such list" in _command(folder / "gone.json").stderr
    broken = folder / "broken.json"
    broken.write_text('{"pieces": [}', encoding="utf-8")
    refused = _command(broken)
    assert refused.returncode == 2 and "is not JSON: line 1" in refused.stderr
    assert "no piece called x" in _command(_list(folder, {"name": "guest"}), "--only", "x").stderr
