"""The features (settings › features): which are on, turning them, and what is refused."""

from __future__ import annotations

import json

from conftest import get_json, post_json, until

from asset_workbench import settings
from asset_workbench.feature_registry import FEATURES

SWITCHABLE = {
    "catalog",
    "recipes",
    "levels",
    "story",
    "board-chat",
    "web-search",
    "comfy-cloud",
    "voices",
    "sound-effects",
}
# What starts off: the board chat's web search sends queries to Tavily, so it waits to be asked;
# Comfy Cloud was never tried against the real cloud; the voices need a voice server of their own,
# and the sound effects a model of its.
STARTS_OFF = {"web-search", "recipes", "comfy-cloud", "voices", "sound-effects"}


def rows(answer: dict) -> dict[str, dict]:
    return {row["id"]: row for row in answer["features"]}


def kept() -> dict:
    return json.loads(settings.default_path().read_text(encoding="utf-8")).get("features")


def test_every_feature_but_five_starts_on_and_only_nine_can_be_turned(bare_workbench):
    answer = get_json(bare_workbench.base, "/features.json")
    assert answer["version"]
    found = rows(answer)
    assert list(found) == FEATURES.ids()
    assert all(row["added_in"] == "1.0.0" for row in found.values())
    assert {id for id, row in found.items() if not (row["on"] and row["enabled"])} == STARTS_OFF
    assert {id for id, row in found.items() if not row["locked"]} == SWITCHABLE
    assert {id for id, row in found.items() if row["experimental"]} == {
        "recipes",
        "levels",
        "story",
        "board-chat",
        "web-search",
        "comfy-cloud",
        "voices",
        "sound-effects",
    }
    assert found["board-chat"]["kind"] == "part" and found["board-chat"]["parent"] == "board"
    assert found["web-search"]["kind"] == "part" and found["web-search"]["parent"] == "board"
    assert (found["sound-effects"]["parent"], found["voices"]["label"]) == ("voices", "sound")
    assert found["comfy-cloud"]["kind"] == "part" and found["comfy-cloud"]["parent"] == "generate"


def test_turning_one_off_keeps_only_what_differs(bare_workbench):
    status, answer = post_json(bare_workbench.base, "/features", {"changes": {"story": False}})
    assert status == 200
    assert rows(answer)["story"]["on"] is False and rows(answer)["story"]["enabled"] is False
    assert kept() == {"story": False}
    assert rows(get_json(bare_workbench.base, "/features.json"))["story"]["enabled"] is False

    status, answer = post_json(bare_workbench.base, "/features", {"changes": {"story": True}})
    assert status == 200 and rows(answer)["story"]["enabled"] is True
    assert kept() == {}


def test_settings_answer_the_switches(bare_workbench):
    post_json(bare_workbench.base, "/features", {"changes": {"levels": False}})
    assert get_json(bare_workbench.base, "/settings.json")["features"] == {"levels": False}


def test_a_wrong_change_is_refused_with_its_code_and_changes_nothing(bare_workbench):
    post_json(bare_workbench.base, "/features", {"changes": {"catalog": False}})
    for changes, code in (
        ({"story": False, "nowhere": False}, "features.unknown"),
        ({"story": False, "board": False}, "features.locked"),
        ({"story": "off"}, "features.not_bool"),
    ):
        status, refused = post_json(bare_workbench.base, "/features", {"changes": changes})
        assert (status, refused["code"]) == (400, code), changes
        assert refused["params"]["feature"] in changes
    assert kept() == {"catalog": False}


def test_junk_in_the_file_is_ignored_and_an_unknown_id_kept(bare_workbench):
    path = settings.default_path()
    stored = json.loads(path.read_text(encoding="utf-8"))
    stored["features"] = {"board": False, "story": "no", "from_a_newer_version": False}
    path.write_text(json.dumps(stored), encoding="utf-8")

    found = rows(get_json(bare_workbench.base, "/features.json"))
    assert all(row["enabled"] for id, row in found.items() if id not in STARTS_OFF)

    post_json(bare_workbench.base, "/features", {"changes": {"levels": False}})
    assert kept() == {"from_a_newer_version": False, "levels": False}


def test_the_settings_form_does_not_take_features(bare_workbench):
    status, refused = post_json(bare_workbench.base, "/settings", {"features": {"story": False}})
    assert status == 400 and refused["code"].startswith("validation.")
    assert get_json(bare_workbench.base, "/settings.json")["features"] == {}


def test_a_change_is_in_the_audit_trail(bare_workbench):
    post_json(bare_workbench.base, "/features", {"changes": {"story": False}})
    found = until(lambda: get_json(bare_workbench.base, "/audit.json?source=request")["entries"])
    assert [e["action"] for e in found] == ["POST /features"]
    assert '"story": false' in found[0]["detail"]["body"]


def test_levels_and_story_stand_on_the_catalog(bare_workbench):
    status, answer = post_json(bare_workbench.base, "/features", {"changes": {"catalog": False}})
    assert status == 200
    found = rows(answer)
    for place in ("levels", "story"):
        assert found[place]["requires"] == ["catalog"]
        assert found[place]["on"] is True and found[place]["enabled"] is False
        assert found[place]["blocked_by"] == ["catalog"]
    # Only the catalog's switch is kept: theirs never moved.
    assert kept() == {"catalog": False}

    post_json(bare_workbench.base, "/features", {"changes": {"catalog": True}})
    found = rows(get_json(bare_workbench.base, "/features.json"))
    assert found["levels"]["enabled"] is True and found["story"]["enabled"] is True
