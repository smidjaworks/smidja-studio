"""Helpers the e2e tests share: seeding a project over HTTP, opening a stage, holding a render.

tests/e2e/ is a package, so this module is `e2e.conftest`; the fast suite's helpers
(`post_json`, the fakes) stay in tests/conftest.py and are imported from there.
The `page` fixture, with its `page.problems` check, is in tests/conftest.py too.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

import pytest
from conftest import (
    FakeComfyClient,
    get_json,
    post_json,
    render,
    save_animation,
    seed_prompts,
    until,
)
from PIL import Image, ImageFilter
from playwright.sync_api import expect

from asset_workbench.features.core.routes import static
from e2e.page_bundle import bundle

# Playwright's own is 5 s, which a page's first read can pass on a machine busy with other work. A
# check that holds never waits for it.
expect.set_options(timeout=10_000)


@pytest.fixture(scope="session")
def _bundled(tmp_path_factory) -> Path | None:
    """The page bundled once per worker (e2e/page_bundle.py), or None to serve its modules."""
    if os.environ.get("AW_TEST_BUNDLE") == "0":
        return None
    return bundle(tmp_path_factory.mktemp("page-bundle"))


@pytest.fixture(autouse=True)
def _serve_the_bundle(request, monkeypatch) -> None:
    """Every browser test loads the page bundled but the smoke set, which loads it module by
    module, as the app serves it."""
    if request.node.get_closest_marker("smoke"):
        return
    folder = request.getfixturevalue("_bundled")
    if folder is None:
        return
    one_by_one = static._static_file

    def bundled_first(url_path: str) -> Path | None:
        found = folder / url_path.lstrip("/")
        is_bundled = url_path.endswith(".js") and found.is_file()
        return found if is_bundled else one_by_one(url_path)

    monkeypatch.setattr(static, "_static_file", bundled_first)


def eventually(check, seconds: float = 10.0) -> None:
    """Wait for a plain Python condition (a file on disk, a box's size) to hold."""
    until(check, seconds)


def page_until(page, check, seconds: float = 10.0):
    """``check()``'s first truthy answer, waiting with the page's own timer in between, so the
    page's route handlers and timers run while the test waits (a ``time.sleep`` would hold them)."""
    end = time.monotonic() + seconds
    while True:
        if found := check():
            return found
        assert time.monotonic() < end, f"timed out after {seconds}s waiting for {check}"
        page.wait_for_timeout(50)


def open_shelf(page, tab: str):
    """The board's shelf on a tab (*add…* in the dock, unless it is open already): the shelf."""
    shelf = page.get_by_role("complementary", name="add to the board")
    if not shelf.count():
        page.get_by_role("toolbar", name="add to the board").get_by_role(
            "button", name="add…", exact=True
        ).click()
    shelf.get_by_role("tab", name=tab).click()
    return shelf


def board_until(base, check, board: str = "1"):
    """The board as the server keeps it, once ``check(doc)`` holds: the page sends a change a
    moment after it is made."""

    def held():
        doc = get_json(base, f"/board/boards/{board}.json")
        return doc if check(doc) else None

    return until(held, 10.0)


PICK_THUMBS = '.grid img[src*="/build/pick/thumb/"]'


# ---- seeding a project over HTTP --------------------------------------------


def render_runs(workbench, runs: int = 1, count: int = 8, anchor: str = "a deer") -> list[str]:
    """Seed prompts, queue the flux workflow `runs` times, and return every render's id."""
    seed_prompts(workbench, count, anchor)
    for _ in range(runs):
        post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [image["id"] for image in get_json(workbench.base, "/generate/images.json")["images"]]


def rendered(workbench) -> list[str]:
    """Eight prompts rendered once; the ids of the eight images."""
    return [image["id"] for image in render(workbench)]


def choose_pipeline(workbench, pipeline: str = "global:flux.json"):
    return post_json(workbench.base, "/generate/pipeline", {"pipeline": pipeline}, method="PUT")


@pytest.fixture()
def built(workbench):
    """Eight renders, three of them built into the frame set "deer-walk"."""
    ids = rendered(workbench)[:3]
    status, _ = post_json(
        workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"}
    )
    assert status == 200
    return workbench


def built_and_saved(workbench) -> None:
    ids = rendered(workbench)[:3]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200
    assert save_animation(workbench.base)[0] == 200


def painted_art(
    n: int, block: int = 8, blur: float = 1.0, background=(255, 255, 255, 255)
) -> Image.Image:
    """Pixel art as an image model paints it: blocks, soft at the edges, `n` varies the shades."""
    shades = [(30, 30, 30, 255), (190, 120, 60, 255), (240, 220, 190, 255)]
    art = Image.new("RGBA", (24, 24), background)
    for y in range(4, 20):
        for x in range(5, 19):
            art.putpixel((x, y), shades[(x * 7 + y * 3 + n) % 3])
    big = art.resize((24 * block, 24 * block), Image.Resampling.NEAREST)
    return big.filter(ImageFilter.GaussianBlur(blur))


def import_set(
    workbench, tmp_path: Path, make, count: int = 3, name: str = "deer", prefix: str = "walk"
) -> Path:
    """Write `count` images, `make(n)` each, to a folder and import it as the frame set `name`.
    Returns the frame set's folder."""
    folder = tmp_path / f"{name}-source"
    folder.mkdir()
    for n in range(count):
        make(n).save(folder / f"{prefix}_{n}.png")
    status, built_set = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": name},
    )
    assert status == 200, built_set
    return Path(built_set["path"]).parent


