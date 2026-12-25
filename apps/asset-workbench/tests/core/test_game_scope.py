"""A request names its game in its address, ``/games/<id>/<route>`` (web/game_scope.py, ADR 0009):
it is served on that game, its prefix stripped. The server keeps no open game: a game route
without the prefix is refused, ``game.unnamed``."""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path

import pytest
from conftest import board_change, get_answer, get_json, note, post_json, put_op, raw_status

from asset_workbench.services.catalog_database import FILENAME, for_project
from asset_workbench.services.registry import Registry
from asset_workbench.web.game_scope import address, belongs_to_no_game, split

SRC = Path(__file__).resolve().parents[2] / "src" / "asset_workbench"


def two_games(base: str, tmp_path: Path) -> tuple[str, str]:
    """Two listed games, fox and deer, both opened."""
    ids = []
    for name in ("fox", "deer"):
        (tmp_path / name).mkdir()
        ids.append(post_json(base, "/projects/add", {"path": str(tmp_path / name)})[1]["id"])
    for game in ids:
        post_json(base, "/projects/open", {"id": game})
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
    registry.open(fox)

    reached = registry.reach(deer)
    assert registry.current() is None  # opening a game makes it no one's "open game"
    with registry.serving(deer, reached):
        assert registry.current() is reached and registry.current_id() == deer
        assert [k["id"] for k in registry.known()] == [deer]
    assert registry.current() is None and registry.current_id() is None


def test_a_prefixed_write_and_read_land_in_that_game_and_leave_the_other(bare_workbench, tmp_path):
    fox, deer = two_games(bare_workbench.base, tmp_path)
    body = {"values": {"build.replace": True}, "scope": "both"}

    status, _ = post_json(bare_workbench.base, f"/games/{deer}/preferences", body)

    assert status == 200
    assert get_json(bare_workbench.base, f"/games/{deer}/preferences.json")["project"] == {
        "build.replace": True
    }
    assert "build.replace" not in (
        get_json(bare_workbench.base, f"/games/{fox}/preferences.json")["project"] or {}
    )
    assert "active" not in get_json(bare_workbench.base, "/projects.json")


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
    # Without a prefix, no game: refused.
    status, refused = get_answer(bare_workbench.base, "/prompt-library.json")
    assert (status, refused["code"]) == (409, "game.unnamed")


def test_a_game_reached_by_its_prefix_is_opened(bare_workbench, tmp_path):
    (tmp_path / "deer").mkdir()
    deer = post_json(bare_workbench.base, "/projects/add", {"path": str(tmp_path / "deer")})[1][
        "id"
    ]

    status, _ = get_answer(bare_workbench.base, f"/games/{deer}/prompt-library.json")

    assert status == 200
    listed = get_json(bare_workbench.base, "/projects.json")
    assert next(e for e in listed["entries"] if e["id"] == deer)["is_open"] is True


def test_a_game_that_is_not_listed_is_refused(bare_workbench):
    status, refused = get_answer(bare_workbench.base, "/games/nowhere/library.json")

    assert (status, refused["code"]) == (404, "project.missing")


def test_a_game_route_without_the_prefix_is_refused_and_a_route_of_no_game_is_not(
    bare_workbench, tmp_path
):
    two_games(bare_workbench.base, tmp_path)

    for path in ("/library.json", "/state.json", "/board/boards"):
        status, refused = get_answer(bare_workbench.base, path)
        assert (status, refused["code"]) == (409, "game.unnamed"), path
    status, refused = post_json(bare_workbench.base, "/prompt-library/add", {"prompts": []})
    assert (status, refused["code"]) == (409, "game.unnamed")
    assert get_answer(bare_workbench.base, "/settings.json")[0] == 200
    assert get_answer(bare_workbench.base, "/projects.json")[0] == 200


@pytest.mark.guard
def test_nothing_asks_for_an_open_game():
    """Every reader takes the request's game (``Registry.current``); the registry keeps no
    open game for every window (ADR 0009, step 4)."""
    asking = re.compile(r"\.active\(\)|\bactive_id\b")
    found = []
    for path in SRC.rglob("*.py"):
        relative = path.relative_to(SRC).as_posix()
        for line in path.read_text(encoding="utf-8").splitlines():
            if asking.search(line) and "registry" in line.lower():
                found.append((relative, line.strip()))
    assert found == []
    assert not hasattr(Registry, "active")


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


def test_an_address_an_answer_writes_carries_the_prefix_the_request_named(tmp_path):
    (tmp_path / "deer").mkdir()
    registry = Registry(tmp_path / "projects.json")
    deer = registry.add(tmp_path / "deer")["id"]

    assert address("/library/image/a1") == "/library/image/a1"
    with registry.serving(deer, registry.reach(deer)):
        assert address("/library/image/a1") == f"/games/{deer}/library/image/a1"
        assert address("/sheet/thumb?w=8") == f"/games/{deer}/sheet/thumb?w=8"
    assert address("/library/image/a1") == "/library/image/a1"


# An image or download address written into an answer: a game route under /thumb, /image, ...
GAME_ADDRESS = re.compile(
    r"""f?["'](/[a-z-]+)+/(thumb|image|images|file|files|download|media|picture|pictures)\b"""
)


