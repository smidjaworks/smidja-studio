"""The command-line tools an agent runs on files and folders (``board_tools/commands.py``, the
group ``files``): every argument a flag its command has, and the commands run for no game."""

from __future__ import annotations

import http.client
import importlib
import json
import subprocess
import sys
import time
import urllib.parse
from dataclasses import replace

import pytest
from conftest import get_json, post_json, refused, until
from PIL import Image, ImageDraw

from asset_workbench import platforms
from asset_workbench.agent_tools import Caller, described
from asset_workbench.features.core.board_tools import AGENT, LEAVING, TOOLS, commands
from asset_workbench.web.leaving import Leaving

FILES = {tool["name"]: tool for tool in described() if "files" in tool["groups"]}
GREEN = (0, 200, 0)


def _parser(name):
    module = commands.COMMANDS[name][1]
    if "." not in module:
        module += ".cli"
    return importlib.import_module(module).build_parser()


def _flags(name):
    return {option: action for action in _parser(name)._actions for option in action.option_strings}


@pytest.fixture
def frames(tmp_path):
    """Three frames of a purple block walking over a green background."""
    folder = tmp_path / "my frames"
    folder.mkdir()
    for i in range(3):
        frame = Image.new("RGB", (32, 32), GREEN)
        ImageDraw.Draw(frame).rectangle((8 + i, 6, 18 + i, 28), fill=(120, 40, 160))
        frame.save(folder / f"f{i}.png")
    return folder


def _run(base, name, args):
    status, answer = post_json(base, f"/files/{name}", args)
    assert status == 200, answer
    return answer["result"]


def test_every_tool_of_the_group_has_its_command_and_is_an_agents_alone():
    assert set(FILES) == set(commands.COMMANDS)
    assert all(tool.get("mcpOnly") for tool in FILES.values())


@pytest.mark.parametrize("name", sorted(commands.COMMANDS))
def test_every_argument_is_a_flag_of_the_command_with_the_choices_it_takes(name):
    flags = _flags(name)
    for arg, schema in FILES[name]["inputSchema"]["properties"].items():
        if arg == "input":
            continue
        if arg in commands.POSITIONAL.get(name, ()):
            # A word after the input, one that may be left out.
            assert any(a.dest == arg and a.nargs == "?" for a in _parser(name)._actions), arg
            continue
        action = flags["--" + arg.replace("_", "-")]
        assert (schema["type"] == "boolean") == (action.nargs == 0), arg  # a switch takes no value
        offered = schema.get("enum") or schema.get("items", {}).get("enum")
        if offered and action.choices:
            assert set(offered) <= set(action.choices), arg


def test_arguments_become_flags_no_value_is_read_as_one(tmp_path):
    said = commands.flags_of(
        {
            "input": "C:/in",
            "animation": "--force",
            "trim": True,
            "square": False,
            "keep": [4, 9],
            "export": ["godot", "unity"],
            "pixel_snap": 0,
            "look": {"groups": {}},
        },
        tmp_path,
    )
    assert said == [
        "--animation=--force",
        "--trim",
        "--keep=4,9",
        "--export=godot",
        "--export=unity",
        "--pixel-snap",
        f"--look={tmp_path / 'look.json'}",
    ]
    assert json.loads((tmp_path / "look.json").read_text(encoding="utf-8")) == {"groups": {}}


def test_frames_become_a_sheet_with_no_game_named(workbench, frames, tmp_path):
    cut, sized = tmp_path / "cut", tmp_path / "sized"
    done = _run(
        workbench.base, "files_remove_background", {"input": str(frames), "output": str(cut)}
    )
    assert done["written"]
    assert done["output"] == str(cut)
    assert done["command"].startswith("remove-background ")
    assert "3 images" in done["said"]
    assert Image.open(cut / "f0.png").getpixel((0, 0))[3] == 0

    measured = _run(workbench.base, "files_size_frames", {"input": str(cut)})
    assert not measured["written"]
    _run(
        workbench.base,
        "files_size_frames",
        {"input": str(cut), "output": str(sized), "normalise": True},
    )
    sheet = tmp_path / "sheet.png"
    _run(
        workbench.base,
        "files_pack_sprites",
        {"input": str(sized), "output": str(sheet), "columns": 3, "export": ["godot"]},
    )
    assert sheet.is_file()
    assert sheet.with_suffix(".tres").is_file()
    gif = tmp_path / "walk.gif"
    _run(workbench.base, "files_build_animation", {"input": str(sized), "output": str(gif)})
    assert Image.open(gif).n_frames == 3