# ---- driving the page --------------------------------------------------------


def open_stage(page, workbench, stage: str) -> None:
    page.goto(f"{workbench.base}/?stage={stage}")


def pick_what_differs(page) -> None:
    """The pick page's suggestion by grouping: it opens on a set number of frames."""
    with page.expect_response("**/build/pick/group"):
        page.get_by_role("group", name="pick by").get_by_role("button", name="what differs").click()


def render_options(dialog):
    """A maker's render options (gaps canvas 2026-11-15, 5A), unfolded: the seeds, the source's
    seed, snap and the enhancer are in one fold, closed until asked."""
    head = dialog.get_by_role("button", name=re.compile("^render options"))
    if head.get_attribute("aria-expanded") != "true":
        head.click()
    return dialog.get_by_role("region", name="render options")


def reopen(page, name: str, said: str | re.Pattern = "Carry on") -> None:
    """A dialog that put renders on the line has closed and said so in a toast (make from canvas
    2026-11-15, 4A): its button, named for what waits there, opens the dialog again."""
    toast = page.locator(".toast", has_text=said)
    toast.get_by_role("button", name=name).click()


def open_assets(page, workbench, query: str = "state=all&sort=oldest") -> None:
    """The assets place, as the gallery step showed it by default: every state, in the order rendered."""
    page.goto(f"{workbench.base}/#/assets" + (f"?{query}" if query else ""))


def filter_group(page, name):
    """One group of the assets' filters panel, open; the panel is opened first when it is not."""
    panel = page.get_by_role("dialog", name="filters")
    if panel.count() == 0:
        page.get_by_role("button", name=re.compile("^filters")).click()
    group = panel.get_by_role("region", name=name, exact=True)
    head = group.locator(".fold-head")
    if head.get_attribute("aria-expanded") == "false":
        head.click()
    return group


# The build steps are places of their own (build places rethink canvas 2026-11-17): pick and edit
# show on the rail's edit, the sheet on sheet, the scene on layers; each is "on" while shown.
BUILD_PLACE = {"pick": "edit", "edit": "edit", "sheet": "sheet", "scene": "layers"}


def step(page, name):
    """One step in the stage rail, by its name; a build step's place on the rail."""
    if name in BUILD_PLACE:
        return page.locator(f".places .place-{BUILD_PLACE[name]}")
    return page.locator(".step").filter(
        has=page.locator(".step-name", has_text=re.compile(rf"^{name}$"))
    )


def open_tab(page):
    """The name on the frame place's tab that is open (editor tabs canvas 2026-12-22): the set open on
    edit and layers, the sheet on the sheet place."""
    return page.locator(".set-tabs .run-tab.on .rt-name")


def open_set_tab(page, name: str) -> None:
    """Open the frame set `name` in the frame place shown: its tab, or "open a set ▾" for one with none."""
    tabs = page.get_by_role("toolbar", name="open frame sets")
    tab = tabs.locator(".run-tab").filter(
        has=page.locator(".rt-name", has_text=re.compile(f"^{re.escape(name)}$"))
    )
    if tab.count():
        tab.locator(".rt-open").click()
    else:
        tabs.get_by_role("button", name="open a set").click()
        page.get_by_role("menuitem", name=re.compile(f"^{re.escape(name)}( |$)")).click()
    expect(open_tab(page)).to_have_text(name)


def pick_on_filmstrip(page, n: int) -> None:
    """Choose the gallery's n-th picture for the filmstrip's selected row, through the picker dialog."""
    page.locator(".source-choose").get_by_role("button").click()
    dialog = page.get_by_role("dialog", name=re.compile("^choose"))
    dialog.locator(".ptile-pick").nth(n).click()
    expect(dialog).to_have_count(0)


