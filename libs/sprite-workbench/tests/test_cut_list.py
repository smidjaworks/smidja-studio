"""cut-list: a JSON list of pictures cut into pieces, each by the same chain of the tools."""

from __future__ import annotations

import json
import os
import random
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from sprite_workbench.cut_list import ListError, cut_list, make_piece, read_list

# The shadow is farther off the green than the halo of a cut reaches, so no edge of it is redrawn.
GREEN, SHADOW, COAT = (0, 230, 0), (0, 90, 0), (120, 40, 160)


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
    assert piece["color"] == "#00e600"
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
    assert done["pieces"][0]["color"] == "#00e600"
    made = _open(folder, "hill")
    assert made.size == (60, 48)
    assert _colours(made) == {COAT}


def _noisy(size=(120, 90), *, seed=7):
    """A picture as a model renders it: its green is noise, hardly two pixels of one colour."""
    grain = random.Random(seed)
    image = Image.new("RGB", size)
    image.putdata(
        [
            tuple(max(0, min(255, side + grain.randint(-9, 9))) for side in GREEN)
            for _ in range(size[0] * size[1])
        ]
    )
    return image


@pytest.mark.parametrize("flat", ["a post on the lower edge", "a line round the picture"])
def test_the_background_is_not_the_flattest_colour_of_the_edge(folder, flat):
    image = _noisy()
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 30, 79, 89 if "post" in flat else 69), fill=COAT)
    if "line" in flat:
        draw.rectangle((0, 0, 119, 89), outline=(0, 0, 0))
    image.save(folder / "pictures" / "post.png")
    done = _cut(folder, {"name": "post", "trim": True, "inset": 2 if "line" in flat else 0})
    red, green, blue = bytes.fromhex(done["pieces"][0]["color"][1:])
    assert red < 20 and blue < 20 and green > 210
    made = _open(folder, "post")
    assert COAT in _colours(made)
    if "post" in flat:
        assert made.size[0] in range(40, 43) and done["noted"] == []


def test_a_piece_worth_a_second_look_is_named_with_why(folder):
    pictures = folder / "pictures"
    two_skies = Image.new("RGB", (64, 48), GREEN)
    ImageDraw.Draw(two_skies).rectangle((0, 6, 63, 41), fill=(230, 0, 230))
    two_skies.save(pictures / "two.png")
    parts = Image.new("RGB", (64, 48), GREEN)
    draw = ImageDraw.Draw(parts)
    for left in (4, 24, 44):
        draw.rectangle((left, 10, left + 11, 40), fill=COAT)
    parts.save(pictures / "parts.png")
    dot = Image.new("RGB", (64, 48), GREEN)
    dot.putpixel((30, 20), COAT)
    dot.save(pictures / "dot.png")
    done = _cut(
        folder,
        {"name": "guest"},
        {"name": "two"},
        {"name": "parts"},
        {"name": "dot", "cut": {"method": "pixel"}},
        {"name": "same", "picture": "parts.png", "speck_size": 60},
        {"name": "missed", "picture": "guest.png", "cut": {"color": "#ff00ff"}},
    )
    notes = {piece["name"]: piece.get("note", "") for piece in done["pieces"]}
    assert "much of its edge is there still" in notes["two"]
    assert "went as loose parts" in notes["parts"] and "67%" in notes["parts"]
    assert "hardly anything is left" in notes["dot"]
    assert "almost nothing was cut" in notes["missed"]
    assert notes["guest"] == notes["same"] == ""
    assert done["noted"] == ["two", "parts", "dot", "missed"]


