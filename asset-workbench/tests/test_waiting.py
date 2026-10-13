"""Renders queued behind another are kept in the project, so a reload does not lose them."""

import json

import pytest
from conftest import get_json, post_json

import asset_workbench.waiting as waiting_mod
from asset_workbench.waiting import WaitingRenders


def test_a_waiting_render_is_kept_with_its_request_and_listed_in_order(tmp_path):
    waiting = WaitingRenders(tmp_path)
    waiting.add("a", "prompts", {"indices": [0], "count": 2}, "rendering")
    waiting.add("b", "more", {"image_id": "x", "count": 4})

    stored = json.loads((tmp_path / ".asset-workbench" / "waiting.json").read_text(encoding="utf-8"))
    assert [e["id"] for e in stored] == ["a", "b"]
    assert stored[0]["body"] == {"indices": [0], "count": 2} and stored[0]["label"] == "rendering"
    assert [e["id"] for e in WaitingRenders(tmp_path).list()] == ["a", "b"]


def test_one_that_starts_or_is_cancelled_comes_off_and_an_unknown_id_is_ignored(tmp_path):
    waiting = WaitingRenders(tmp_path)
    waiting.add("a", "queue", {"workflow": "flux.json"})
    waiting.add("b", "retry", {"items": []})

    waiting.remove("a")
    waiting.remove("never-filed")

    assert [e["id"] for e in waiting.list()] == ["b"]


def test_filing_the_same_id_again_replaces_it_instead_of_doubling_it(tmp_path):
    waiting = WaitingRenders(tmp_path)
    waiting.add("a", "prompts", {"count": 1})
    waiting.add("a", "prompts", {"count": 5})

    assert [e["body"]["count"] for e in waiting.list()] == [5]


def test_clearing_empties_the_list(tmp_path):
    waiting = WaitingRenders(tmp_path)
    waiting.add("a", "prompts", {})
    waiting.clear()

    assert waiting.list() == []


@pytest.mark.parametrize("args, message", [
    (("", "prompts", {}), "needs an id"),
    (("a", "describe", {}), "kind must be one of"),
    (("a", "prompts", []), "must be an object"),
])
def test_a_bad_waiting_render_is_refused_by_name(tmp_path, args, message):
    with pytest.raises(ValueError, match=message):
        WaitingRenders(tmp_path).add(*args)


def test_the_line_is_capped(tmp_path, monkeypatch):
    monkeypatch.setattr(waiting_mod, "MAX_WAITING", 2)
    waiting = WaitingRenders(tmp_path)
    waiting.add("a", "prompts", {})
    waiting.add("b", "prompts", {})

    with pytest.raises(ValueError, match="at most 2 renders can wait"):
        waiting.add("c", "prompts", {})


def test_a_missing_or_damaged_file_reads_as_nothing_waiting(tmp_path):
    waiting = WaitingRenders(tmp_path)
    assert waiting.list() == []

    (tmp_path / ".asset-workbench").mkdir(exist_ok=True)
    (tmp_path / ".asset-workbench" / "waiting.json").write_text(json.dumps([{"id": "a", "kind": "nope", "body": {}}, 5, "x"]), encoding="utf-8")
    assert waiting.list() == []


def test_the_routes_keep_list_and_drop_waiting_renders(workbench):
    assert get_json(workbench.base, "/generate/waiting") == {"waiting": []}

    status, data = post_json(workbench.base, "/generate/waiting",
                             {"id": "j1", "kind": "prompts", "body": {"indices": [1], "count": 2}, "label": "rendering"})
    assert status == 200 and [e["id"] for e in data["waiting"]] == ["j1"]
    post_json(workbench.base, "/generate/waiting", {"id": "j2", "kind": "queue", "body": {"workflow": "flux.json"}})

    status, data = post_json(workbench.base, "/generate/waiting?id=j1", None, method="DELETE")
    assert status == 200 and [e["id"] for e in data["waiting"]] == ["j2"]

    status, data = post_json(workbench.base, "/generate/waiting", None, method="DELETE")
    assert status == 200 and data["waiting"] == []


def test_the_route_refuses_a_kind_it_cannot_resume(workbench):
    status, data = post_json(workbench.base, "/generate/waiting", {"id": "j1", "kind": "format-disk", "body": {}})

    assert status == 400 and "kind must be one of" in json.dumps(data)
