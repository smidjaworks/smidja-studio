"""A level as plain JSON: the neutral model itself, valid against its own schema."""

import json
from pathlib import Path

import jsonschema
from referencing import Registry, Resource

from export_json import ADAPTER, SCHEMA, level_file, render_level
from export_model import KINDS, schema_text

GOLDEN = Path(__file__).parent / "golden"


def _level() -> dict:
    return json.loads((GOLDEN / "level.json").read_text(encoding="utf-8"))


def test_the_file_is_the_level_and_names_its_schema():
    written = render_level(_level())
    assert (
        written.primary == "levels/moss_cave/moss_cave.level.json" == level_file("levels/moss_cave")
    )
    data = json.loads(written.files[written.primary])
    assert data.pop("$schema") == SCHEMA
    assert data == _level()


def test_the_file_is_valid_against_the_schema_it_names():
    schemas = [json.loads(schema_text(kind)) for kind in KINDS]
    registry = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas)
    level_schema = next(s for s in schemas if s["$id"] == SCHEMA)
    written = render_level(_level())
    jsonschema.Draft202012Validator(level_schema, registry=registry).validate(
        json.loads(written.files[written.primary])
    )


def test_the_adapter_takes_any_folder_and_names_files_by_their_path():
    assert ADAPTER.recognises is None and not ADAPTER.writes("sheet")
    assert ADAPTER.level.reference("levels/a/a.level.json") == "levels/a/a.level.json"