@pytest.mark.guard
def test_every_address_written_into_an_answer_goes_through_the_helper():
    """Routes keep their paths (decorators and route lists are no answer); an address the server
    writes for the page is built by ``game_scope.address``, so it names the request's game."""
    found = []
    for path in SRC.rglob("*.py"):
        relative = path.relative_to(SRC).as_posix()
        lines = path.read_text(encoding="utf-8").splitlines()
        for at, line in enumerate(lines):
            stripped = line.strip()
            if not GAME_ADDRESS.search(line) or relative == "web/app.py":
                continue
            if stripped.startswith(("@router", "router = APIRouter")):
                continue
            # A route asked from inside the app (web/inside.py) is a call, not an answer's address.
            if any(".ask(" in near for near in lines[max(0, at - 2) : at + 1]):
                continue
            if "address(" not in line and "address(" not in lines[at - 1]:
                found.append((relative, stripped))
    assert found == []


def read_stream_until(stream, needle: str) -> list[str]:
    lines: list[str] = []
    while not any(needle in line for line in lines):
        lines.append(stream.readline().decode().strip())
    return lines


def test_the_stream_under_a_prefix_tells_only_that_games_changes(bare_workbench, tmp_path):
    fox, deer = two_games(bare_workbench.base, tmp_path)
    under_deer = f"{bare_workbench.base}/games/{deer}"

    with urllib.request.urlopen(f"{under_deer}/sync/stream", timeout=10) as stream:
        read_stream_until(stream, "event: hello")
        board_change(f"{bare_workbench.base}/games/{fox}", [put_op(note("a"))], client="tab-fox")
        board_change(under_deer, [put_op(note("b"))], client="tab-deer")
        lines = read_stream_until(stream, '"client": "tab-deer"')

    assert not any("tab-fox" in line for line in lines)
    told = next(line for line in lines if "tab-deer" in line)
    assert '"scope": ' in told


def test_the_stream_without_a_prefix_tells_every_games_changes(bare_workbench, tmp_path):
    fox, deer = two_games(bare_workbench.base, tmp_path)

    with urllib.request.urlopen(f"{bare_workbench.base}/sync/stream", timeout=10) as stream:
        read_stream_until(stream, "event: hello")
        board_change(f"{bare_workbench.base}/games/{fox}", [put_op(note("a"))], client="tab-fox")
        board_change(f"{bare_workbench.base}/games/{deer}", [put_op(note("b"))], client="tab-deer")
        lines = read_stream_until(stream, '"client": "tab-deer"')

    assert any("tab-fox" in line for line in lines)


def test_a_closed_game_lets_go_and_stays_listed(bare_workbench, tmp_path):
    fox, deer = two_games(bare_workbench.base, tmp_path)
    get_answer(bare_workbench.base, f"/games/{deer}/prompt-library.json")

    status, answer = post_json(bare_workbench.base, "/projects/close", {"id": deer})

    assert (status, answer) == (200, {"id": deer, "closed": True, "running": None})
    listed = get_json(bare_workbench.base, "/projects.json")
    assert next(e for e in listed["entries"] if e["id"] == deer)["is_open"] is False
    assert next(e for e in listed["entries"] if e["id"] == fox)["is_open"] is True
    # Asked again under its prefix, it opens again.
    assert get_answer(bare_workbench.base, f"/games/{deer}/prompt-library.json")[0] == 200


def test_closing_a_game_that_is_not_listed_is_refused(bare_workbench):
    status, refused = post_json(bare_workbench.base, "/projects/close", {"id": "nowhere"})

    assert (status, refused["code"]) == (404, "project.missing")


def test_a_game_with_work_running_stays_open_when_closed(tmp_path, monkeypatch):
    (tmp_path / "deer").mkdir()
    registry = Registry(tmp_path / "projects.json")
    deer = registry.add(tmp_path / "deer")["id"]
    studio = registry.open(deer)
    monkeypatch.setattr(studio, "busy", lambda: "2 renders running")

    assert registry.close(deer) == "2 renders running"
    assert registry.studio_at(str(tmp_path / "deer")) is studio

    monkeypatch.setattr(studio, "busy", lambda: None)
    assert registry.close(deer) is None
    assert registry.studio_at(str(tmp_path / "deer")) is None


def _game_with_a_catalog(registry: Registry, folder: Path) -> str:
    """A listed game, open, its catalog written and held open (its ``-wal`` is beside it)."""
    folder.mkdir()
    game = registry.add(folder)["id"]
    registry.open(game)
    with for_project(folder.resolve()).writing():
        pass
    assert _wal(folder).exists()
    return game


def _wal(folder: Path) -> Path:
    return folder / ".asset-workbench" / f"{FILENAME}-wal"


@pytest.mark.parametrize("let_go", ["close", "remove"])
def test_a_game_let_go_lets_its_catalog_go(tmp_path, let_go):
    # SQLite removes the -wal when the file's last connection closes.
    registry = Registry(tmp_path / "projects.json")
    deer = _game_with_a_catalog(registry, tmp_path / "deer")

    getattr(registry, let_go)(deer)

    assert not _wal(tmp_path / "deer").exists()


def test_a_game_removed_with_only_its_catalog_open_lets_it_go(tmp_path):
    # Another game copied from it: its catalog was read, no studio was opened.
    registry = Registry(tmp_path / "projects.json")
    deer = _game_with_a_catalog(registry, tmp_path / "deer")
    registry.close(deer)
    with for_project((tmp_path / "deer").resolve()).writing():
        pass

    registry.remove(deer)

    assert not _wal(tmp_path / "deer").exists()


@pytest.mark.windows
def test_a_closed_games_folder_can_be_renamed(tmp_path):
    registry = Registry(tmp_path / "projects.json")
    deer = _game_with_a_catalog(registry, tmp_path / "deer")

    registry.close(deer)

    (tmp_path / "deer").rename(tmp_path / "stag")