def test_the_frames_kept_are_counted_from_one(workbench, tmp_path):
    cut, sized = tmp_path / "cut", tmp_path / "sized"
    cut.mkdir()
    for i in range(6):
        frame = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        top = 16 if i == 4 else 8  # f4, the fifth, is short
        ImageDraw.Draw(frame).rectangle((10, top, 20, 30), fill=(120, 40, 160, 255))
        frame.save(cut / f"f{i}.png")

    args = {"input": str(cut), "output": str(sized), "normalise": True}
    _run(workbench.base, "files_size_frames", {**args, "keep": [5]})
    kept = json.loads((sized / "manifest.json").read_text(encoding="utf-8"))
    assert [entry["scale"] for entry in kept["files"]] == [None] * 6

    _run(workbench.base, "files_size_frames", {**args, "keep": [4], "force": True})
    other = json.loads((sized / "manifest.json").read_text(encoding="utf-8"))
    assert [i for i, entry in enumerate(other["files"]) if entry["scale"] is not None] == [4]

    for numbers in ({"keep": [0]}, {"rescale": [0]}, {"reference": 0}):
        status, refused = post_json(
            workbench.base, "/files/files_size_frames", {**args, **numbers, "force": True}
        )
        assert status == 400
        assert refused["code"] == "agent.bad_args"


def test_frames_are_put_in_order_and_each_cut_at_its_own_place(workbench, frames, tmp_path):
    order, cut, placed = tmp_path / "order", tmp_path / "cut", tmp_path / "placed"
    done = _run(
        workbench.base,
        "files_sequence_frames",
        {"input": str(frames), "output": str(order), "frames": "2,0 2"},
    )
    assert "3 frames of 3, 2 different ones: 2, 0, 2" in done["said"]
    assert (order / "002_f2.png").read_bytes() == (frames / "f2.png").read_bytes()

    done = _run(
        workbench.base,
        "files_remove_background",
        {"input": str(order), "output": str(cut), "color": "#00c800", "method": "pixel"},
    )
    assert "#00c800" in done["command"] and "--color" not in done["command"]
    _run(
        workbench.base,
        "files_place_frames",
        {"input": str(cut), "output": str(placed), "size": "20x40", "at": ["9,-4", "7,-4", "9,-4"]},
    )
    boxes = [Image.open(path).getbbox() for path in sorted(placed.glob("*.png"))]
    assert boxes == [(1, 10, 12, 33)] * 3


def test_pictures_are_laid_on_a_floor_and_pulled_to_corners_below_nought(
    workbench, frames, tmp_path
):
    floor, pulled = tmp_path / "floor", tmp_path / "pulled"
    laid = {"input": str(frames), "output": str(floor), "floor": "2x1.5", "tile": "64x32"}
    done = _run(workbench.base, "files_warp_frames", laid)
    assert done["command"].startswith("warp-frames ")
    assert "3 pictures laid on the floor over 2x1.5 tiles: 112x56" in done["said"]
    assert {Image.open(path).size for path in floor.glob("*.png")} == {(112, 56)}

    corners = ["-9,-4", "20,0", "20,30", "-9,44"]
    asked = {"input": str(frames), "output": str(pulled), "corners": corners}
    done = _run(workbench.base, "files_warp_frames", asked)
    assert "from -9,-4 on: 29x48" in done["said"]


def _list_file(folder, *pieces, **settings):
    file = folder / "list.json"
    told = {"pictures": "my frames", "output": "art", "pieces": list(pieces), **settings}
    file.write_text(json.dumps(told), encoding="utf-8")
    return file


def test_a_list_of_pictures_is_cut_in_one_call_and_a_piece_that_fails_is_named(
    workbench, frames, tmp_path
):
    listed = _list_file(tmp_path, {"name": "f0", "size": "x46"}, {"name": "gone"}, trim=True)
    done = _run(workbench.base, "files_cut_list", {"input": str(listed)})
    assert done["command"].startswith("cut-list ")
    assert (done["written"], done["refused"], done["left"]) == (True, ["gone"], [])
    assert done["output"] == str(tmp_path / "art")
    whole, gone = done["pieces"]
    assert (whole["color"], whole["size"]) == ("#00c800", [22, 46])
    assert "is not there" in gone["error"]
    assert "1 of 2 pieces written" in done["said"]
    assert Image.open(tmp_path / "art" / "f0.png").size == (22, 46)

    status, refused = post_json(
        workbench.base, "/files/files_cut_list", {"input": str(listed), "only": ["f0"]}
    )
    assert (status, refused["code"]) == (400, "agent.command_refused")
    assert "would be written over" in refused["message"]
    again = {"input": str(listed), "only": ["f0"], "force": True}
    again["keep_steps"] = str(tmp_path / "steps")
    assert _run(workbench.base, "files_cut_list", again)["refused"] == []
    assert (tmp_path / "steps" / "f0" / "1-cut.png").is_file()


