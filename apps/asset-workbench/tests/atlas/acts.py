"""Small steps a state takes on the page before it is frozen, composed in states.py.

Each returns an `Act`, a function of the page, so a state reads as what a person does:
`chain(button("this set"), item("rename set"))`.
"""

from __future__ import annotations

import json
import re
import tempfile
from collections.abc import Callable
from pathlib import Path

from conftest import SAMPLES, FakeComfyClient, get_json, post_json, until
from e2e.conftest import painted_art
from playwright.sync_api import Locator, Page

WRITTEN_PROMPT = (
    "The same small fox girl with orange hair and a teal scarf, standing as before. Her right hand"
    " holds a plain wooden staff as tall as she is, upright, its foot on the ground. Pixel art, clean"
    " outline, white background."
)

Act = Callable[[Page], None]
Name = str | re.Pattern[str]


def _scope(page: Page, within: str | None) -> Page | Locator:
    return page.locator(within).first if within else page


def chain(*acts: Act) -> Act:
    def run(page: Page) -> None:
        for act in acts:
            act(page)
            page.wait_for_timeout(250)

    return run


def click(selector: str, nth: int = 0, **options) -> Act:
    return lambda page: page.locator(selector).nth(nth).click(**options)


def hover(selector: str) -> Act:
    return lambda page: page.locator(selector).first.hover()


def dblclick(selector: str) -> Act:
    return lambda page: page.locator(selector).first.dblclick()


def rclick(selector: str, nth: int = 0, has_text: str | None = None) -> Act:
    def run(page: Page) -> None:
        found = page.locator(selector, has_text=has_text) if has_text else page.locator(selector)
        found.nth(nth).click(button="right")

    return run


def rclick_at(selector: str, x: int, y: int) -> Act:
    return lambda page: page.locator(selector).first.click(
        button="right", position={"x": x, "y": y}
    )


def button(name: Name, within: str | None = None, exact: bool = False) -> Act:
    return lambda page: (
        _scope(page, within).get_by_role("button", name=name, exact=exact).first.click()
    )


def item(name: Name) -> Act:
    """A menu's item: the menu is open (a ContextMenu answers mousedown as well as click)."""
    return lambda page: page.get_by_role("menuitem", name=name).first.click()


def tab(name: Name, within: str | None = None) -> Act:
    return lambda page: (
        _scope(page, within)
        .get_by_role("tab", name=name, exact=isinstance(name, str))
        .first.click()
    )


def segment(group: str, name: Name) -> Act:
    return lambda page: (
        page.get_by_role("group", name=group).get_by_role("button", name=name).first.click()
    )


def key(keys: str) -> Act:
    return lambda page: page.keyboard.press(keys)


def fill(label: str, text: str) -> Act:
    return lambda page: page.get_by_label(label).first.fill(text)


def wait(selector: str) -> Act:
    return lambda page: page.locator(selector).first.wait_for()


def select_tiles(selector: str, count: int) -> Act:
    def run(page: Page) -> None:
        for n in range(count):
            # Sent to the tile, not to a point on the screen: a tile under the pointer grows its
            # buttons and the gallery scrolls, so a forced click by position can land on another.
            page.locator(selector).nth(n).dispatch_event(
                "click", {"ctrlKey": n > 0, "bubbles": True}
            )

    return run


def evaluate(script: str) -> Act:
    return lambda page: page.evaluate(script)


def frame_set(name: str) -> Act:
    """Make the frame set `name` the open one: its tab, or "open a set ▾" for one with no tab."""

    def run(page: Page) -> None:
        tabs = page.get_by_role("toolbar", name="open frame sets")
        tab = tabs.locator(".run-tab").filter(
            has=page.locator(".rt-name", has_text=re.compile(f"^{re.escape(name)}$"))
        )
        if tab.count():
            tab.locator(".rt-open").click()
            return
        tabs.get_by_role("button", name="open a set").click()
        page.get_by_role("menuitem", name=re.compile(f"^{re.escape(name)}( |$)")).first.click()

    return run


def magenta_set(page: Page) -> None:
    """A set of one frame on the magenta a model paints, imported and open. It joins the game's
    sets, so a state that takes it comes after the others."""
    folder = Path(tempfile.mkdtemp(prefix="on-magenta-"))
    painted_art(0, block=16, background=(254, 51, 229, 255)).save(folder / "idle_0.png")
    source = {"source": "folder", "path": str(folder), "name": "on-magenta"}
    status, answer = post_json(page.url.split("/#")[0], "/build/frames/import", source)
    assert status == 200, answer
    page.reload()


def old_way_set(page: Page) -> None:
    """A set of its own made from the open one by a background removal, as they were made before
    versions, open on the sheet place and offered a fold; hand work on it no version keeps, so the
    fold asks."""
    base = page.url.split("/#")[0]
    source = get_json(base, "/build/state.json")["active"]
    knobs = {"method": "smooth", "color": "#fe33e5"}
    asked = {"op": "remove-background", "knobs": knobs, "into": "set", "name": f"{source}-nobg"}
    for path, body in (
        ("/build/frames/derive", asked),
        ("/build/edit/work", {"frames": {"0": {"key": knobs}}}),
    ):
        status, answer = post_json(base, path, body)
        assert status == 200, answer
    page.goto(f"{base}/#/projects/sheet/pack")
    page.reload()
    page.locator(".fold-band").wait_for()


