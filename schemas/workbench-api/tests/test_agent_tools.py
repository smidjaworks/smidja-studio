"""The agent tools: each listed one is described in full, and asset-workbench's agent_tools.json
says what the schema says (scripts/agent_tools.py writes it)."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

PROJECT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT / "scripts" / "agent_tools.py"


def _script():
    spec = importlib.util.spec_from_file_location("agent_tools_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


agent_tools = _script()


def _refs(node) -> list[str]:
    if isinstance(node, dict):
        found = [node["$ref"]] if "$ref" in node else []
        return found + [r for v in node.values() for r in _refs(v)]
    if isinstance(node, list):
        return [r for v in node for r in _refs(v)]
    return []


def test_every_listed_tool_has_an_input_an_answer_and_its_words():
    listed = yaml.safe_load((agent_tools.LISTED / "tools.yaml").read_text(encoding="utf-8"))
    components = yaml.safe_load(agent_tools.COMPONENTS.read_text(encoding="utf-8"))
    listed += yaml.safe_load((agent_tools.LISTED / "relay.yaml").read_text(encoding="utf-8"))
    names = [tool["name"] for tool in listed]
    assert len(names) == len(set(names))
    for tool in listed:
        assert tool["input"] in components, tool["name"]
        assert tool["output"] in components, tool["name"]
    described = {p.stem for p in agent_tools.LISTED.glob("*.md")}
    assert described == set(names), "a description with no tool, or a tool with none"


def test_each_tool_is_a_whole_schema_with_nothing_to_resolve():
    for tool in agent_tools.tools():
        assert tool["description"], tool["name"]
        for key in ("inputSchema", "outputSchema"):
            assert _refs(tool[key]) == [], (tool["name"], key)
            Draft202012Validator.check_schema(tool[key])
        assert tool["inputSchema"]["type"] == "object", tool["name"]


def _names(sentence: str) -> set[str]:
    return set(re.findall(r"\{(\w+)\}", sentence))


def test_what_a_call_says_names_only_its_arguments_and_its_fills():
    for tool in agent_tools.tools():
        args = set(tool["inputSchema"]["properties"])
        said = tool["says"]
        fills = said["fills"]
        assert "when" not in said["lines"][-1], (tool["name"], "the last line is said always")
        for line in said["lines"]:
            assert line.get("when", next(iter(args), None)) in args | {None}, tool["name"]
            asked = _names(line["say"]) | _names(line.get("one", ""))
            assert asked <= args | set(fills), (tool["name"], line["say"])
            assert ("one" in line) == ("n" in asked), (tool["name"], "a count is {n}, with `one`")
        for name, fill in fills.items():
            assert fill["arg"] in args, (tool["name"], name)
            assert fill["as"] in {"title", "name", "names", "count"}, (tool["name"], name)
        assert _names(said.get("detail", "")) <= args, tool["name"]


def test_a_tool_that_only_reads_says_so():
    reads = {t["name"] for t in agent_tools.tools() if t["annotations"]["readOnlyHint"]}
    assert reads == {
        "list_boards",
        "read_board",
        "list_pictures",
        "list_characters",
        "list_tags",
        "find_tagged",
        "view_picture",
        "read_palette",
        "web_search",
        "web_read",
        "list_recipes",
        "list_runs",
        "list_renders",
        "list_frame_sets",
        "list_pipelines",
        "view_frames",
        "files_colour_groups",
        "read_catalog",
        "list_saved",
        "read_colour_groups",
        "list_lines",
        "list_sounds",
    }


def test_the_relays_own_tools_are_whole_and_apart_from_the_workbenchs():
    own = {tool["name"]: tool for tool in agent_tools.relay()}
    assert set(own) == {"list_games", "choose_game"}
    assert set(own).isdisjoint(tool["name"] for tool in agent_tools.tools())
    for name, tool in own.items():
        assert _refs(tool) == [], name
        Draft202012Validator.check_schema(tool["inputSchema"])
        hints = tool["annotations"]
        assert (hints["readOnlyHint"], hints["destructiveHint"]) == (name == "list_games", False)
    assert set(json.loads(agent_tools.text())) == {"tools", "relay"}


def test_a_ref_keeps_the_words_and_limits_laid_over_it():
    tools = {t["name"]: t for t in agent_tools.tools()}
    colours = tools["add_swatch"]["inputSchema"]["properties"]["colours"]
    assert colours["minItems"] == 1
    assert colours["description"].startswith("The colours")
    assert colours["items"]["pattern"]  # from board.yaml's BoardItem


def test_a_character_is_named_by_its_full_name_too():
    # A variation's full name is two names of up to 64 and a ` · `.
    tools = {t["name"]: t["inputSchema"]["properties"] for t in agent_tools.tools()}
    naming = [(name, "character") for name in tools if "character" in tools[name]]
    naming += [("relate_characters", "from"), ("relate_characters", "to")]
    assert len(naming) >= 8
    for tool, arg in naming:
        assert tools[tool][arg]["maxLength"] == 200, (tool, arg)


@pytest.mark.skipif(not agent_tools.OUT.parent.is_dir(), reason="asset-workbench not in ../../apps")
def test_asset_workbench_has_the_tools_as_the_schema_says():
    kept = agent_tools.OUT.read_text(encoding="utf-8") if agent_tools.OUT.is_file() else ""
    assert kept == agent_tools.text(), (
        "agent_tools.json is stale: run `uv run python scripts/agent_tools.py` in schemas/workbench-api"
    )
    assert json.loads(kept)["tools"][0]["name"] == "list_boards"


def test_mcp_hints_say_what_may_be_undone_and_what_reaches_the_web():
    tools = {t["name"]: t["annotations"] for t in agent_tools.tools()}
    # A command on files may write over what is there (`force`); the one that only reads may not.
    on_files = {n for n in tools if n.startswith("files_")} - {"files_colour_groups"}
    assert {n for n, a in tools.items() if a["destructiveHint"]} == on_files | {
        "remove",
        "stop_render",
        "take_back",
        "export_game",
        "edit_picture",
        "tidy_tags",
        "unassign_animation",
        "write_lines",
        "write_sounds",
    }
    assert {n for n, a in tools.items() if a["openWorldHint"]} == {
        "web_search",
        "web_read",
        "add_web_picture",
    }
    assert all(a["idempotentHint"] == a["readOnlyHint"] for a in tools.values())
    assert tools["list_boards"]["title"] == "List boards"


@pytest.mark.parametrize(
    "bad", [{"reads": "yes"}, {"chat_only": 1}, {"chatonly": True}, {"mcp_only": 1}]
)
def test_a_flag_that_is_not_true_or_false_or_not_a_flag_is_refused(bad):
    tool = {"name": "x", "groups": ["board"], "input": "i", "output": "o", "says": [], **bad}
    with pytest.raises(ValueError):
        agent_tools.checked(tool)


def test_a_terminal_is_told_which_arguments_are_files_and_which_answers_are_pictures():
    tools = {t["name"]: t for t in agent_tools.tools()}
    assert {n for n, t in tools.items() if t.get("picture")} == {
        "view_picture",
        "view_frames",
        "add_web_picture",
    }
    assert tools["add_picture"]["paths"] == ["file"] and tools["import_files"]["paths"] == ["files"]
    # A command on files reads a path and most write one; no argument that says it is one is left out.
    for name, tool in tools.items():
        taken = tool["inputSchema"].get("properties", {})
        whole = {arg for arg, said in taken.items() if "whole path" in said.get("description", "")}
        assert whole <= set(tool.get("paths", [])), name
        if name.startswith("files_"):
            assert whole and "input" in whole, name


def test_a_path_that_is_no_text_the_tool_takes_is_refused():
    components = {"I": {"type": "object", "properties": {"count": {"type": "integer"}}}}
    for name in ("count", "file"):
        with pytest.raises(ValueError, match="paths names"):
            agent_tools.paths({"name": "x", "input": "I", "paths": [name]}, components)


def test_every_tool_is_in_the_groups_an_mcp_client_picks_from():
    groups = {t["name"]: t["groups"] for t in agent_tools.tools()}
    board = {n for n, g in groups.items() if "board" in g}
    assert len(board) == 19 and {"list_pictures", "list_characters"} <= board
    assert {n for n, g in groups.items() if g == ["web"]} == {
        "web_search",
        "web_read",
        "add_web_picture",
    }
    # What a group's tools name their ids from is in the group too.
    assert {"list_boards", "read_board", "list_pictures"} <= {
        n for n, g in groups.items() if "recipes" in g
    }
    # `tag` takes a library entry by list_pictures' `library_id`, a character by list_characters'.
    assert {"list_pictures", "list_characters"} <= {n for n, g in groups.items() if "tags" in g}
    # queue_render takes a render or a library entry by list_pictures' ids; list_runs reads what
    # run_recipe started. What those ids name is looked at in the group that lists them.
    assert {n for n, g in groups.items() if "renders" in g} == {
        "list_pictures",
        "list_renders",
        "queue_render",
        "list_pipelines",
        "generate",
        "stop_render",
        "keep_pictures",
        "retry_render",
        "view_picture",
        "read_palette",
    }
    # A voice goes to a character (edit_character), and is made by a job of the render line.
    assert {n for n, g in groups.items() if "voices" in g} == {
        "list_characters",
        "list_renders",
        "edit_character",
        "design_voice",
        "list_lines",
        "write_lines",
        "record_lines",
        "list_sounds",
        "write_sounds",
        "make_sounds",
        "pick_takes",
    }
    assert {"view_picture", "read_palette"} <= {n for n, g in groups.items() if "tags" in g}
    assert "list_runs" in {n for n, g in groups.items() if "recipes" in g}
    # make_frame_set takes a clip's or a picture's render id, assign_animation a character.
    sprites = {n for n, g in groups.items() if "sprites" in g}
    assert {"list_pictures", "list_characters", "make_frame_set", "make_sheet"} <= sprites
    assert {"assign_animation", "unassign_animation"} <= sprites & {
        n for n, g in groups.items() if "catalog" in g
    }


def test_a_shared_piece_keeps_the_words_laid_over_it_and_leaves_the_api_s_out():
    tools = {t["name"]: t["inputSchema"]["properties"] for t in agent_tools.tools()}
    assert tools["add_note"]["group"]["description"].endswith("(read_board names them).")
    assert tools["add_swatch"]["group"]["description"] == "The id of a group to put it in."
    assert tools["add_swatch"]["near"]["description"].startswith("The id of a thing")
    assert tools["tag"]["add"]["items"] == {"type": "string", "minLength": 1, "maxLength": 24}
    kind = tools["list_pictures"]["kind"]
    assert kind["enum"] == ["still", "clip", "track", "sheet", "animation"]
    assert "before kinds existed" not in kind["description"]
    assert tools["create_character"]["role"]["description"].startswith("What it is in the game")


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"groups": []},
        {"groups": ["boards"]},
        {"groups": ["web"]},
        {"groups": ["board"], "chat_only": True},
        {"groups": ["web"], "chat_only": True, "mcp_only": True},
    ],
)
def test_groups_left_out_unknown_or_against_chat_only_are_refused(bad):
    tool = {"name": "x", "input": "i", "output": "o", "says": [], **bad}
    with pytest.raises(ValueError):
        agent_tools.checked(tool)