def test_a_picture_cut_before_is_not_cut_on_whatever_colour_its_edge_has_left(folder):
    image = Image.new("RGBA", (64, 48), (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((20, 8, 43, 47), fill=(*COAT, 255))
    image.save(folder / "pictures" / "done.png")
    done = _cut(folder, {"name": "done"}, {"name": "kept", "picture": "done.png", "cut": False})
    assert done["refused"] == ["done"] and '"cut": false' in done["pieces"][0]["error"]


@pytest.mark.parametrize("piece", [{"size": 2000}, {"size": 20, "inset": [19, 0, 19, 0]}])
def test_a_piece_that_would_be_no_picture_is_refused(folder, piece):
    if piece["size"] == 2000:  # a sliver: its other side would be a hundred times as long
        image = Image.new("RGB", (64, 48), GREEN)
        ImageDraw.Draw(image).rectangle((30, 4, 30, 43), fill=COAT)
    else:
        image = Image.new("RGB", (64, 48), GREEN)
        ImageDraw.Draw(image).rectangle((2, 4, 12, 43), fill=COAT)
    image.save(folder / "pictures" / "thin.png")
    done = _cut(folder, {"name": "thin", "trim": piece["size"] == 2000, **piece})
    why = done["pieces"][0]["error"]
    assert "no side goes over" in why or "leaves nothing that shows" in why
    assert not (folder / "art" / "thin.png").exists()


def test_one_that_fails_is_named_and_the_others_are_cut(folder):
    empty = folder / "pictures" / "empty.png"
    Image.new("RGB", (16, 16), GREEN).save(empty)
    done = _cut(folder, {"name": "gone"}, {"name": "empty"}, {"name": "guest"})
    assert done["refused"] == ["gone", "empty"]
    assert "is not there" in done["pieces"][0]["error"]
    assert "nothing is left" in done["pieces"][1]["error"]
    assert done["written"] == 1 and _open(folder, "guest").size == (64, 48)


def _too_much_for_one(piece, **knobs):
    """``make_piece``, but the system ends the process that has the big one in hand."""
    if piece.name == "big":
        os._exit(9)
    return make_piece(piece, **knobs)


def test_one_that_ends_its_process_does_not_stop_the_list(folder, monkeypatch):
    names = ["guest", "big", *(f"more{n}" for n in range(5))]
    listed = read_list(_list(folder, *({"name": n, "picture": "guest.png"} for n in names)))
    monkeypatch.setattr("sprite_workbench.cut_list.make_piece", _too_much_for_one)
    done = cut_list(listed, at_once=2)
    assert done["refused"] == ["big"] and done["left"] == [] and done["written"] == 6
    assert "too large" in next(p["error"] for p in done["pieces"] if p["name"] == "big")


def test_a_picture_too_large_to_open_is_refused_and_the_others_are_cut(folder, monkeypatch):
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1500)  # over twice that is refused
    Image.new("RGB", (32, 32), GREEN).save(folder / "pictures" / "small.png")
    done = _cut(folder, {"name": "guest"}, {"name": "small", "cut": False})
    assert "too large" in done["pieces"][0]["error"] and done["written"] == 1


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


def test_the_steps_of_an_earlier_cut_go_and_nothing_else_does(folder):
    first = read_list(_list(folder, {"name": "guest", "trim": True}))
    cut_list(first, steps=folder / "steps")
    (folder / "steps" / "guest" / "1-mine.png").write_bytes(b"mine")
    second = read_list(_list(folder, {"name": "guest", "inside": False}))
    cut_list(second, steps=folder / "steps", overwrite=True)
    kept = sorted(path.name for path in (folder / "steps" / "guest").iterdir())
    assert kept == ["1-cut.png", "1-mine.png", "2-edge.png"]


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
        ({"name": "guest", "cut": False, "shadows": ["#005a00"]}, "not cut, so shadows would"),
        ({"name": "guest", "cut": False, "edge": {"tolerance": 9}}, "not cut, so edge would do"),
        (
            {"name": "guest", "inside": False, "edge": False, "speck_size": 9},
            "none of them is on",
        ),
        (
            {"name": "guest", "cut": {"color": "#00e600", "sample_from": "top"}},
            "sample_from is where the colour is read",
        ),
        ({"name": "guest", "cut": {"method": "pixel", "halo_width": 3}}, "halo_width is the halo"),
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


def test_a_setting_told_wrongly_for_all_is_refused_as_the_lists_own(folder):
    """Also where no piece takes it: every one here is left uncut."""
    whole = {"name": "guest", "cut": False}
    with pytest.raises(ListError, match=r"the list: cut has no tolerence"):
        read_list(_list(folder, whole, cut={"tolerence": 3}))
    with pytest.raises(ListError, match=r"the list: edge: tolerance must be 0 to 255"):
        read_list(_list(folder, whole, edge={"tolerance": 300}))


def test_a_key_told_twice_is_refused(folder):
    file = folder / "list.json"
    file.write_text('{"output": "art", "pieces": [{"name": "a", "size": 3, "size": 4}]}', "utf-8")
    with pytest.raises(ListError, match='"size" twice'):
        read_list(file)


def test_a_piece_that_reads_its_colour_does_not_take_the_one_named_for_all(folder):
    listed = read_list(
        _list(
            folder,
            {"name": "guest", "cut": {"sample_from": "top"}},
            {"name": "80ad"},
            cut={"color": "#ff00ff"},
        )
    )
    assert [piece.cut.color for piece in listed.pieces] == [None, (255, 0, 255)]


def test_two_pieces_of_one_file_and_one_over_its_picture_are_refused(folder):
    with pytest.raises(ListError, match="both be written"):
        read_list(_list(folder, {"name": "guest"}, {"name": "Guest", "picture": "80ad.png"}))
    with pytest.raises(ListError, match="written over a picture of the list"):
        read_list(_list(folder, {"name": "guest"}, output="pictures"))


@pytest.mark.parametrize(
    "told",
    [
        {"pictures": "//host.invalid/share"},
        {"output": "\\\\host.invalid\\out"},
        {"pieces": [{"name": "guest"}, {"name": "far", "picture": "/\\host.invalid/a.png"}]},
    ],
)
def test_a_list_may_name_another_computer_only_when_it_is_a_persons_own(folder, told):
    listed = _list(folder, **{"pieces": [{"name": "guest"}], **told})
    with pytest.raises(ListError, match="is on another computer"):
        read_list(listed, this_computer=True)
    assert read_list(listed).pieces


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
    assert "cut #00e600, trimmed" in done.stderr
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


def test_the_command_says_which_were_left_and_quiet_still_names_what_is_not_there(folder):
    names = [{"name": f"p{n}", "picture": "guest.png"} for n in range(3)]
    late = _command(_list(folder, *names), "--minutes", "0.0000001", "-q")
    assert late.returncode == 1 and "3 pieces left when the time was up: p0, p1, p2" in late.stderr
    gone = _command(_list(folder, {"name": "gone"}), "-q")
    assert gone.returncode == 1 and "error: gone: " in gone.stderr
    assert "is not there" in gone.stderr


def test_a_name_the_console_has_no_letters_for_is_answered(folder):
    listed = _list(folder, {"name": "žlutý kůň", "picture": "guest.png"})
    done = subprocess.run(
        [sys.executable, "-m", "sprite_workbench.cut_list_cli", str(listed), "--json"],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "ascii:strict"},
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["pieces"][0]["name"] == "žlutý kůň"


def test_a_dry_run_says_what_it_would_write_over(folder):
    listed = _list(folder, {"name": "guest"}, {"name": "80ad"})
    assert _command(listed, "--only", "guest").returncode == 0
    assert "1 piece there already in" in _command(listed, "--dry-run").stderr


@pytest.mark.skipif(sys.platform != "linux", reason="reads the running programs from /proc")
def test_the_workers_end_with_the_command_that_began_them(folder):
    image = _noisy((3000, 2200))
    ImageDraw.Draw(image).rectangle((900, 700, 2100, 1700), fill=COAT)
    image.save(folder / "pictures" / "large.png")
    pieces = [{"name": f"p{n}", "picture": "large.png"} for n in range(12)]
    listed = _list(folder, *pieces)
    running = subprocess.Popen(
        [sys.executable, "-m", "sprite_workbench.cut_list_cli", str(listed)],
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )

    def alive() -> list[str]:
        """The programs of the command's own group, those only waiting to be counted off aside."""
        found = []
        for stat in Path("/proc").glob("[0-9]*/stat"):
            try:
                state, _, group = stat.read_text().rpartition(")")[2].split()[:3]
            except (OSError, ValueError):
                continue
            if int(group) == running.pid and state != "Z":
                found.append(stat.parent.name)
        return found

    def until(is_so) -> bool:
        end = time.monotonic() + 20
        while time.monotonic() < end and not is_so():
            time.sleep(0.1)
        return is_so()

    try:
        assert until(lambda: len(alive()) > 2), "no worker was begun"
        running.kill()
        running.wait()
        assert until(lambda: not alive()), "workers were left behind"
    finally:
        if alive():
            os.killpg(running.pid, signal.SIGKILL)