def writes(page: Page) -> None:
    """What the edit pipeline's enhancer answers from now on."""
    FakeComfyClient.answer = json.dumps({"edit_instruction": WRITTEN_PROMPT})


def open_edited(page: Page) -> None:
    """The newest edit, opened on its page once it has rendered."""
    base = page.url.split("/#")[0]

    def edited() -> list[str]:
        images = get_json(base, "/generate/images.json")["images"]
        return [one["id"] for one in images if "edited" in (one.get("tags") or [])]

    page.goto(f"{base}/#/assets?state=all&item={until(edited, 30)[-1]}")
    page.locator(".lbx-folds").first.wait_for()


def _listed_also(path: str, field: str, extra: dict[str, object]) -> Act:
    """The listing at ``path`` answered with ``extra`` added to its ``field``, the page read again:
    what the server says of a thing it cannot make here (a folder made on another system). The
    answer stays so for the rest of the page's states, so such a state comes last of its scene."""

    def run(page: Page) -> None:
        def answer(route) -> None:  # noqa: ANN001 -- playwright's Route
            response = route.fetch()
            body = response.json()
            body[field] = [*body[field], extra]
            route.fulfill(response=response, json=body)

        page.route(f"**{path}", answer)
        page.reload()

    return run


# A listed game whose folder is not found here: made on another system, its path that one's.
MISSING_GAME = {
    "id": "elsewhere",
    "label": "hero",
    "path": "/home/me/games/hero",
    "output_root": "/home/me/games/hero/out",
    "created": "2026-12-01T10:00:00",
    "last_opened": "2026-12-10T10:00:00",
    "is_open": False,
    "is_active": False,
    "missing": True,
}
# A footage folder of the open game that is not found here.
MISSING_FOOTAGE = {
    "id": "elsewhere",
    "label": "run-cycle",
    "path": "D:/footage/run-cycle",
    "output_root": "D:/footage/run-cycle/out",
    "sets": 1,
    "used": 0,
    "missing": True,
}


def cloud_host(page: Page) -> None:
    """A second ComfyUI saved, *cloud*, that the tab's pipeline runs on. It stays saved, so a state
    that takes it comes after the others."""
    base = page.url.split("/#")[0]
    hosts = get_json(base, "/settings.json")["comfy_hosts"]
    if len(hosts) == 1:
        first = f"/settings/comfy-hosts/{hosts[0]['id']}"
        assert post_json(base, first, {"name": "this PC"}, method="PUT")[0] == 200
        cloud = {"name": "cloud", "url": "https://cloud.comfy.org"}
        status, answer = post_json(base, "/settings/comfy-hosts", cloud)
        assert status == 200, answer
        runs_on = {"ref": "global:flux.json", "host": answer["comfy_hosts"][-1]["id"]}
        assert post_json(base, "/generate/workflows/host", runs_on, method="PUT")[0] == 200
    page.reload()


def open_params(page: Page) -> None:
    """The render step's optional parameters unfolded; a fold left open stays so over a reload."""
    head = page.get_by_role("region", name="optional parameters").locator(".fold-head")
    head.wait_for()
    if head.get_attribute("aria-expanded") != "true":
        head.click()


def song_pipeline(page: Page) -> None:
    """The tab's pipeline a song's, ACE-Step's workflow as ComfyUI saves it. It stays chosen, so a
    state that takes it comes after the others."""
    base = page.url.split("/#")[0]
    source = SAMPLES / "workflows" / "audio_ace_step_1_5_text_to_song.json"
    body = {"path": str(source), "scope": "project"}
    assert post_json(base, "/generate/import", body)[0] in (200, 409)
    chosen = {"pipeline": f"project:{source.name}"}
    assert post_json(base, "/generate/pipeline", chosen, method="PUT")[0] == 200
    page.reload()


def cloud_down(page: Page) -> None:
    """The cloud not answering, as the page is told; it stays so for the page's later states."""

    def answer(route) -> None:  # noqa: ANN001 -- playwright's Route
        response = route.fetch()
        body = response.json()
        cloud = next(host for host in body["hosts"] if host["name"] == "cloud")
        why = {
            "code": "upstream.comfy",
            "message": "connection refused",
            "params": {},
            "errors": [],
        }
        cloud["health"] = {"ok": False, "host": cloud["url"], "error": why, "ms": 12}
        route.fulfill(response=response, json=body)

    page.route("**/comfy/hosts", answer)
    cloud_host(page)


def missing_game(page: Page) -> None:
    """The landing page with a listed game whose folder is not found here (its missing card)."""
    _listed_also("/projects.json", "entries", MISSING_GAME)(page)
    page.locator(".proj-card.missing").wait_for()


def missing_footage(page: Page) -> None:
    """The game's sources with a footage folder not found here (its missing row)."""
    _listed_also("/sources.json", "sources", MISSING_FOOTAGE)(page)
    page.locator(".list-row.missing").wait_for()


def still_measuring(act: Act) -> Act:
    """`act`, with the frame sets it reads still being measured, a third of the way."""
    count = {"label": "measuring frames", "phase": None, "done": 412, "total": 1240, "items": []}

    def run(page: Page) -> None:
        page.unroute("**/build/state.json*")
        page.route("**/build/state.json*", lambda route: None)
        page.route("**/progress/*", lambda route: route.fulfill(json={**count, "elapsed_ms": 5200}))
        act(page)
        page.locator(".boot-note, .loading-note").filter(has_text="412").first.wait_for()

    return run
