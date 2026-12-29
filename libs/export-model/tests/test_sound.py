import json

import jsonschema
import pytest

from export_model import SOUNDS_VERSION, schema_text


def _validator(kind: str) -> jsonschema.Draft202012Validator:
    schema = json.loads(schema_text(kind))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema)


def _sound(path: str, **more) -> dict:
    return {
        "id": path,
        "file": f"{path}.tres",
        "takes": [f"{path}_1.wav"],
        "loop": False,
        "gain_db": 0.0,
        **more,
    }


def _sounds() -> dict:
    jump = _sound("sounds/characters/fox/jump", frame=4, sheets=["fox/base/jump_left"])
    fire = _sound("sounds/characters/fox/fire/walk", frame=0, sheets=[])
    return {
        "version": SOUNDS_VERSION,
        "characters": {
            "fox": {
                "actions": {"jump": [jump]},
                "named": {"yelp": _sound("sounds/characters/fox/yelp")},
                "variations": {
                    "fire": {"actions": {"walk": [fire]}, "named": {}, "follows": ["jump"]}
                },
            }
        },
        "game": {"door_creak": _sound("sounds/game/door_creak", loop=True)},
    }


def test_a_sound_has_a_name_and_at_least_one_take():
    validator = _validator("sound")
    validator.validate({"name": "jump", "takes": ["res://sounds/jump_1.wav"], "loop": False})
    for wrong in ({"takes": []}, {"takes": ["a.wav", "a.wav"]}, {"name": ""}):
        with pytest.raises(jsonschema.ValidationError):
            validator.validate({"name": "jump", "takes": ["a.wav"], "loop": False, **wrong})


def test_the_list_of_a_game_s_sounds_holds_actions_names_and_variations():
    validator = _validator("sounds")
    validator.validate(_sounds())
    # Some engines have no file of their own for a sound.
    plain = _sounds()
    del plain["game"]["door_creak"]["file"]
    validator.validate(plain)


def _jump(sounds: dict) -> dict:
    return sounds["characters"]["fox"]["actions"]["jump"][0]


@pytest.mark.parametrize(
    "spoil",
    [
        lambda s: s.update(version=2),
        lambda s: _jump(s).update(frame=-1),
        lambda s: _jump(s).pop("sheets"),
        lambda s: _jump(s).update(takes=[]),
        lambda s: _jump(s).update(id="/sounds/jump"),
        lambda s: _jump(s).update(id="C:/sounds/jump"),
        lambda s: _jump(s).update(id="../jump"),
        lambda s: s["characters"]["fox"]["variations"]["fire"].pop("named"),
        lambda s: s["characters"].update({"Snow Fox": s["characters"]["fox"]}),
    ],
    ids=[
        "another version",
        "before the first frame",
        "no sheets",
        "no takes",
        "an absolute path",
        "a drive",
        "out of the folder",
        "half a variation",
        "a name no folder has",
    ],
)
def test_a_list_that_is_not_one_is_refused(spoil):
    sounds = _sounds()
    spoil(sounds)
    with pytest.raises(jsonschema.ValidationError):
        _validator("sounds").validate(sounds)
