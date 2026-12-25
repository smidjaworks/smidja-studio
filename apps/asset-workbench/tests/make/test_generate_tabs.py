"""The generate place's tabs: each its own pipeline, prompts and recipe, all feeding the one
render line; the first tab is the project as it was before tabs."""

from __future__ import annotations

import json

from conftest import get_json, post_json, put_json, render

from asset_workbench.projectdir import state_dir


def _tabs(workbench) -> dict:
    return get_json(workbench.base, "/generate/tabs")


def _new(workbench, **body) -> dict:
    status, answer = post_json(workbench.base, "/generate/tabs", body)
    assert status == 200, answer
    return answer


def _prompts(workbench) -> list[str]:
    return [p["prompt"] for p in get_json(workbench.base, "/prompts.json")["prompts"]]


def _write(workbench, *texts: str) -> None:
    post_json(workbench.base, "/prompts/edit", {"prompts": [{"prompt": t} for t in texts]})
    post_json(workbench.base, "/prompts/save", {})


def test_a_project_from_before_tabs_opens_on_one_tab_holding_its_files(workbench):
    _write(workbench, "a deer")
    put_json(workbench.base, "/generate/pipeline", {"pipeline": "flux.json"})

    tabs = _tabs(workbench)

    assert tabs["active"] == "1"
    assert tabs["tabs"] == [{"id": "1", "name": "tab 1", "pipeline": "flux.json", "prompts": 1}]
    # The first tab's files are where they always were.
    assert (
        json.loads((state_dir(workbench.project) / "pipeline.json").read_text())["pipeline"]
        == "flux.json"
    )


def test_a_new_blank_tab_has_its_own_pipeline_and_prompts(workbench):
    _write(workbench, "a deer", "a fox")
    put_json(workbench.base, "/generate/pipeline", {"pipeline": "flux.json"})

    tabs = _new(workbench, start="blank")

    assert tabs["active"] == "2"
    assert get_json(workbench.base, "/generate/pipeline")["pipeline"] is None
    assert _prompts(workbench) == []
    _write(workbench, "a song about rain")
    put_json(workbench.base, "/generate/tabs/active", {"id": "1"})
    assert _prompts(workbench) == ["a deer", "a fox"]
    assert get_json(workbench.base, "/generate/pipeline")["pipeline"] == "flux.json"


def test_duplicating_a_tab_copies_its_pipeline_prompts_and_knobs(workbench):
    _write(workbench, "a deer")
    put_json(workbench.base, "/generate/pipeline", {"pipeline": "flux.json"})
    post_json(workbench.base, "/preferences", {"values": {"generate.strategy": "fixed"}})

    _new(workbench, start="this")

    assert get_json(workbench.base, "/generate/pipeline")["pipeline"] == "flux.json"
    assert _prompts(workbench) == ["a deer"]
    held = get_json(workbench.base, "/preferences.json")["project"]
    assert held["generate.t2.strategy"] == "fixed"


def test_prompts_copied_to_another_tab_go_after_its_own(workbench):
    _write(workbench, "a deer", "a fox")
    _new(workbench, start="blank", prompts=[{"prompt": "a hare"}])
    put_json(workbench.base, "/generate/tabs/active", {"id": "1"})

    status, tabs = post_json(
        workbench.base,
        "/generate/tabs/2/prompts",
        {"prompts": [{"prompt": "a deer"}, {"prompt": "a fox"}]},
    )

    assert status == 200
    assert tabs["active"] == "1"
    assert {t["id"]: t["prompts"] for t in tabs["tabs"]} == {"1": 2, "2": 3}
    put_json(workbench.base, "/generate/tabs/active", {"id": "2"})
    assert _prompts(workbench) == ["a hare", "a deer", "a fox"]


def test_a_render_is_made_from_its_own_tabs_prompts_and_marked_with_it(workbench):
    render(workbench, count=2)
    _new(workbench, start="blank", pipeline="flux.json", prompts=[{"prompt": "a hare"}])

    status, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert status == 200, made
    images = get_json(workbench.base, "/generate/images.json")["images"]
    made = [i for i in images if i["id"] in made["run_image_ids"]]
    assert [(i["prompt"], i["tab"]) for i in made] == [("a hare", "2")]
    assert {i["tab"] for i in images if i not in made} == {"1"}
    # Each tab numbers its own prompts: the first tab's renders are not this tab's.
    rows = get_json(workbench.base, "/generate/coverage.json")["prompts"]
    assert [(r["text"], r["count"]) for r in rows] == [("a hare", 1)]