def test_a_list_told_wrongly_is_refused_in_words(workbench, frames, tmp_path):
    listed = _list_file(tmp_path, {"name": "f0", "cut": {"tolerence": 4}})
    status, refused = post_json(workbench.base, "/files/files_cut_list", {"input": str(listed)})
    assert (status, refused["code"]) == (400, "agent.command_refused")
    assert "has no tolerence" in refused["message"]


def test_a_list_naming_another_computer_is_refused(workbench, frames, tmp_path):
    listed = _list_file(tmp_path, {"name": "f0"}, output="//host.invalid/art")
    status, refused = post_json(workbench.base, "/files/files_cut_list", {"input": str(listed)})
    assert (status, refused["code"]) == (400, "agent.command_refused")
    assert "is on another computer" in refused["message"]


def _tiled_list(folder, *pictures):
    file = folder / "tiled.json"
    told = {"tilesets": [{"name": "things", "pictures": list(pictures)}], "project": "cave"}
    file.write_text(json.dumps(told), encoding="utf-8")
    return file


def test_a_list_for_tiled_is_written_beside_it_and_its_ids_hold(workbench, frames, tmp_path):
    first, second = {"picture": "my frames/f0.png"}, {"picture": "my frames/f1.png"}
    asked = {"input": str(_tiled_list(tmp_path, first))}
    done = _run(workbench.base, "files_tiled_set", asked)
    assert done["command"].startswith("tiled-set ")
    assert (done["written"], done["output"]) == (True, str(tmp_path))
    assert (done["files"], done["project"]) == (
        ["things.tsj", "cave.tiled-project"],
        "cave.tiled-project",
    )
    status, refused = post_json(workbench.base, "/files/files_tiled_set", asked)
    assert (status, refused["code"]) == (400, "agent.command_refused")
    assert "pass --force" in refused["message"]

    _tiled_list(tmp_path, second, first)
    tried = _run(workbench.base, "files_tiled_set", {**asked, "dry_run": True})
    assert (tried["written"], tried["files"]) == (False, ["things.tsj"])
    done = _run(workbench.base, "files_tiled_set", {**asked, "force": True})
    [tileset] = done["tilesets"]
    assert (tileset["new"], tileset["taken_away"]) == (["my frames/f1.png"], [])
    assert (tileset["back"], tileset["replaced"], done["project_replaced"]) == ([], [], [])
    tiles = json.loads((tmp_path / "things.tsj").read_text(encoding="utf-8"))["tiles"]
    assert [(tile["id"], tile["image"][-6:]) for tile in tiles] == [(0, "f0.png"), (1, "f1.png")]


def test_a_list_for_tiled_naming_another_computer_is_refused(workbench, tmp_path):
    listed = _tiled_list(tmp_path, {"folder": "//host.invalid/art"})
    status, refused = post_json(workbench.base, "/files/files_tiled_set", {"input": str(listed)})
    assert (status, refused["code"]) == (400, "agent.command_refused")
    assert "is on another computer" in refused["message"]


def test_figures_are_lined_up_at_one_scale(workbench, frames, tmp_path):
    cut, out = tmp_path / "cut", tmp_path / "people.png"
    _run(workbench.base, "files_remove_background", {"input": str(frames), "output": str(cut)})
    asked = {"input": str(cut), "output": str(out), "layout": "one-scale", "against": "f1"}
    asked["heights"] = {"f2": {"tall": 125}}
    done = _run(workbench.base, "files_contact_sheet", asked)
    assert "at one scale beside f1.png" in done["said"]
    stood = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))["images"]
    assert [(one["file"], one["tall"]) for one in stood] == [
        ("f1.png", 100.0),
        ("f0.png", 100.0),
        ("f2.png", 125.0),
    ]


def test_a_dry_run_writes_nothing(workbench, frames, tmp_path):
    out = tmp_path / "palette.json"
    done = _run(
        workbench.base,
        "files_extract_palette",
        {"input": str(frames), "output": str(out), "dry_run": True},
    )
    assert not done["written"]
    assert "output" not in done
    assert not out.exists()


def test_the_groups_read_are_the_ones_a_look_recolours(workbench, frames, tmp_path):
    table = _run(workbench.base, "files_colour_groups", {"input": str(frames)})["table"]
    first = table["groups"][0]["id"]
    out = tmp_path / "blue"
    look = {"groups": {first: {"target": "#3d6fd1", "flat": True}}, "table": table}
    _run(
        workbench.base,
        "files_recolour_sprites",
        {"input": str(frames), "output": str(out), "look": look},
    )
    assert (out / "f0.png").read_bytes() != (frames / "f0.png").read_bytes()


