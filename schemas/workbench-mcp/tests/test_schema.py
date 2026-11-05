"""The contract holds together: every tool listed has its schemas and its words, what it
references in workbench-api is there, the slice names operations the API has, and what a model is
handed is a valid JSON Schema that says yes and no as the API would."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
import yaml

PROJECT = Path(__file__).resolve().parents[1]
SCHEMA = PROJECT / "schema"
API = PROJECT.parent / "workbench-api" / "schema"


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def listed() -> list[dict]:
    return load(SCHEMA / "tools.yaml")


def test_every_tool_has_its_schemas_and_its_words():
    components = load(SCHEMA / "mcp.yaml")["components"]["schemas"]
    names = [tool["name"] for tool in listed()]
    assert len(names) == len(set(names))
    for tool in listed():
        assert tool["input"] in components, tool["name"]
        assert tool["output"] in components, tool["name"]
        words = SCHEMA / "descriptions" / f"{tool['name']}.md"
        assert words.is_file() and words.read_text(encoding="utf-8").strip(), tool["name"]
    described = {p.stem for p in (SCHEMA / "descriptions").glob("*.md")}
    assert described == set(names), "a description with no tool, or a tool with none"


def test_the_slice_names_operations_the_api_has():
    config = load(PROJECT / "redocly.yaml")
    wanted = config["apis"]["slice"]["decorators"]["filter-in"]["value"]
    served = set()
    for path in (API / "paths").glob("*.yaml"):
        for op in (load(path) or {}).values():
            if isinstance(op, dict) and "operationId" in op:
                served.add(op["operationId"])
    assert sorted(set(wanted) - served) == []


def test_the_slice_holds_those_operations_and_no_more(generated):
    slice_ = load(PROJECT / "build" / "slice.yaml")
    ops = {
        op["operationId"]
        for path in slice_["paths"].values()
        for op in path.values()
        if isinstance(op, dict) and "operationId" in op
    }
    wanted = load(PROJECT / "redocly.yaml")["apis"]["slice"]["decorators"]["filter-in"]["value"]
    assert ops == set(wanted)


def test_what_a_model_is_handed_stands_alone(generated):
    assert [tool["name"] for tool in generated] == [tool["name"] for tool in listed()]
    text = json.dumps(generated)
    assert "$ref" not in text, "a reference left unresolved"
    for tool in generated:
        jsonschema.Draft202012Validator.check_schema(tool["inputSchema"])
        jsonschema.Draft202012Validator.check_schema(tool["outputSchema"])
        assert tool["inputSchema"]["type"] == "object"
        assert tool["inputSchema"].get("additionalProperties") is False, tool["name"]


def test_the_limits_are_the_apis(generated):
    """add_note's text is the API's note text: the same length, so a change there reaches here."""
    board = load(API / "components" / "schemas" / "board.yaml")
    note = {t["name"]: t for t in generated}["add_note"]["inputSchema"]
    assert (
        note["properties"]["text"]["maxLength"]
        == board["BoardItem"]["properties"]["text"]["maxLength"]
    )
    assert (
        note["properties"]["near"]["pattern"] == board["BoardItem"]["properties"]["id"]["pattern"]
    )
    assert (
        note["properties"]["board"]["pattern"] == board["BoardRow"]["properties"]["id"]["pattern"]
    )


STROKE = {"pen": "pen", "colour": "#202020", "size": 4, "points": [0, 0, 10, 10]}


@pytest.mark.parametrize(
    ("tool", "args", "ok"),
    [
        ("add_note", {"text": "# Fox Girl"}, True),
        ("add_note", {"text": "x" * 20001}, False),
        ("add_note", {"text": "# x", "near": "not an id!"}, False),
        ("add_note", {"text": "# x", "colour": "red"}, False),
        ("add_swatch", {"colours": ["#c84b2c"], "names": ["coat"]}, True),
        ("add_swatch", {"colours": []}, False),
        ("add_swatch", {"colours": ["#C84B2C"]}, False),
        ("move_into_group", {"ids": []}, False),
        ("relate", {"from": "a", "to": "b", "label": "rivals"}, True),
        ("relate", {"from": "a", "to": "b"}, False),
        ("list_boards", {}, True),
        ("add_picture", {"file": "J:/art/lantern.png", "size": 320}, True),
        ("add_picture", {"library_id": "e7", "name": "hero"}, True),
        ("add_picture", {"name": "hero"}, False),
        ("add_picture", {"file": "a.png", "render_id": "r1"}, False),
        ("add_picture", {"upload": {"name": "a.png", "data": ""}}, False),
        ("add_drawing", {"strokes": [STROKE]}, True),
        ("add_drawing", {"strokes": []}, False),
        ("add_drawing", {"strokes": [{**STROKE, "pen": "brush"}]}, False),
        ("view_picture", {"id": "p1"}, True),
        ("view_picture", {"id": "p1", "size": 8}, False),
    ],
)
def test_a_call_is_judged_as_the_api_would(generated, tool, args, ok):
    schema = {t["name"]: t for t in generated}[tool]["inputSchema"]
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(args))
    assert (not errors) == ok, [e.message for e in errors]
