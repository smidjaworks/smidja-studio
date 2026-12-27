"""A project's types: byte for byte (``tests/golden/dungeons.tiled-project``; a change on purpose
rewrites it), and laid into a project a person has already."""

import json
from pathlib import Path

import pytest

from export_tiled import ClassType, EnumType, Merged, Value, project_text

GOLDEN = Path(__file__).parent / "golden" / "dungeons.tiled-project"
SIDES = EnumType("rope_side", ("left", "straight", "right"))
WOLF = ClassType("wolf", {"left": Value("int", 300), "speed": Value("float", 3.0)}, "#6FB8FF")
ROPE = ClassType("rope", {"side": Value("string", "right", "rope_side")})


def _types(text: str) -> dict[str, dict]:
    return {row["name"]: row for row in json.loads(text)["propertyTypes"]}


def test_a_new_project_is_as_it_was():
    made = project_text([SIDES], [WOLF, ROPE])
    assert (made.text.encode("utf-8"), made.replaced) == (GOLDEN.read_bytes(), ())


def test_a_class_goes_on_what_is_laid_in_a_map_and_a_field_names_its_enum():
    types = _types(project_text([SIDES], [WOLF, ROPE]).text)
    assert types["wolf"]["useAs"] == ["map", "layer", "object", "tile"]
    assert types["wolf"]["color"] == "#ff6fb8ff"
    [side] = types["rope"]["members"]
    assert (side["type"], side["propertyType"], side["value"]) == ("string", "rope_side", "right")


def test_only_the_types_it_is_given_change_in_a_project_and_they_keep_their_ids():
    project = {
        "folders": ["maps"],
        "commands": [{"name": "Run"}],
        "later": {"tiled": 2},
        "propertyTypes": [
            {"id": 7, "name": "wolf", "type": "class", "members": []},
            {"id": 3, "name": "mine", "type": "enum", "values": ["a"]},
        ],
    }
    text = project_text([SIDES], [WOLF], json.dumps(project)).text
    told, types = json.loads(text), _types(text)
    assert {key: told[key] for key in ("folders", "commands", "later")} == {
        "folders": ["maps"],
        "commands": [{"name": "Run"}],
        "later": {"tiled": 2},
    }
    assert list(types) == ["wolf", "mine", "rope_side"]
    assert [row["id"] for row in types.values()] == [7, 3, 8]
    assert types["mine"] == project["propertyTypes"][1]
    assert len(types["wolf"]["members"]) == 2
    assert project_text([SIDES], [WOLF], text) == Merged(text)


def _changed(change) -> str:
    """The project after ``change`` in Tiled, which writes a number and a colour in its own way."""
    told = json.loads(project_text([SIDES], [WOLF, ROPE]).text)
    types = {row["name"]: row for row in told["propertyTypes"]}
    types["wolf"]["members"][1]["value"] = 3
    change(types)
    return json.dumps(told)


def test_what_the_list_says_nothing_of_stays_in_a_type():
    def change(types):
        types["wolf"].update(useAs=["object"], drawFill=False, later=1)
        types["rope"].update(color="#ff123456")

    text = project_text([SIDES], [WOLF, ROPE], _changed(change))
    types = _types(text.text)
    assert (types["wolf"]["useAs"], types["wolf"]["drawFill"]) == (["object"], False)
    assert (types["wolf"]["later"], types["rope"]["color"]) == (1, "#ff123456")
    assert text.replaced == ()
    [side] = types["rope"]["members"]
    text = project_text([], [ClassType("rope", color="#654321")], text.text)
    assert _types(text.text)["rope"]["members"] == [side]
    assert text.replaced == ('rope: color was "#ff123456"',)


def test_what_the_list_replaces_in_a_type_is_named():
    def change(types):
        types["wolf"]["color"] = "#ff000000"
        types["wolf"]["members"][0]["value"] = 40
        types["wolf"]["members"].append({"name": "rage", "type": "int", "value": 1})
        types["rope_side"]["values"].append("up")
        types["rope_side"]["valuesAsFlags"] = True

    made = project_text([SIDES], [WOLF, ROPE], _changed(change))
    assert made.replaced == (
        'rope_side: the value "up"',
        "rope_side: valuesAsFlags was true",
        'wolf: color was "#ff000000"',
        'wolf: the field "rage"',
        "wolf: left was 40",
    )
    assert _types(made.text)["wolf"]["members"][0]["value"] == 300
    turned = project_text([EnumType("wolf", ("a",))], [], made.text)
    assert turned.replaced == ('wolf: type was "class"',)
    assert "members" not in _types(turned.text)["wolf"]


def test_a_type_without_an_id_gets_one_nothing_has():
    project = {"propertyTypes": [{"name": "wolf"}, {"id": 4, "name": "mine"}]}
    types = _types(project_text([], [WOLF], json.dumps(project)).text)
    assert types["wolf"]["id"] == 5


@pytest.mark.parametrize("text", ["", "[]", '{"propertyTypes": {}}', '{"propertyTypes": [1]}'])
def test_a_project_that_is_none_is_refused(text):
    with pytest.raises(ValueError):
        project_text([], [WOLF], text)
