import json

from conftest import get_json, post_json

from asset_workbench.preferences import MAX_KEYS, Preferences


def test_a_choice_round_trips_and_a_null_forgets_it(tmp_path):
    prefs = Preferences(tmp_path / "preferences.json")
    assert prefs.get() == {}
    prefs.update({"gallery.sort": "seed", "pack.knobs": {"columns": "4"}})
    assert prefs.get() == {"gallery.sort": "seed", "pack.knobs": {"columns": "4"}}
    prefs.update({"gallery.sort": None})
    assert prefs.get() == {"pack.knobs": {"columns": "4"}}


def test_an_unreadable_file_reads_as_nothing_chosen(tmp_path):
    path = tmp_path / "preferences.json"
    path.write_text("{not json", encoding="utf-8")
    assert Preferences(path).get() == {}
    path.write_text("[1, 2]", encoding="utf-8")
    assert Preferences(path).get() == {}


def test_a_choice_is_written_to_the_home_and_to_the_open_project(workbench):
    status, data = post_json(
        workbench.base, "/preferences", {"values": {"generate.size.image": "768x768"}}
    )
    assert status == 200, data
    assert data == {
        "global": {"generate.size.image": "768x768"},
        "project": {"generate.size.image": "768x768"},
    }
    home = json.loads((workbench.home / "preferences.json").read_text(encoding="utf-8"))
    own = json.loads(
        (workbench.project / ".asset-workbench" / "preferences.json").read_text(encoding="utf-8")
    )
    assert home == own == {"generate.size.image": "768x768"}


def test_a_global_choice_leaves_the_project_alone(workbench):
    post_json(workbench.base, "/preferences", {"values": {"theme": "dark"}, "scope": "global"})
    data = get_json(workbench.base, "/preferences.json")
    assert data == {"global": {"theme": "dark"}, "project": {}}


def test_a_project_keeps_its_own_choice_after_another_changes_the_shared_one(
    bare_workbench, tmp_path
):
    base = bare_workbench.base
    ids = []
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        ids.append(post_json(base, "/projects/add", {"path": str(tmp_path / name)})[1]["id"])

    post_json(base, "/projects/open", {"id": ids[0]})
    post_json(base, "/preferences", {"values": {"generate.size.image": "512x512"}})
    post_json(base, "/projects/open", {"id": ids[1]})
    # b chose nothing, so the page falls back to the shared value a left behind.
    assert get_json(base, "/preferences.json") == {
        "global": {"generate.size.image": "512x512"},
        "project": {},
    }
    post_json(base, "/preferences", {"values": {"generate.size.image": "1024x1024"}})
    post_json(base, "/projects/open", {"id": ids[0]})
    data = get_json(base, "/preferences.json")
    assert data["project"] == {"generate.size.image": "512x512"}
    assert data["global"] == {"generate.size.image": "1024x1024"}


def test_with_no_project_open_only_the_shared_file_is_written(bare_workbench):
    status, data = post_json(
        bare_workbench.base, "/preferences", {"values": {"gallery.sort": "seed"}}
    )
    assert status == 200, data
    assert data == {"global": {"gallery.sort": "seed"}, "project": None}


def test_a_bad_name_a_huge_value_or_too_many_are_refused_and_nothing_is_written(workbench):
    for values in ({"Gallery Sort": "x"}, {"pack.knobs": "x" * 9000}):
        status, data = post_json(workbench.base, "/preferences", {"values": values})
        assert status == 400, data
    status, data = post_json(
        workbench.base, "/preferences", {"values": {f"k{i}": i for i in range(MAX_KEYS + 1)}}
    )
    assert status == 400, data
    assert "at most" in data["message"]
    assert not (workbench.home / "preferences.json").exists()
    status, _ = post_json(workbench.base, "/preferences", {"values": {}, "scope": "nowhere"})
    assert status == 400