def settle(page):
    """Wait out a drawer's slide-in, a sheet's rise and any transition (the dock moving above the
    board's chat), which move boxes while they run."""
    page.wait_for_function(
        "document.getAnimations().every(a => a instanceof CSSAnimation"
        " && !['rail-in', 'sheet-in', 'chat-rise'].includes(a.animationName))"
    )


def drag_out(page, inside, onto) -> None:
    """Press on `inside` and let go on the top left corner of `onto`, the box round it: what a
    selection of text that runs off its box does. To the browser that is a click of `onto`."""
    inside.hover()
    page.mouse.down()
    box = onto.bounding_box()
    page.mouse.move(box["x"] + 5, box["y"] + 5, steps=4)
    page.mouse.up()


def open_jobs(page):
    """The jobs page (#/jobs), opened from the title bar's pill: every job, one table."""
    jobs = page.locator(".jobs-page")
    if jobs.count() == 0:
        page.locator(".jobs-pill").click()
    expect(jobs).to_be_visible()
    return jobs


def job_button(row, name, exact=False):
    """A job row's button on the jobs page: behind the row's ⋯ (TODO canvas 2026-12-19, JG), its
    menu opened (left open when it already is) and the item named. Another row's open menu is
    closed first: it lies over the rows under it. `exact` names the item by its label alone: its
    description, a second line, is part of its name too."""
    page = row.page
    more = row.get_by_role("button", name="more", exact=True)
    if more.get_attribute("aria-expanded") != "true":
        opened = page.locator(".jobs-page .jstrip .icon-btn[aria-expanded=true]")
        if opened.count():
            opened.click()
        more.click()
    if not exact:
        return page.get_by_role("menuitem", name=name)
    label = page.locator(".dd-label", has_text=re.compile("^" + re.escape(name) + "$"))
    return page.get_by_role("menuitem").filter(has=label)


def close_jobs(page):
    """Escape leaves the jobs page, back to the place it was opened from."""
    page.keyboard.press("Escape")
    expect(page.locator(".jobs-page")).to_have_count(0)


def open_activity(page):
    """The history bar (the code's activity rail) is closed until the title bar's button opens it."""
    page.get_by_role("button", name=re.compile(r"^history")).click()
    expect(page.locator(".rail")).to_be_visible()
    settle(page)


def hold_comfy(workbench, at: int | None = 2):
    """Make ComfyUI stop at its `at`-th image (the first call, when None) until released.
    Returns (reached, release): wait on `reached`, set `release` to go on."""
    reached, release = threading.Event(), threading.Event()

    def hold(n):
        if (at is None and not reached.is_set()) or n == at:
            reached.set()
            release.wait(20)

    workbench.fakes.comfy = lambda: FakeComfyClient(on_wait=hold)
    return reached, release


def hold_the_refine_render(workbench):
    """Hold the first render a refine round makes until released; describing is left alone."""
    return hold_comfy(workbench, at=None)


# ---- refining a prompt -------------------------------------------------------


class Proposes:
    """A writer that answers the improve step with a fixed proposal."""

    def complete(self, messages):
        return json.dumps(
            {
                "prompt": "a sprite variation 1, forest-green cloak",
                "reason": "the cloak was teal",
                "lines": [
                    {"label": "palette", "verdict": "differs"},
                    {"label": "style", "verdict": "matches"},
                ],
            }
        )


def open_refine(workbench, page):
    rendered(workbench)
    workbench.fakes.llm = Proposes
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="refine this prompt").first.click()
    panel = page.get_by_role("dialog", name="refine a prompt")
    expect(panel.get_by_role("button", name="start round 1")).to_be_disabled()
    panel.get_by_label("what you want").fill("a deer with a forest-green cloak")
    return panel


# The game a window shows: its name, first in the title bar's middle (app/game_menu.tsx).
def shown_game(page):
    return page.locator(".title-bar .game-crumb-name")


def game_menu_item(page, name: str | re.Pattern) -> None:
    page.locator(".title-bar .game-crumb > button").click()
    page.get_by_role("menuitem", name=name).click()


# Another game, in this window: chosen from the game's menu, then *this window* in the question.
def switch_game(page, name: str) -> None:
    game_menu_item(page, re.compile("^" + re.escape(name)))
    page.get_by_role("dialog", name=f"open {name}").get_by_role(
        "button", name="this window"
    ).click()