def test_what_the_command_refuses_is_said_and_force_writes_over(workbench, frames, tmp_path):
    args = {"input": str(frames), "output": str(tmp_path / "sheet.png")}
    _run(workbench.base, "files_contact_sheet", args)
    status, refused = post_json(workbench.base, "/files/files_contact_sheet", args)
    assert status == 400
    assert refused["code"] == "agent.command_refused"
    assert "already exists" in refused["message"]
    _run(workbench.base, "files_contact_sheet", {**args, "force": True})


@pytest.mark.parametrize(
    "path", ["frames", "../frames", "//host/share", "\\\\host\\share", "--help"]
)
def test_a_path_is_whole_and_on_this_computer(workbench, path):
    status, refused = post_json(workbench.base, "/files/files_colour_groups", {"input": path})
    assert status == 400
    assert refused["code"] == "agent.bad_args"


def test_a_tool_of_a_game_is_not_reached_without_one(workbench):
    status, refused = post_json(workbench.base, "/files/list_boards", {})
    assert status == 400
    assert refused["code"] == "agent.no_part"


def test_a_call_for_no_game_is_kept_in_its_agents_session(workbench, frames):
    _run(workbench.base, "files_colour_groups", {"input": str(frames)})

    def projects():
        kept = get_json(workbench.base, "/agent/sessions.json?kind=mcp")["sessions"]
        return [session["project"] for session in kept]

    until(lambda: projects() == [""])  # the trail's writer keeps it a moment later


def test_a_command_past_its_time_is_said_so(monkeypatch, frames):
    class Slow(platforms.Processes):
        def run_unseen(self, command, **_):
            raise subprocess.TimeoutExpired(command, 1)

    slow = replace(platforms.current(), processes=Slow())
    monkeypatch.setattr(platforms, "current", lambda: slow)
    with pytest.raises(Exception, match="did not finish in 10 minutes"):
        TOOLS.call("files_colour_groups", {"input": str(frames)}, Caller("mcp-1", {AGENT: None}))


def test_a_long_report_keeps_its_ends():
    said = commands.shortened("\n".join(f"line {i}" for i in range(500)))
    assert said.startswith("line 0\n")
    assert said.endswith("line 499")
    assert "440 more lines" in said


def test_a_command_nobody_waits_for_any_more_is_stopped(frames, tmp_path, monkeypatch):
    asked: list[object] = []

    class Watching(platforms.Processes):
        def run_unseen(self, command, *, left, **_):
            asked.append(left())
            leaving.leave()
            asked.append(left())
            raise platforms.Stopped()

    leaving = Leaving()
    here = replace(platforms.current(), processes=Watching())
    monkeypatch.setattr(platforms, "current", lambda: here)
    caller = Caller("mcp-1", {AGENT: None, LEAVING: leaving})
    refused("agent.command_left", TOOLS.call, "files_colour_groups", {"input": str(frames)}, caller)
    assert asked == [False, True]


@pytest.mark.parametrize(
    ("ended", "code"),
    [
        (platforms.Stopped(), "agent.command_left_ids"),
        (subprocess.TimeoutExpired("tiled-set", 1), "agent.command_slow_ids"),
    ],
)
def test_nobody_is_told_to_delete_a_tileset_whose_ids_maps_use(tmp_path, monkeypatch, ended, code):
    class Ends(platforms.Processes):
        def run_unseen(self, command, **_):
            raise ended

    here = replace(platforms.current(), processes=Ends())
    monkeypatch.setattr(platforms, "current", lambda: here)
    asked, caller = {"input": str(tmp_path / "a.json")}, Caller("mcp-1", {AGENT: None})
    refused(code, TOOLS.call, "files_tiled_set", asked, caller)


def test_a_call_dropped_half_way_kills_its_command(workbench, frames, monkeypatch):
    """The whole way: the connection closed, the route sees it and the process is killed."""
    ended: list[str] = []
    real = platforms.current()

    class Sleeps(platforms.Processes):
        def run_unseen(self, command, *, cwd, env, timeout, left=platforms.waited_for):
            slow = [sys.executable, "-c", "import time; time.sleep(30)"]
            try:
                return real.processes.run_unseen(slow, cwd=cwd, env=env, timeout=timeout, left=left)
            except platforms.Stopped:
                ended.append("stopped")
                raise

    slow = replace(real, processes=Sleeps())
    monkeypatch.setattr(platforms, "current", lambda: slow)
    at = urllib.parse.urlsplit(workbench.base)
    dropped = http.client.HTTPConnection(at.hostname or "", at.port, timeout=10)
    body = json.dumps({"input": str(frames)})
    dropped.request(
        "POST", "/files/files_colour_groups", body, {"Content-Type": "application/json"}
    )
    time.sleep(1)
    assert ended == []
    dropped.close()
    until(lambda: ended == ["stopped"])
