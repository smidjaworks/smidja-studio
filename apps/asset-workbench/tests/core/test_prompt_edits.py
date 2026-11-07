"""The user's edits to the model prompts (settings › model prompts): what is answered, an edit and
taking it back, that every render uses it, and what is refused."""

from __future__ import annotations

import json

from conftest import get_json, post_json

from asset_workbench import model_prompts, settings

KEY = "nudge.shorter"


def rows(answer: dict) -> dict[str, dict]:
    return {row["key"]: row for row in answer["prompts"]}


def kept() -> dict:
    return json.loads(settings.default_path().read_text(encoding="utf-8")).get("model_prompts")


def test_every_prompt_is_answered_with_its_words_and_default(bare_workbench):
    found = rows(get_json(bare_workbench.base, "/model-prompts"))
    assert list(found) == [spec.key for spec in model_prompts.PROMPTS]
    row = found[KEY]
    assert row["text"] == row["default"] == "shorter"
    assert row["edited"] is False and row["editable"] is True and row["title"]
    assert found["chat.reply"]["editable"] is False


def test_an_edit_is_kept_used_by_every_render_and_taken_back(bare_workbench):
    status, answer = post_json(bare_workbench.base, "/model-prompts", {"changes": {KEY: "terser"}})
    assert status == 200
    assert rows(answer)[KEY]["text"] == "terser" and rows(answer)[KEY]["edited"] is True
    assert kept() == {KEY: "terser"}
    assert model_prompts.render(KEY) == "terser"

    status, answer = post_json(bare_workbench.base, "/model-prompts", {"changes": {KEY: None}})
    assert status == 200 and rows(answer)[KEY]["edited"] is False
    assert kept() == {}
    assert model_prompts.render(KEY) == "shorter"


def test_an_edit_back_to_the_default_is_not_kept(bare_workbench):
    post_json(bare_workbench.base, "/model-prompts", {"changes": {KEY: "shorter"}})
    assert kept() == {}


def test_a_wrong_change_is_refused_with_its_code_and_changes_nothing(bare_workbench):
    post_json(bare_workbench.base, "/model-prompts", {"changes": {KEY: "terser"}})
    for changes, status, code in (
        ({"nowhere.at_all": "x"}, 404, "model_prompts.unknown"),
        ({"chat.reply": "anything"}, 400, "model_prompts.locked"),
        ({KEY: "shorter $nope"}, 400, "model_prompts.unknown_variable"),
        ({"chat.ask": "no ask here"}, 400, "model_prompts.missing_variable"),
        ({KEY: "a $ alone"}, 400, "model_prompts.bad_template"),
    ):
        answered, refused = post_json(bare_workbench.base, "/model-prompts", {"changes": changes})
        assert (answered, refused["code"]) == (status, code), changes
        assert refused["params"]["prompt"] in changes
    assert kept() == {KEY: "terser"}


def test_junk_in_the_file_is_ignored_and_an_unknown_key_kept(bare_workbench):
    path = settings.default_path()
    stored = json.loads(path.read_text(encoding="utf-8"))
    stored["model_prompts"] = {"chat.reply": "junk", KEY: 3, "from.a_newer_version": "kept"}
    path.write_text(json.dumps(stored), encoding="utf-8")

    found = rows(get_json(bare_workbench.base, "/model-prompts"))
    assert not any(row["edited"] for row in found.values())
    assert model_prompts.render(KEY) == "shorter"

    post_json(bare_workbench.base, "/model-prompts", {"changes": {"nudge.pose": "new pose"}})
    assert kept() == {"from.a_newer_version": "kept", "nudge.pose": "new pose"}


def test_the_settings_form_does_not_take_model_prompts(bare_workbench):
    status, refused = post_json(bare_workbench.base, "/settings", {"model_prompts": {KEY: "x"}})
    assert status == 400 and refused["code"].startswith("validation.")


def test_an_edited_describe_preset_is_the_question_its_preset_asks(bare_workbench):
    from asset_workbench.services import describe_service

    key = "describe.preset.colours"
    post_json(bare_workbench.base, "/model-prompts", {"changes": {key: "only the reds"}})
    try:
        presets = {p["id"]: p["text"] for p in describe_service.builtin_presets()}
        assert presets["colours"] == "only the reds"
    finally:
        post_json(bare_workbench.base, "/model-prompts", {"changes": {key: None}})
