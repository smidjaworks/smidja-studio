"""The page builds every game route's address in one place (ADR 0009, step 3).

The page is served at ``/games/<id>/`` and asks for its game's routes under that prefix, so two
windows on two games each read and write their own. lib/api.ts builds every address
(``addressOf``): its fetches, its streams, and the image and download addresses it hands out.
stages/build/api.ts, the build steps' routes, names its paths beside it and builds them through
the same ``addressOf``. Anywhere else a route spelled as a literal would be asked for without its
game, so none is: a module asks lib/api.ts.
"""

from __future__ import annotations

import re

from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.ui.pagebuild import page_modules
from asset_workbench.web.game_scope import NO_GAME

# The modules that spell routes: the wire, and the build steps' routes beside it.
WIRE = {"lib/api.ts", "stages/build/api.ts"}

# A string literal that starts with a route: "/library/…", `/generate/${id}`, '/state.json'.
LITERAL = re.compile(r"""(?<![\w#.])["'`](/[a-z][a-z0-9_-]*(?:[/.?$][^"'`\s]*)?)(?=["'`])""")
COMMENT = re.compile(r"/\*.*?\*/|(?<![:\"'`])//[^\n]*", re.S)
# The addresses that are no route of a game: the static files the page is made of.
STATIC_FILE = re.compile(r"\.(svg|css|js|png|html)$")
# A helper of the wire that hands out an address (`thumbUrl: (…): string =>`).
ADDRESS_HELPER = re.compile(r"^\s*(\w*(?:Url|Thumb)\w*): \([^)]*\): string =>[ \t]*(.*)$", re.M)


def _code(text: str) -> str:
    return COMMENT.sub("", text)


def _of_no_game(route: str) -> bool:
    return any(route == r or route.startswith((r + "/", r + ".", r + "?")) for r in NO_GAME)


def _routes(text: str) -> list[str]:
    return [
        route
        for route in LITERAL.findall(_code(text))
        if not _of_no_game(route) and not STATIC_FILE.search(route.split("?")[0])
    ]


def test_no_module_but_the_wire_spells_a_game_route():
    spelled = {}
    for file in page_modules():
        name = file.relative_to(STATIC).as_posix()
        if name in WIRE:
            continue
        routes = _routes(file.read_text(encoding="utf-8"))
        if routes:
            spelled[name] = routes
    # Ask lib/api.ts for these routes: it puts the game's prefix before them.
    assert spelled == {}, spelled


def test_every_address_the_wire_hands_out_goes_through_address_of():
    bare = []
    for name in sorted(WIRE):
        text = (STATIC / name).read_text(encoding="utf-8")
        for match in ADDRESS_HELPER.finditer(text):
            # The body is on the same line, or on the next one.
            rest = match.group(2) or text[match.end() :].lstrip().split("\n", 1)[0]
            if not rest.startswith("addressOf("):
                bare.append(f"{name}: {match.group(1)}")
    assert bare == []


def test_the_wire_asks_for_everything_through_address_of():
    text = _code((STATIC / "lib/api.ts").read_text(encoding="utf-8"))
    fetches = re.findall(r"\bfetch\(([^,)]*)", text)
    assert fetches and all(url.startswith("addressOf(") for url in fetches), fetches
    streams = re.findall(r"new EventSource\(([^)]*)", text)
    game_streams = [url for url in streams if "/audit/" not in url]
    assert game_streams and all(url.startswith("addressOf(") for url in game_streams), streams


def test_the_page_and_the_server_agree_on_the_routes_of_no_game():
    text = (STATIC / "lib/api.ts").read_text(encoding="utf-8")
    listed = re.search(r"const NO_GAME = \[(.*?)\];", text, re.S)
    assert listed, "lib/api.ts lists the routes of no game as NO_GAME"
    assert tuple(re.findall(r'"([^"]+)"', listed.group(1))) == NO_GAME


def test_the_page_loads_its_files_from_the_root():
    # Under /games/<id>/ a relative address would ask the game for the page's own files, and the
    # import map's preact would be a second copy beside the modules' own.
    index = (STATIC / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"""(?:href|src)="\./""", index)
    assert '"./vendor/' not in index
