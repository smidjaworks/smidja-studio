import json
from pathlib import Path

import jsonschema
import pytest
from referencing import Registry, Resource

from export_model import KINDS, played, schema_text, sheet_of, whole_sheet

FIXTURES = Path(__file__).parent / "fixtures"


def _validator(kind: str) -> jsonschema.Draft202012Validator:
    """``kind``'s schema, able to follow a $ref to another kind's (a level holds sheets)."""
    schemas = {k: json.loads(schema_text(k)) for k in KINDS}
    registry = Registry().with_resources(
        (s["$id"], Resource.from_contents(s)) for s in schemas.values()
    )
    jsonschema.Draft202012Validator.check_schema(schemas[kind])
    return jsonschema.Draft202012Validator(schemas[kind], registry=registry)


@pytest.fixture(scope="module")
def validator():
    return _validator("sheet")


def _atlas(name: str = "atlas.json") -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", ["atlas.json", "fox.json"])
def test_the_atlases_sprite_packer_writes_are_sheets(validator, name):
    validator.validate(_atlas(name))


@pytest.mark.parametrize(
    "spoil",
    [
        lambda a: a.pop("frames"),
        lambda a: a["sheet"].pop("file"),
        lambda a: a["frames"][0]["source"].pop("offset_x"),
        lambda a: a["animations"][0].update(loop=-1),
        lambda a: a["animations"][0].update(frames=[]),
        lambda a: a["animations"][0].update(durations=[0, 125, 125]),
    ],
    ids=["no frames", "no file", "no offset", "negative loop", "plays nothing", "zero ms"],
)
def test_a_sheet_that_is_not_one_is_refused(validator, spoil):
    atlas = _atlas()
    spoil(atlas)
    with pytest.raises(jsonschema.ValidationError):
        validator.validate(atlas)


def test_a_sheet_s_own_animations_play_unless_one_is_named():
    atlas = _atlas()
    assert played(atlas) == atlas["animations"]
    assert played(atlas, "walk", fps=10, loop=False) == [
        {"name": "walk", "frames": [0, 1, 2, 3, 4], "durations": [100] * 5, "loop": 1}
    ]


def test_a_sheet_without_animations_plays_whole_under_its_name():
    atlas = _atlas()
    del atlas["animations"]
    assert played(atlas)[0]["name"] == "fox"
    with pytest.raises(ValueError, match="fps"):
        played(atlas, fps=0)
    assert whole_sheet(2, "a", fps=8)["durations"] == [125, 125]


def test_a_level_holding_its_sheets_is_a_level():
    validator = _validator("level")
    level = _atlas("level.json")
    validator.validate(level)
    level["sheets"][0]["atlas"]["frames"][0].pop("source")
    with pytest.raises(jsonschema.ValidationError):
        validator.validate(level)


@pytest.mark.parametrize(
    "spoil",
    [
        lambda lv: lv.update(version=2),
        lambda lv: lv["layers"][0].update(picture="/abs/sky.png"),
        lambda lv: lv["tiles"][0].update(id="Ground Layer"),
        lambda lv: lv["sprites"][0].pop("pivot"),
    ],
    ids=["another version", "absolute path", "unsafe id", "no pivot"],
)
def test_a_level_that_is_not_one_is_refused(spoil):
    level = _atlas("level.json")
    spoil(level)
    with pytest.raises(jsonschema.ValidationError):
        _validator("level").validate(level)


def test_an_atlas_cut_to_the_model_names_its_picture_and_no_folder(validator):
    atlas = _atlas()
    atlas["source"] = {"dir": "D:/frames/walk", "count": 3}
    atlas["sets"] = [{"set": "walk", "folder": "D:/frames/walk"}]

    cut = sheet_of(atlas, "levels/cave/sprites/fox.png")

    validator.validate(cut)
    assert set(cut) == {"sheet", "frames", "animations"}
    assert cut["sheet"] == {**atlas["sheet"], "file": "fox.png"}
    assert cut["frames"] == atlas["frames"] and cut["animations"] == atlas["animations"]
    assert "someone" not in json.dumps(cut)