def test_each_tab_keeps_the_recipe_of_its_own_last_render(workbench):
    render(workbench, count=1, size="512x512")
    _new(workbench, start="blank", pipeline="flux.json", prompts=[{"prompt": "a hare"}])
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json", "size": "640x640"})

    assert get_json(workbench.base, "/generate/coverage.json")["recipe"]["size"] == "640x640"
    put_json(workbench.base, "/generate/tabs/active", {"id": "1"})
    assert get_json(workbench.base, "/generate/coverage.json")["recipe"]["size"] == "512x512"


def test_a_closed_tab_keeps_its_files_and_can_be_reopened(workbench):
    _new(workbench, start="blank", prompts=[{"prompt": "a hare"}])

    status, tabs = post_json(workbench.base, "/generate/tabs/2", {}, method="DELETE")

    assert status == 200
    assert (tabs["active"], [t["id"] for t in tabs["tabs"]]) == ("1", ["1"])
    assert [t["id"] for t in tabs["closed"]] == ["2"]
    status, tabs = post_json(workbench.base, "/generate/tabs/2/reopen", {})
    assert (status, tabs["active"]) == (200, "2")
    assert _prompts(workbench) == ["a hare"]


def test_the_last_tab_cannot_be_closed(workbench):
    status, answer = post_json(workbench.base, "/generate/tabs/1", {}, method="DELETE")

    assert status == 400
    assert "last tab" in answer["message"]


def test_tabs_are_named_by_themselves_and_may_share_a_pipeline(workbench):
    put_json(workbench.base, "/generate/pipeline", {"pipeline": "flux.json"})

    _new(workbench, start="blank", pipeline="flux.json")
    tabs = _new(workbench, start="this")

    assert [(t["id"], t["name"], t["pipeline"]) for t in tabs["tabs"]] == [
        ("1", "tab 1", "flux.json"),
        ("2", "tab 2", "flux.json"),
        ("3", "tab 2 copy", "flux.json"),
    ]


def test_a_tab_is_renamed_and_keeps_its_name_closed_and_reopened(workbench):
    _new(workbench, start="blank", name="fox idle")

    status, tabs = put_json(workbench.base, "/generate/tabs/1/name", {"name": "  deer walk "})

    assert status == 200
    assert [t["name"] for t in tabs["tabs"]] == ["deer walk", "fox idle"]
    post_json(workbench.base, "/generate/tabs/2", {}, method="DELETE")
    status, tabs = put_json(workbench.base, "/generate/tabs/2/name", {"name": "fox run"})
    assert (status, [t["name"] for t in tabs["closed"]]) == (200, ["fox run"])
    _, tabs = post_json(workbench.base, "/generate/tabs/2/reopen", {})
    assert [t["name"] for t in tabs["tabs"]] == ["deer walk", "fox run"]
    assert (
        "closed_at"
        not in json.loads((state_dir(workbench.project) / "tabs.json").read_text())["tabs"][1]
    )


def test_a_blank_name_is_refused(workbench):
    status, answer = put_json(workbench.base, "/generate/tabs/1/name", {"name": "   "})

    assert status == 400
    assert answer["code"] == "tab.name_empty"


def test_a_tab_that_does_not_exist_is_not_found(workbench):
    status, _ = put_json(workbench.base, "/generate/tabs/active", {"id": "9"})

    assert status == 404


def test_an_edit_that_names_its_tab_lands_there_whatever_tab_is_active(workbench):
    _write(workbench, "a deer")
    _new(workbench, start="blank", prompts=[{"prompt": "a hare"}])
    assert _tabs(workbench)["active"] == "2"

    status, _ = post_json(
        workbench.base, "/prompts/edit", {"prompts": [{"prompt": "a red deer"}], "tab": "1"}
    )

    assert status == 200
    assert _prompts(workbench) == ["a hare"]
    named = get_json(workbench.base, "/prompts.json?tab=1")
    assert [p["prompt"] for p in named["prompts"]] == ["a red deer"]
    kept = json.loads((state_dir(workbench.project) / "prompts.json").read_text("utf-8"))
    assert [p["prompt"] for p in kept["prompts"]] == ["a red deer"]
    status, answer = post_json(workbench.base, "/prompts/edit", {"prompts": [], "tab": "9"})
    assert (status, answer["code"]) == (404, "tab.missing")
