"""Two windows share the server's one open game: a changing request that names another game than
the one open (``X-Game``) is refused before it changes anything (web/same_game.py)."""

from __future__ import annotations

from conftest import get_json, post_json

from asset_workbench.web.same_game import HEADER


def two_games(workbench, tmp_path) -> tuple[str, str]:
    """The game the server started on, and another on the list; the first stays open."""
    other = tmp_path / "meadow"
    other.mkdir()
    _, entry = post_json(workbench.base, "/projects/add", {"path": str(other)})
    return get_json(workbench.base, "/projects.json")["active"], entry["id"]


def test_the_list_says_which_game_is_open(workbench, tmp_path):
    first, second = two_games(workbench, tmp_path)
    assert first == "cli"

    post_json(workbench.base, "/projects/open", {"id": second})

    assert get_json(workbench.base, "/projects.json")["active"] == second


def test_a_change_for_a_game_that_is_no_longer_open_is_refused_and_nothing_is_written(
    workbench, tmp_path
):
    first, second = two_games(workbench, tmp_path)
    post_json(workbench.base, "/projects/open", {"id": second}, headers={HEADER: first})
    note = {"values": {"build.replace": True}, "scope": "both"}

    status, refused = post_json(workbench.base, "/preferences", note, headers={HEADER: first})

    assert (status, refused["code"]) == (409, "project.changed")
    assert refused == {
        "code": "project.changed",
        "message": "another game was opened in another window; nothing was changed",
        "params": {},
        "errors": [],
    }
    kept = get_json(workbench.base, "/preferences.json")
    assert "build.replace" not in (kept["project"] or {}) and "build.replace" not in kept["global"]


def test_a_change_for_the_open_game_or_naming_none_goes_through(workbench, tmp_path):
    first, _ = two_games(workbench, tmp_path)
    body = {"values": {"build.replace": True}, "scope": "both"}

    assert post_json(workbench.base, "/preferences", body, headers={HEADER: first})[0] == 200
    assert post_json(workbench.base, "/preferences", body)[0] == 200
    assert get_json(workbench.base, "/preferences.json")["project"]["build.replace"] is True


def test_a_read_is_never_refused(workbench, tmp_path):
    two_games(workbench, tmp_path)

    status, _ = post_json(
        workbench.base, "/projects.json", None, method="GET", headers={HEADER: "another"}
    )

    assert status == 200
