"""What a prompt remembers of its refine rounds: kept through edits, written to prompts.json,
read back, and cleaned so a hand-edited file cannot name another file or bloat the project."""

import json

from asset_workbench.features.make.prompts_stage import (
    MAX_KEEP,
    MAX_ROUNDS,
    PromptsStage,
    clean_refine,
)


def _round(n=1, **extra):
    return {
        "prompt": f"a deer {n}",
        "proposal": f"a deer {n}, green cloak",
        "reason": "cloak was teal",
        "ids": ["a1"],
        "seen": [[{"label": "palette", "text": "teal"}]],
        "lines": [{"label": "palette", "verdict": "differs"}],
        "unchanged": False,
        "note": "",
        "workflow": "starter:describe-qwen3vl.json",
        **extra,
    }


def _refine(**extra):
    return {
        "target": "green cloak",
        "keep": ["side view"],
        "per": 2,
        "same_seed": True,
        "seed": 41,
        "picture": {"file": "references/fox.png", "name": "fox.png"},
        "picture_items": [{"label": "palette", "text": "green"}],
        "workflow": "project:describe.json",
        "rounds": [_round()],
        **extra,
    }


def test_a_valid_history_comes_through_unchanged():
    assert clean_refine(_refine()) == _refine() | {"rounds": [{**_round(), "note": ""}]}


def test_unknown_fields_and_wrong_types_are_dropped():
    cleaned = clean_refine(
        {
            "target": 5,
            "per": True,
            "seed": "x",
            "evil": 1,
            "keep": "no",
            "workflow": 3,
            "rounds": [7, {"prompt": "x"}],
        }
    )

    assert (
        cleaned["target"] == ""
        and cleaned["per"] == 2
        and cleaned["seed"] is None
        and cleaned["workflow"] is None
    )
    assert cleaned["keep"] == [] and cleaned["rounds"] == [] and "evil" not in cleaned
    assert clean_refine("nope") is None


def test_a_picture_outside_the_references_folder_is_refused():
    for file in ("../secret.png", "other/fox.png", "references/../x.png", 5):
        assert clean_refine(_refine(picture={"file": file, "name": "x"}))["picture"] is None


def test_the_history_is_capped():
    cleaned = clean_refine(
        _refine(rounds=[_round(n) for n in range(MAX_ROUNDS + 10)], keep=["k"] * (MAX_KEEP + 5))
    )

    assert len(cleaned["rounds"]) == MAX_ROUNDS and len(cleaned["keep"]) == MAX_KEEP


def test_history_rides_with_its_prompt_through_an_edit_a_save_and_a_reload(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts(
        [
            {"label": "V1", "prompt": "a deer", "axes": []},
            {"label": "V2", "prompt": "a fox", "axes": [], "refine": _refine()},
        ]
    )
    stage.save()

    saved = json.loads((tmp_path / ".asset-workbench" / "prompts.json").read_text(encoding="utf-8"))
    assert "refine" not in saved["prompts"][0]
    assert saved["prompts"][1]["refine"]["rounds"][0]["proposal"] == "a deer 1, green cloak"
    assert PromptsStage(tmp_path).prompts[1]["refine"]["target"] == "green cloak"


def test_an_empty_history_is_not_written(tmp_path):
    stage = PromptsStage(tmp_path)
    stage.set_prompts([{"label": "V1", "prompt": "a deer", "axes": [], "refine": {"rounds": []}}])

    assert "refine" not in stage.prompts[0]
