"""A request names its game in its address, ``/games/<id>/<route>`` (web/game_scope.py, ADR 0009):
it is served on that game, its prefix stripped; one without the prefix on the open game."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import get_answer, get_json, post_json, raw_status

from asset_workbench.services.registry import Registry
from asset_workbench.web.game_scope import belongs_to_no_game, split
from asset_workbench.web.same_game import HEADER

SRC = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"


def two_games(base: str, tmp_path: Path) -> tuple[str, str]:
    """Two listed games, fox and deer; fox is the open one."""
    ids = []
    for name in ("fox", "deer"):
        (tmp_path / name).mkdir()
        ids.append(post_json(base, "/projects/add", {"path": str(tmp_path / name)})[1]["id"])
    post_json(base, "/projects/open", {"id": ids[0]})
    return ids[0], ids[1]


def saved_prompts(base: str, path: str = "/prompt-library.json") -> list[str]:
    return [e["prompt"] for e in get_json(base, path)["entries"]]


def test_the_prefix_is_split_from_the_route():
    assert split("/games/fox/library.json") == ("fox", "/library.json")
    assert split("/games/fox/library/thumb/a1") == ("fox", "/library/thumb/a1")
    assert split("/games/fox/") == ("fox", "/")
    assert split("/games/fox") == ("fox", "/")
    assert split("/games/") is None
    assert split("/library.json") is None
    assert split("/gamesx/fox/library.json") is None


def test_the_routes_of_no_game_are_told_apart():
    for route in ("/health", "/projects.json", "/projects/open", "/settings.json", "/audit/stream"):
        assert belongs_to_no_game(route), route
    for route in ("/library.json", "/prompt-library.json", "/board/boards", "/projectsx"):
        assert not belongs_to_no_game(route), route


def test_serving_a_game_answers_it_as_the_current_one_and_lets_go_after(tmp_path):
    (tmp_path / "fox").mkdir()
    (tmp_path / "deer").mkdir()
    registry = Registry(tmp_path / "projects.json")
    fox = registry.add(tmp_path / "fox")["id"]
    deer = registry.add(tmp_path / "deer")["id"]
    opened = registry.open(fox)

    reached = registry.reach(deer)
    assert registry.active() is opened  # reaching a game does not move the open one
    with registry.serving(deer, reached):
        assert registry.current() is reached and registry.current_id() == deer
        assert [k["id"] for k in registry.known()] == [deer]
    assert registry.current() is opened and registry.current_id() == fox


def test_a_prefixed_write_and_read_land_in_that_game_and_leave_the_open_one(
    bare_workbench, tmp_path
):
    fox, deer = two_games(bare_workbench.base, tmp_path)
    body = {"values": {"build.replace": True}, "scope": "both"}

    status, _ = post_json(bare_workbench.base, f"/games/{deer}/preferences", body)

    assert status == 200
    assert get_json(bare_workbench.base, f"/games/{deer}/preferences.json")["project"] == {
        "build.replace": True
    }
    assert "build.replace" not in (
        get_json(bare_workbench.base, "/preferences.json")["project"] or {}
    )
    assert get_json(bare_workbench.base, "/projects.json")["active"] == fox


def test_two_games_are_served_side_by_side_through_their_prefixes(bare_workbench, tmp_path):
    fox, deer = two_games(bare_workbench.base, tmp_path)
    for game, prompt in ((fox, "a fox in snow"), (deer, "a deer at dawn")):
        status, _ = post_json(
            bare_workbench.base,
            f"/games/{game}/prompt-library/add",
            {"prompts": [{"prompt": prompt}]},
        )
        assert status == 200

    assert saved_prompts(bare_workbench.base, f"/games/{fox}/prompt-library.json") == [
        "a fox in snow"
    ]
    assert saved_prompts(bare_workbench.base, f"/games/{deer}/prompt-library.json") == [
        "a deer at dawn"
    ]
    # Without a prefix, the open game, as before.
    assert saved_prompts(bare_workbench.base) == ["a fox in snow"]
    assert get_json(bare_workbench.base, "/projects.json")["active"] == fox


def test_a_game_reached_by_its_prefix_is_opened_without_becoming_the_open_one(
    bare_workbench, tmp_path
):
    (tmp_path / "deer").mkdir()
    deer = post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / "deer")})[1][
        "id"
    ]

    status, _ = get_answer(bare_workbench.base, f"/games/{deer}/prompt-library.json")

    assert status == 200
    listed = get_json(bare_workbench.base, "/projects.json")
    assert listed["active"] is None
    assert next(e for e in listed["entries"] if e["id"] == deer)["is_open"] is True


def test_a_game_that_is_not_listed_is_refused(bare_workbench):
    status, refused = get_answer(bare_workbench.base, "/games/nowhere/library.json")

    assert (status, refused["code"]) == (404, "project.missing")


def test_a_change_naming_another_game_than_its_prefix_is_refused(bare_workbench, tmp_path):
    fox, deer = two_games(bare_workbench.base, tmp_path)
    body = {"values": {"build.replace": True}, "scope": "both"}

    status, refused = post_json(
        bare_workbench.base, f"/games/{deer}/preferences", body, headers={HEADER: fox}
    )

    assert (status, refused["code"]) == (409, "project.changed")


def test_nothing_outside_the_registry_asks_for_the_open_game():
    """Every reader takes the request's game (``Registry.current``); ``active()`` is the
    registry's own fallback for a request that names none (ADR 0009, step 2)."""
    asking = re.compile(r"registry\.active\(\)|registry\.active_id\b")
    found = []
    for path in SRC.rglob("*.py"):
        relative = path.relative_to(SRC).as_posix()
        if relative == "services/registry.py":
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if asking.search(line):
                found.append((relative, line.strip()))
    # The list's ``active``, which the page names in X-Game, goes with it in step 4.
    assert found == [
        (
            "features/core/routes/projects.py",
            'return {"entries": registry.entries(), "active": registry.active_id}',
        )
    ]


def test_a_prefixed_request_under_a_foreign_host_is_refused_and_opens_no_game(
    bare_workbench, tmp_path
):
    (tmp_path / "deer").mkdir()
    deer = post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / "deer")})[1][
        "id"
    ]
    path = f"/games/{deer}/prompt-library.json"

    assert raw_status(bare_workbench.base, path, headers={"Host": "evil.example:80"}) == 403
    assert raw_status(bare_workbench.base, path, "POST", {"Origin": "http://evil.example"}) == 403

    listed = get_json(bare_workbench.base, "/projects.json")
    assert next(e for e in listed["entries"] if e["id"] == deer)["is_open"] is False
