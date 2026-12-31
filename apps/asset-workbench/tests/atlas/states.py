"""What the atlas holds: each state a place, a route and what to do there before it is frozen.

A state's `id` is its board's file name on the canvas, `page` the canvas page it sits on, `scene`
the game under it (landing: no game open; empty: a new game; filled: tests/atlas/seed.py; godot:
a game in a Godot project). A route
may name the filled scene's ids: {area} (the level), {quest}, {item} (the first render).
Adding a state is a line here; `act` drives the page (acts.py) once the route has loaded.
"""

from __future__ import annotations

import json
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from conftest import SRC, get_json, open_section, post_json
from e2e.conftest import open_activity, open_jobs
from playwright.sync_api import Page

from atlas.acts import (
    Act,
    button,
    chain,
    click,
    cloud_down,
    cloud_host,
    dblclick,
    evaluate,
    frame_set,
    hover,
    item,
    key,
    magenta_set,
    missing_footage,
    missing_game,
    old_way_set,
    open_edited,
    open_params,
    rclick,
    rclick_at,
    segment,
    select_tiles,
    song_pipeline,
    still_measuring,
    tab,
    wait,
    writes,
)
from atlas.effects import effects_down, makes, model_missing, redoes
from atlas.voices import recording_fails, records, server_down


def section(name: str) -> Act:
    """One of edit's panel tabs, wherever its dock left it (a tab shown alone hides the rest)."""
    return lambda page: open_section(page.locator("body"), name)


@dataclass(frozen=True)
class State:
    id: str
    page: str
    title: str
    route: str
    scene: str = "filled"
    theme: str = "dusk"
    act: Act | None = None


def s(
    id: str, page: str, title: str, route: str, act: Act | None = None, scene: str = "filled"
) -> State:
    return State(id, page, title, route, scene=scene, act=act)


NAV = json.loads((SRC / "ui/static/lib/nav.json").read_text("utf-8"))
PLACES = [(entry["id"], entry["path"]) for entry in NAV]
SETTINGS = [
    "connections", "comfyui", "llm", "voice_server", "model_prompts", "models", "library", "gallery",
    "sound", "programs", "window", "appearance", "palettes", "features", "keys", "behaviour", "log", "updates",
    "about",
]  # fmt: skip
TITLES = {"sound": "playback"}  # a section whose id is not its name


def _places() -> list[State]:
    states = []
    for place, route in PLACES:
        if place == "sound":  # it has a scene of its own (VOICES, EFFECTS)
            continue
        for scene in ("empty", "filled"):
            states.append(State(f"{place}-{scene}", place, f"{place} · {scene}", route, scene))
        for theme in ("light", "dark"):
            title = f"{place} · {theme}"
            states.append(State(f"{place}-{theme}", "themes", title, route, theme=theme))
    return states


def _settings() -> list[State]:
    return [
        *(
            s(f"settings-{name}", "settings", f"settings › {TITLES.get(name, name)}", f"#/settings/{name}")
            for name in SETTINGS
        ),
        # The saved hosts' and connections' menu and dialogs (canvas Fn4GGNfo, H1).
        s("settings-comfyui-host-menu", "settings", "settings › comfyui › a host's ⋯",
          "#/settings/comfyui", button(re.compile("^more for"))),
        s("settings-comfyui-add-host", "settings", "settings › comfyui › add a host",
          "#/settings/comfyui", button("add a host…")),
        s("settings-comfyui-backdrop", "settings", "settings › comfyui › the background colours",
          "#/settings/comfyui", click('.set-row [role="combobox"][aria-label="background colour for sprites"]')),
        s("settings-llm-add-connection", "settings", "settings › llm › add a connection",
          "#/settings/llm", button("add a connection…")),
    ]  # fmt: skip


TOASTS = """async () => {
  const { render, h } = await import("/vendor/preact.module.js");
  const { BannerProvider, useBanner } = await import("/ui/banner.js");
  const box = document.createElement("div");
  document.body.append(box);
  let toaster;
  function Probe() { toaster = useBanner(); return null; }
  render(h(BannerProvider, null, h(Probe, null)), box);
  await new Promise((done) => setTimeout(done, 50));
  toaster.done("copied 3 renders");
  toaster.warn("ComfyUI is slow to answer");
  toaster.error(new Error("could not reach ComfyUI at 127.0.0.1:8188: connection refused. Is it running?"));
}"""

WORKING = TOASTS.replace(
    'toaster.done("copied 3 renders");\n  toaster.warn("ComfyUI is slow to answer");\n'
    '  toaster.error(new Error("could not reach ComfyUI at 127.0.0.1:8188: connection refused. Is it running?"));',
    'toaster.working("picking frames from seed 0", { progress: 34, detail: "decoding the video · 124 of ~360 frames",'
    ' link: { label: "jobs →", onClick() {} }, action: { label: "stop", onClick() {} } });\n  toaster.working("opening deer-walk…");',
)

GAME_MENU = click(".title-bar .game-crumb > button")


def listed(*names: str) -> Act:
    """Games put on the list (a folder each, made once), and the page read again to show them."""

    def run(page: Page) -> None:
        address = urlsplit(page.url)
        base = f"{address.scheme}://{address.netloc}"
        paths = {entry["path"] for entry in get_json(base, "/projects.json")["entries"]}
        for name in names:
            folder = Path(tempfile.gettempdir()) / "atlas-games" / name
            folder.mkdir(parents=True, exist_ok=True)
            if folder.as_posix() not in paths and str(folder) not in paths:
                post_json(base, "/projects/add", {"path": str(folder)})
        page.reload()
        page.locator(".shell, .landing, #app > *").first.wait_for()

    return run


GAMES = listed("forest", "meadow")
CARD_MENU = chain(GAMES, rclick(".proj-card", has_text="forest"))

SHELL = [
    s("shell-palette", "shell", "command palette", "#/board", key("Control+k")),
    s("shell-palette-commands", "shell", "command palette › commands", "#/board",
      chain(key("Control+k"), lambda page: page.keyboard.type(">mirror"))),
    s("shell-guide-drawer", "shell", "the guide drawer", "#/board", key("F1")),
    s("shell-status", "shell", "status", "#/board", button(re.compile("^ComfyUI"), within=".status-bar")),
    s("shell-search", "shell", "the title bar's search › the palette", "#/board",
      button("search or run a command", within=".title-bar")),
    s("shell-jobs-page", "shell", "jobs page", "#/projects/generate", open_jobs),
    s("shell-history", "shell", "history bar", "#/projects/generate", open_activity),
    s("shell-game-menu", "shell", "this game menu", "#/board", GAME_MENU),
    s("shell-game-window", "shell", "another game › where it opens", "#/board",
      chain(listed("meadow"), GAME_MENU, item(re.compile("^meadow")))),
    s("shell-game-sources", "shell", "the game's sources", "#/board", chain(GAME_MENU, item(re.compile("^sources")))),
    s("shell-open-folder", "shell", "open a folder", "#/board",
      chain(GAME_MENU, item(re.compile("open a folder")))),
    s("shell-experimental", "shell", "experimental menu", "#/levels",
      button("experimental", within=".page-head")),
    s("shell-toasts", "shell", "toasts", "#/board", evaluate(TOASTS)),
    s("shell-toasts-working", "shell", "toasts › work running", "#/board", evaluate(WORKING)),
    s("landing-from-idea", "shell", "landing › from an idea", "#/",
      button(re.compile("from an idea")), scene="landing"),
    s("landing-from-footage", "shell", "landing › from footage", "#/",
      button(re.compile("from footage")), scene="landing"),
    s("landing-games", "shell", "the games page › games listed", "#/", GAMES, scene="landing"),
    s("landing-game-card-menu", "shell", "the games page › a card's menu", "#/", CARD_MENU, scene="landing"),
    s("landing-game-remove", "shell", "the games page › remove from the list", "#/",
      chain(CARD_MENU, item(re.compile("^remove from the list"))), scene="landing"),
]  # fmt: skip

DOCK = ".bd-dock"


def shelf_tab(name):
    """The board's shelf (the dock's *add…*), on one of its tabs."""
    return chain(
        button("add…", within=DOCK),
        lambda page: page.locator(".shelf").get_by_role("tab", name=name).click(),
    )


GROUP_MENU = rclick(".bd-group-title", has_text="the fox girl")
CHAT = button(re.compile("talk to the board"), within=DOCK)

BOARD = [
    s("board-list-folded", "board", "list folded", "#/board", key("Alt+1")),
    s("board-selection", "board", "two things selected", "#/board",
      chain(click('[data-id="n2"]'), click('[data-id="n3"]', modifiers=["Shift"]))),
    s("board-menu", "board", "the board's menu", "#/board", rclick_at(".bd-stage", 1000, 420)),
    s("board-note-menu", "board", "a note's menu", "#/board", rclick('[data-id="n2"]')),
    s("board-picture-menu", "board", "a picture's menu", "#/board", rclick('[data-id="fox"]')),
    s("board-group-menu", "board", "a group's menu", "#/board", GROUP_MENU),
    s("board-edge-menu", "board", "a relation's menu", "#/board", rclick(".bd-edge-label")),
    s("board-tab-menu", "board", "a board tab's menu", "#/board", rclick(".bd-tabs .run-tab .rt-open")),
    s("board-chat", "board", "talk to the board", "#/board", CHAT),
    s("board-chat-pinned", "board", "the chat pinned", "#/board", chain(CHAT, button("pin the chat"))),
    s("board-make-menu", "board", "make from the board…", "#/board", click(".bd-handoff")),
    s("board-prompts", "board", "prompts from the board", "#/board",
      chain(click(".bd-handoff"), item(re.compile("^prompts…")))),
    s("board-add-to-catalog", "board", "add to the catalog", "#/board",
      chain(GROUP_MENU, item(re.compile("^add to the catalog")))),
    s("board-save-palette", "board", "save as a palette", "#/board",
      chain(GROUP_MENU, item(re.compile("^save as palette…")))),
    s("board-move-to", "board", "move to another board", "#/board",
      chain(GROUP_MENU, item(re.compile("^move to board…")))),
    s("board-export", "board", "export the board", "#/board", button("export…", within=".page-head")),
    s("board-new-page", "board", "a page", "#/board",
      lambda page: page.get_by_role("toolbar", name="add to the board").get_by_role("button", name="page", exact=True).click()),
    s("board-colours", "board", "a swatch's colours", "#/board", button(re.compile("^colours"), within=DOCK)),
    s("board-colour-picker", "board", "a colour", "#/board",
      chain(button(re.compile("^colours"), within=DOCK), button("add a colour"), item("a new colour…"))),
    s("board-pictures", "board", "the shelf · pictures", "#/board", shelf_tab("pictures")),
    s("board-animations", "board", "the shelf · animations", "#/board", shelf_tab("animations")),
    s("board-sound", "board", "the shelf · sounds", "#/board", shelf_tab("sounds")),
    s("board-character", "board", "the shelf · characters", "#/board", shelf_tab("characters")),
    s("board-recolour", "board", "recolour a picture", "#/board",
      chain(rclick('[data-id="fox"]'), item(re.compile("^recolour")))),
    s("board-character-menu", "board", "a character card's menu", "#/board",
      chain(shelf_tab("characters"), lambda page: page.locator(".bd-cast-tile").filter(has_text="Old Tinker").click(),
            button("close", within=".shelf"), rclick(".bd-char-card"))),
]  # fmt: skip

RECIPES = [
    s("recipes-open", "recipes", "a recipe", "#/recipes", click(".rc-start .list-row")),
    s("recipes-step", "recipes", "a recipe's step", "#/recipes",
      chain(click(".rc-start .list-row"), click(".stepper .step", nth=1))),
    s("recipes-new-run", "recipes", "new run", "#/recipes",
      chain(click(".rc-start .list-row"), button("new run", exact=True))),
]  # fmt: skip

GEN = "#/projects/generate"
GENERATE = [
    s("generate-pipeline", "generate", "step › pipeline", f"{GEN}/pipeline"),
    s("generate-prompts", "generate", "step › prompts", f"{GEN}/prompts"),
    s("generate-render", "generate", "step › render", f"{GEN}/render"),
    s("generate-choose-pipeline", "generate", "choose a pipeline", f"{GEN}/pipeline", button("change pipeline")),
    s("generate-new-tab", "generate", "new tab", f"{GEN}/prompts", button(re.compile("^new tab"))),
    s("generate-tab-menu", "generate", "a tab's menu", f"{GEN}/prompts", rclick(".run-tab.on .rt-open")),
    s("generate-tab-rename", "generate", "rename a tab", f"{GEN}/prompts", dblclick(".run-tab.on .rt-open")),
    s("generate-own-prompts", "generate", "add your own prompts", f"{GEN}/prompts", button("my own")),
    s("generate-saved-prompts", "generate", "saved prompts", f"{GEN}/prompts", button(re.compile(r"^saved prompts"))),
    s("generate-refine", "generate", "refine a prompt", f"{GEN}/prompts", button("refine this prompt")),
    s("generate-rewrite", "generate", "rewrite a prompt", f"{GEN}/prompts",
      lambda page: page.locator(".prow").nth(1).get_by_title("rewrite this prompt").click()),
    s("generate-backdrop", "generate", "step › render, the background colours", f"{GEN}/render",
      click('.render-knobs [role="combobox"][aria-label="background"]')),
    s("generate-palette", "generate", "the palette fold", f"{GEN}/render", button(re.compile(r"^palette\s"))),
]  # fmt: skip

ASSETS_ALL = "#/assets?state=all"
STILLS = "#/assets?state=all&kind=still"
TILE_MENU = rclick(".gallery-tile")
VIEWER = f"{ASSETS_ALL}&item={{item}}"
MORE = button("more actions", within=".pic-head")
ASSETS = [
    s("assets-kept", "assets", "kept", "#/assets?state=kept"),
    s("assets-by-prompt", "assets", "by prompt", ASSETS_ALL, segment("layout", "by prompt")),
    s("assets-clips", "assets", "clips", f"{ASSETS_ALL}&kind=clip"),
    s("assets-framesets", "assets", "frame sets", f"{ASSETS_ALL}&kind=frameset"),
    s("assets-sheets", "assets", "sheets", f"{ASSETS_ALL}&kind=sheet"),
    s("assets-animations", "assets", "animations", f"{ASSETS_ALL}&kind=animation"),
    s("assets-viewer", "assets", "image details", VIEWER),
    s("assets-viewer-folds", "assets", "image details › metadata, prompt and parameters open", VIEWER,
      chain(click(".lbx-fold-metadata .fold-head"), click(".lbx-fold-prompt .fold-head"), click(".lbx-fold-parameters .fold-head"))),
    s("assets-viewer-history", "assets", "image details › history", VIEWER, tab("history")),
    s("assets-viewer-made-from", "assets", "image details › made from", VIEWER, tab("made from")),
    s("assets-viewer-more", "assets", "image details › more like this", VIEWER, tab("more like this")),
    s("assets-viewer-menu", "assets", "image details › menu", VIEWER, MORE),
    s("assets-character-first", "assets", "image details › sides and moves, as a character first", VIEWER,
      button("sides and moves…")),
    s("assets-colours", "assets", "image details › colours", f"{VIEWER}&view=colours", wait(".colour-row")),
    s("assets-review", "assets", "review", "#/assets?state=to_review&review=1"),
    s("assets-tile-menu", "assets", "a tile's menu", STILLS, TILE_MENU),
    s("assets-selection-menu", "assets", "the menu on three selected", STILLS,
      chain(select_tiles(".gallery-tile .thumb img", 3), rclick(".gallery-tile"))),
    s("assets-add-to-catalog", "assets", "add to the catalog", STILLS, chain(TILE_MENU, item(re.compile("^add to the catalog")))),
    s("assets-ask-bar", "assets", "edit in the bar", STILLS, chain(TILE_MENU, item(re.compile("^edit$")))),
    s("assets-ask-how", "assets", "edit in the bar › how it renders", STILLS,
      chain(TILE_MENU, item(re.compile("^edit$")), button(re.compile("·"), within=".ask"), button(re.compile("more$"), within=".ask-how"))),
    s("assets-ask-peek", "assets", "edit in the bar › the prompt read", STILLS,
      chain(TILE_MENU, item(re.compile("^edit$")), hover(".says-whole"), wait(".ask-peek p"))),
    s("assets-ask-prompt", "assets", "edit in the bar › the whole prompt", STILLS,
      chain(TILE_MENU, item(re.compile("^edit$")), click(".says-whole"))),
    s("assets-ask-match", "assets", "two matched in the bar", STILLS,
      chain(select_tiles(".gallery-tile .thumb img", 2), button("more", within=".bulk", exact=True), item(re.compile("^match size")))),
    s("assets-selected", "assets", "three selected", STILLS, select_tiles(".gallery-tile .thumb img", 3)),
    s("assets-compare", "assets", "compare", STILLS,
      chain(select_tiles(".gallery-tile .thumb img", 3), button("more", within=".bulk", exact=True), item(re.compile("^compare")))),
    s("assets-export", "assets", "export images", STILLS,
      chain(select_tiles(".gallery-tile .thumb img", 3), button(re.compile(r"^export \d")))),
    s("assets-export-contact", "assets", "export a contact sheet", STILLS,
      chain(select_tiles(".gallery-tile .thumb img", 3), button(re.compile(r"^export \d")), item(re.compile("^contact sheet")))),
    s("assets-export-line-up", "assets", "export a contact sheet › one scale", STILLS,
      chain(select_tiles(".gallery-tile .thumb img", 3), button(re.compile(r"^export \d")), item(re.compile("^contact sheet")),
            segment("layout", "one scale"), wait(".form-rows-list .dt-text")), scene="cut-outs"),
    s("assets-build-sprites", "assets", "a frame set in the bar", STILLS,
      chain(select_tiles(".gallery-tile .thumb img", 4), button(re.compile("build sprites")))),
    s("assets-build-sheet", "assets", "build sprites, other ways", STILLS,
      chain(select_tiles(".gallery-tile .thumb img", 4), button(re.compile("build sprites")), button("other ways…"))),
    s("assets-remove", "assets", "remove a render", VIEWER, key("Delete")),
    s("assets-filters", "assets", "filters", ASSETS_ALL, button(re.compile("^filters"))),
    s("assets-save-search", "assets", "save this search", ASSETS_ALL,
      chain(lambda page: page.get_by_role("button", name="saved", exact=True).click(force=True),
            lambda page: page.get_by_role("menuitem", name=re.compile("^save this search")).first.click(force=True))),
    s("assets-show", "assets", "what the tiles show", ASSETS_ALL, button(re.compile("^show"))),
    s("assets-set-menu", "assets", "a frame set's menu", f"{ASSETS_ALL}&kind=frameset",
      button(re.compile("^deer-walk: make from it"))),
    s("assets-set-frames", "assets", "a set's frames", f"{ASSETS_ALL}&kind=frameset",
      chain(button(re.compile("^deer-walk: make from it")), item("show frames"))),
    s("assets-sets-by-character", "assets", "sets by character", f"{ASSETS_ALL}&kind=frameset",
      segment("layout", "by character")),
    s("assets-clip-viewer", "assets", "a clip", f"{ASSETS_ALL}&kind=clip",
      click(".gallery-tile .thumb img")),
    # The players as item 12 sized them (TODO canvas 2026-12-19, t12a, t12b): the clip's player as
    # wide as the clip with zoom on its corner, the track's player and song in one reading width.
    s("assets-clip-player", "assets", "a clip in the viewer: its player and volume", f"{ASSETS_ALL}&kind=clip",
      chain(dblclick(".gallery-tile .thumb img"), wait(".clip-player .volume-ctl"))),
    s("assets-track-viewer", "assets", "a track in the viewer", f"{ASSETS_ALL}&item={{track}}",
      wait(".track-player .volume-ctl")),
    # The details pane and the details view (desktop look canvas 2026-12-04, row L). The view is
    # remembered, so these come last: what follows opens the picture editor, which has no view.
    s("assets-pane", "assets", "the details pane", ASSETS_ALL, chain(click(".stage-title"), key("ArrowRight"))),
    s("assets-details", "assets", "details view", ASSETS_ALL, segment("view", "details")),
    s("assets-details-selected", "assets", "details view, three selected", ASSETS_ALL,
      chain(segment("view", "details"), select_tiles(".dt-row td.dt-col-seed", 3))),
]  # fmt: skip

# The picture editor, which leaves a one-picture set current behind it.
EDITOR = [
    s("assets-editor", "assets", "the picture editor", "#/assets?edit={item}"),
    s(
        "assets-match-size",
        "assets",
        "match size",
        "#/assets?edit={item}",
        button(re.compile("^match size to"), within=".single-bar"),
    ),
]

PROMPTS = [
    s("prompts-styles", "prompts", "styles", "#/prompts", segment("what to show", re.compile("^styles"))),
    s("prompts-copy", "prompts", "copy from another game", "#/prompts",
      chain(listed("meadow"), button(re.compile("^copy from another game")))),
]  # fmt: skip

THIS_SET = button("this set")
EDIT = "#/projects/edit/edit"
EDIT_STATES = [
    s("edit-pick", "edit", "pick", "#/projects/edit/pick"),
    s("edit-pick-differs", "edit", "pick by what differs", "#/projects/edit/pick", button("what differs")),
    s("edit-pick-viewer", "edit", "view the picks", "#/projects/edit/pick", button("view…", within=".picks-tray")),
    s("edit-pick-frame-menu", "edit", "a frame's menu (pick)", "#/projects/edit/pick", rclick(".grid > div", nth=1)),
    s("edit-this-set", "edit", "this set menu", EDIT, THIS_SET),
    s("edit-import-menu", "edit", "import menu", EDIT, button("+ import…")),
    s("edit-import-frames", "edit", "import frames", EDIT, chain(button("+ import…"), item("from a video"))),
    s("edit-rename-set", "edit", "rename the set", EDIT, chain(THIS_SET, item(re.compile("^rename set")))),
    s("edit-mirrored", "edit", "a mirrored copy", EDIT, chain(THIS_SET, item(re.compile("^mirrored copy")))),
    s("edit-with-pipeline", "edit", "edit with a pipeline", EDIT, chain(THIS_SET, item(re.compile("^edit with a pipeline")))),
    s("edit-remove-older", "edit", "remove older versions", EDIT, chain(THIS_SET, item(re.compile("^remove older versions")))),
    s("edit-versions", "edit", "versions", EDIT,
      lambda page: page.locator(".setbar").get_by_role("combobox", name="version").click()),
    s("edit-strays-tab", "edit", "panel › strays, the finds marked", EDIT, chain(frame_set("fox-cut"), section("strays"),
            lambda page: page.locator(".strays-section").get_by_role("button", name="colour", exact=True).click())),
    s("edit-selection-bare", "edit", "panel › selection, a frame with nothing see-through", EDIT, section("selection")),
    s("edit-selection-tab", "edit", "panel › selection", EDIT, chain(frame_set("fox-cut"), section("selection"))),
    s("edit-selection-hover", "edit", "a selection rule's hover card", EDIT,
      chain(section("selection"), lambda page: page.locator(".edit-panel").get_by_role("group", name="pick by")
            .get_by_role("button", name="mismatch", exact=True).hover())),
    s("edit-selection-rule", "edit", "panel › selection, tiles showing the rule", EDIT,
      chain(evaluate('import("/lib/selection_tiles.js").then((m) => m.setSelectionTiles("rule"))'),
            section("selection"))),
    # back to "your frame", the default, for settings › appearance further on, and to deer-walk
    s("edit-colours-tab", "edit", "panel › colours", EDIT,
      chain(evaluate('import("/lib/selection_tiles.js").then((m) => m.setSelectionTiles("frame"))'),
            frame_set("deer-walk"), section("colours"))),
    s("edit-anchors-tab", "edit", "panel › anchors", EDIT, section("anchors")),
    s("edit-history-tab", "edit", "panel › history", EDIT, section("history")),
    s("edit-versions-tab", "edit", "panel › versions", EDIT, section("versions")),
    s("edit-save-choices", "edit", "save choices", EDIT, button("more save choices", within=".edit-panel .panel-foot")),
    s("edit-method-hover", "edit", "a method tile's hover card", EDIT,
      chain(section("background"), lambda page: page.locator(".edit-panel").get_by_role("group", name="method")
            .get_by_role("button", name="pixel", exact=True).hover())),
    s("edit-canvas-menu", "edit", "the frame's menu", EDIT, rclick_at("canvas.pixels", 120, 120)),
    s("edit-film-check", "edit", "the filmstrip › check", EDIT, button("check", within=".film-head")),
    s("edit-film-more", "edit", "the filmstrip › more", EDIT, button(re.compile("^more: guides"), within=".film-head")),
    s("edit-film-checked", "edit", "the filmstrip › a few frames checked", EDIT,
      chain(click(".film-tile .tile-check", nth=1), click(".film-tile .tile-check", nth=2))),
    s("edit-film-menu", "edit", "a film tile's menu", EDIT, rclick(".film-tile", nth=1)),
    s("edit-remove-frame", "edit", "remove a frame", EDIT,
      chain(rclick(".film-tile", nth=1), item("remove this frame…"))),
    s("edit-transform", "edit", "transform", EDIT,
      chain(rclick_at("canvas.pixels", 120, 120), lambda page: page.get_by_role("menuitem", name="transform").hover())),
    s("edit-canvas", "edit", "canvas size", EDIT,
      chain(rclick_at("canvas.pixels", 120, 120), item(re.compile("^canvas size")), button("+16 all round"), wait(".canvas-gain"))),
    s("edit-normalise", "edit", "normalise character size", EDIT, button("normalise…")),
    s("edit-crop", "edit", "crop the set", EDIT,
      chain(rclick(".film-tile"), item(re.compile("^crop…")), wait(".crop-veil.held .crop-box"))),
    s("edit-method-help", "edit", "a method's help", EDIT,
      chain(section("background"), button("about method", within=".edit-panel"))),
    # The editor's tabs (editor tabs canvas 2026-12-22): two sets open, and "open a set ▾". Pick is
    # the tab's other mode: edit-pick above shows it, the switch on pick.
    s("edit-tabs", "edit", "tabs, one per open set", EDIT, chain(frame_set("fox-cut"), frame_set("deer-walk"))),
    s("edit-tab-menu", "edit", "a tab's menu: the ways to close", EDIT,
      chain(frame_set("fox-cut"), frame_set("deer-walk"), rclick(".set-tabs .run-tab.on .rt-open"))),
    s("edit-open-a-set", "edit", "open a set ▾", EDIT, button("open a set", within=".set-tabs")),
]  # fmt: skip

SHEET = "#/projects/sheet/pack"
SHEET_STATES = [
    s("sheet-animations", "sheet", "preview › animations", SHEET, segment("preview", "animations")),
    s("sheet-data", "sheet", "preview › data", SHEET, segment("preview", "data")),
    s("sheet-animate", "sheet", "animate", "#/projects/sheet/animate"),
    s("sheet-add", "sheet", "+ add", SHEET, button("+ add")),
    s("sheet-picture", "sheet", "a picture on the sheet", SHEET, chain(button("+ add"), item("a picture…"))),
    s("sheet-remove-animation", "sheet", "remove an animation", "?stage=animate",
      button('remove "anim" from the sheet…')),
    s("sheet-open-a-sheet", "sheet", "open a sheet ▾", SHEET, button("open a sheet", within=".sheet-tabs")),
]  # fmt: skip


def close_every_tab(page: Page) -> None:
    """Every set's tab closed: no set open, the ones just closed offered again (Q2 B)."""
    tabs = page.get_by_role("toolbar", name="open frame sets")
    closes = tabs.get_by_role("button", name=re.compile("^close "))
    while closes.count():
        closes.first.click()
        page.wait_for_timeout(300)
    page.locator(".recent-sets").wait_for()


LAYERS = []


def CHARACTER(page) -> None:  # noqa: N802 -- an act, named like the others
    page.locator(".cat-item").filter(has_text="Moss Imp").click()


def TINKER(page) -> None:  # noqa: N802 -- an act, named like the others
    page.locator(".cat-item").filter(has_text="Old Tinker").click()


CHAR = "#/catalog/characters"


def view(name: str, who: Act = CHARACTER) -> Act:
    return chain(
        who,
        lambda page: (
            page.locator(".cat-views")
            .get_by_role("button", name=re.compile(rf"^\W*{name}"))
            .click()
        ),
    )


# Old Tinker needs no moves of the game's, so his moves tab starts empty: one is added.
TINKER_WALK = button("+ walk", exact=True)


def tinker_view(name: str) -> Act:
    """Old Tinker, whose portrait is in assets, on his view `name`."""
    return view(name, TINKER)


CATALOG = [
    *[s(f"catalog-{t}", "catalog", f"tab › {t}", f"#/catalog/{t}")
      for t in ("coverage", "characters", "lineup", "relations", "backgrounds", "assets", "gaps", "setup")],
    s("catalog-character", "catalog", "Moss Imp", CHAR, CHARACTER),
    s("catalog-new-area", "catalog", "a new area: a row in the list, its form in the detail", "#/catalog/backgrounds",
      button(re.compile(r"^\W*area$"))),
    s("catalog-coverage-backgrounds", "catalog", "coverage › backgrounds", "#/catalog/coverage",
      chain(wait(".cat-tools"), click('.cat-tools .fseg button:has-text("backgrounds")'))),
    *[s(f"catalog-character-{v}", "catalog", f"Moss Imp › {v}", CHAR, view(v))
      for v in ("gallery", "sheets", "scenes", "story", "reel", "sides", "moves", "sounds", "relations")],
    s("catalog-tinker-sides", "catalog", "Old Tinker › sides of his portrait", CHAR, tinker_view("sides")),
    s("catalog-tinker-sides-asked", "catalog", "Old Tinker › sides, two asked for", CHAR,
      chain(tinker_view("sides"), click('[data-side="back"]'), click('[data-side="left"]'))),
    s("catalog-tinker-sides-animations", "catalog", "Old Tinker › sides of his animations", CHAR,
      chain(tinker_view("sides"), button("its animations"))),
    s("catalog-tinker-moves", "catalog", "Old Tinker › moves", CHAR, chain(tinker_view("moves"), TINKER_WALK, wait(".mv-row"))),
    s("catalog-tinker-moves-one", "catalog", "Old Tinker › moves, one clicked", CHAR,
      chain(tinker_view("moves"), TINKER_WALK, wait(".mv-row"), click(".mv-name"))),
    s("catalog-tinker-moves-how", "catalog", "Old Tinker › moves, how they render", CHAR,
      chain(tinker_view("moves"), TINKER_WALK, wait(".mv-row"), button(re.compile("·"), within=".ask"))),
    s("catalog-cell", "catalog", "a cell: Moss Imp idle", "#/catalog/coverage",
      lambda page: page.locator(".cat-r[role=row]").filter(has_text="Moss Imp").get_by_role("button", name=re.compile("Moss Imp idle")).click()),
    s("catalog-variation-bar", "catalog", "a new variation of Old Tinker in the bar", CHAR,
      chain(TINKER, button("make a variation"), item(re.compile("^describe it…")))),
    s("catalog-variation", "catalog", "a new variation of Old Tinker, other ways", CHAR,
      chain(TINKER, button("make a variation"), item(re.compile("^describe it…")), button("other ways…"))),
    s("catalog-make-menu", "catalog", "make ▾ on Old Tinker: a variation, two ways in", CHAR,
      chain(TINKER, button("make a variation"))),
    s("catalog-new-character", "catalog", "a new character: a row in the list, its form in the detail", CHAR,
      button(re.compile(r"^\W*character$"))),
    s("catalog-remove", "catalog", "remove a character", CHAR, chain(CHARACTER, button(re.compile("^more for ")), item("remove…"))),
    s("catalog-export-menu", "catalog", "export", "#/catalog/coverage", button("export", exact=True)),
    s("catalog-game-export", "catalog", "export game assets", "#/catalog/coverage",
      chain(button("export", exact=True), item(re.compile("^game assets")))),
    s("catalog-hand-off", "catalog", "hand-off for the artist", "#/catalog/gaps", button("hand-off…")),
    s("catalog-sheet-menu", "catalog", "a sheet card's menu", CHAR,
      chain(view("sheets"), rclick("button.cat-sheet-pic"))),
    s("catalog-assign-menu", "catalog", "assign an animation", CHAR,
      chain(view("sheets"), button(re.compile("^assign a sheet")))),
    s("catalog-assign", "catalog", "assign to the catalog", CHAR,
      chain(view("sheets"), button(re.compile("^assign a sheet")),
            item(re.compile("^all sheets")))),
    s("catalog-relation-menu", "catalog", "a tie's menu", "#/catalog/relations", rclick(".rel-page .rel-chip")),
    s("catalog-card-menu", "catalog", "a character's menu", "#/catalog/relations", rclick(".rel-page .rel-node", has_text="Old Tinker")),
]  # fmt: skip

LEVEL = "#/levels?level={area}"
LEVELS = [
    s("levels-new", "levels", "new level", "#/levels", button("make a level"), scene="empty"),
    s("levels-card-menu", "levels", "a level's menu", "#/levels", button(re.compile("^more for Whispering"))),
    s("levels-remove", "levels", "remove a level", "#/levels",
      chain(button(re.compile("^more for Whispering")), item("remove…"))),
    s("levels-open", "levels", "Whispering Woods 1-1", LEVEL),
    s("levels-play", "levels", "play mode", LEVEL, segment("mode", "play")),
    s("levels-budget", "levels", "budget mode", LEVEL, segment("mode", "budget")),
    s("levels-add-menu", "levels", "add to the level", LEVEL, rclick_at(".lv-stage", 200, 100)),
    s("levels-prop", "levels", "the shelf · props", LEVEL, chain(rclick_at(".lv-stage", 200, 100), item(re.compile("^prop")))),
    s("levels-add-character", "levels", "the shelf · characters", LEVEL,
      chain(button("+ add", within=".lv-list-foot"), item("character or NPC…"))),
    s("levels-export", "levels", "export level", LEVEL, button("export…")),
    s("levels-split", "levels", "split a picture into layers", LEVEL,
      chain(button("more for the layers", within=".lv-list-foot"), item(re.compile("^split a picture")))),
]  # fmt: skip

STEP_ROW = lambda page: (
    page.locator(".story-card").get_by_role("row", name=re.compile("talk to the miller")).click()
)
STORY = [
    s("story-new-quest", "story", "new quest", "#/story", button("make a quest"), scene="empty"),
    s("story-step", "story", "a step unfolded", "#/story?quest={quest}", STEP_ROW),
    s("story-map", "story", "map", "#/story?view=map"),
    s("story-quest", "story", "the miller's key", "#/story?quest={quest}"),
    s("story-map-popover", "story", "a quest on the map", "#/story?view=map", click(".story-node")),
    s("story-from-writing", "story", "steps from writing", "#/story?quest={quest}",
      button(re.compile("^steps from writing"), within=".story-card")),
    s("story-dialog", "story", "a dialog", "#/story?quest={quest}", chain(STEP_ROW, button(re.compile("^write one")))),
]  # fmt: skip


def v(
    id: str, title: str, route: str = "#/sound", act: Act | None = None, page: str = "sound"
) -> State:
    return s(id, page, title, route, act, scene="voices")


CAST_TINKER = click(".cast-head .btn:has-text('cast…')")
TICKS = chain(*(click(".line-table .dt-row .dt-check input", nth) for nth in (0, 1, 4)))
VOICES = [
    s("voices-empty", "sound", "nobody speaks yet", "#/sound", scene="voices-empty"),
    v("voices-filled", "a line, its takes to pick", "#/sound?line={pick}"),
    State("voices-light", "themes", "sound · light", "#/sound?line={pick}", "voices", "light"),
    State("voices-dark", "themes", "sound · dark", "#/sound?line={pick}", "voices", "dark"),
    v("voices-named-line", "a named line, two takes in use", "#/sound?line={named}"),
    v("voices-voice", "a character's voice", "#/sound?voice={ember}&who={ember}"),
    v("voices-head-menu", "a character's ⋯", act=button("more for Ember")),
    v("voices-new-line", "a line typed in place", "#/sound?who={ember}", chain(
        button("line", within=".cast-head", exact=True),
        lambda page: page.get_by_label("a new line").fill("hurt_02 (in pain, more angry than hurt): That one is going to cost you."))),
    v("voices-several", "lines ticked: the bar, one direction", act=TICKS),
    v("voices-remove", "remove lines", act=chain(TICKS, click(".bulk .btn.danger"))),
    v("voices-many", "many lines at once", act=chain(button("more for Ember"), item("many lines at once…"),
        lambda page: page.get_by_role("textbox", name="lines", exact=True).fill(
            "hurt_02 (in pain, more angry than hurt): That one is going to cost you.\n"
            "level_up (delighted): Oh, I felt that one.\nfound_it: There.\nThat is not mine to carry."))),
    v("voices-cast", "cast: describe a voice", act=chain(CAST_TINKER, lambda page: page.get_by_label("what the voice is like").fill(
        "Male, around 70, thin and quick, a sly tenor, a pedlar who is always smiling."), button("make 3 voices"),
        lambda page: page.get_by_role("button", name="pick voice 3").wait_for(), button("pick voice 2"))),
    v("voices-cast-speaker", "cast: a built-in speaker", act=chain(CAST_TINKER, segment("where the voice comes from", "built-in"),
        button("hear uncle fu"), lambda page: page.locator("[role=dialog] .track-line").first.wait_for(), button("pick uncle fu"))),
    v("voices-cast-change", "cast: change a voice", "#/sound?voice={bram}", chain(button("change the voice…"), click(".voice-tile .btn.tonal"))),
    v("voices-dialogs", "by dialog, heard in order", act=chain(segment("group the lines", "by dialog"), button("play", within=".cast-head"),
        lambda page: page.locator(".listen-bar").wait_for())),
    v("voices-recording", "while it records", act=chain(segment("group the lines", "by character"), records)),
    v("voices-export", "the game export, on its sounds and lines", act=button("export…")),
    v("voices-jobs", "voices on the jobs page", "#/jobs", click(".jobs-table .dt-row"), page="jobs"),
    v("voices-down", "the voice server is not reachable", act=server_down),
    v("voices-failed", "a recording failed", act=recording_fails),
    v("catalog-character-voice", "a character's voice", CHAR, chain(click('.cat-item:has-text("Ember")'),
        lambda page: page.get_by_role("button", name="in voices →").scroll_into_view_if_needed()), page="catalog"),
]  # fmt: skip


def e(
    id: str,
    title: str,
    route: str = "#/sound?side=effects",
    act: Act | None = None,
    page: str = "sound",
) -> State:
    return s(id, page, title, route, act, scene="effects")


EFFECT_TICKS = chain(*(click(".line-table .dt-row .dt-check input", nth) for nth in (0, 1, 2)))
EFFECTS = [
    s("effects-empty", "sound", "effects · none yet", "#/sound?side=effects", scene="effects-empty"),
    e("effects-filled", "effects · a sound, its takes to pick", "#/sound?side=effects&sound={attack}"),
    State("effects-light", "themes", "sound › effects · light", "#/sound?side=effects&sound={attack}", "effects", "light"),
    State("effects-dark", "themes", "sound › effects · dark", "#/sound?side=effects&sound={attack}", "effects", "dark"),
    e("effects-outside", "effects · a sound outside a character", "#/sound?side=effects&sound={door}"),
    e("effects-more", "effects · what more holds", "#/sound?side=effects&sound={attack}", click(".line-pane .more-fold .fold-head")),
    e("effects-loops", "effects · a sound that loops, quieter than it was made", "#/sound?side=effects&sound={rain}", click(".line-pane .more-fold .fold-head")),
    e("effects-short", "effects · takes that cannot be as loud as asked", "#/sound?side=effects&sound={knock}"),
    e("effects-action", "effects · an action with no sound yet", "#/sound?side=effects&sound={walk}"),
    e("effects-new", "effects · a sound typed in place", act=chain(button("+ sound"), item(re.compile("^outside a character")),
        lambda page: page.get_by_label("a new sound").fill("cart_wheel (2 s): A wooden cart wheel rolls over wet cobbles."))),
    e("effects-several", "effects · sounds ticked: the bar, words for those with none", act=EFFECT_TICKS),
    e("effects-by-action", "effects · by action, heard in order", act=chain(segment("group the sounds", "by action"),
        button("play", within=".cast-head"), wait(".listen-bar"))),
    e("effects-arrived", "effects · come from the catalog", "#/sound?side=effects&sound={walk}&back={imp}",
        segment("group the sounds", "by character")),
    e("catalog-character-sounds-made", "Moss Imp › sounds, takes to pick", "#/catalog/characters", chain(
        view("sounds", click('.cat-item:has-text("Moss Imp")')), wait(".btn:has-text('pick →')"), button(re.compile(r"sound$"), within=".snd-view")), page="catalog"),
    e("effects-export", "effects · the game export, on its sounds", act=button("export…")),
    e("effects-redone", "effects · several brought to one level", act=redoes),
    e("effects-making", "effects · while it makes them", act=makes),
    e("effects-jobs", "sound effects on the jobs page", "#/jobs", click(".jobs-table .dt-row"), page="jobs"),
    e("effects-model", "effects · the model is not downloaded", act=model_missing),
    e("effects-down", "effects · the voice server is not reachable", act=effects_down),
]  # fmt: skip

# After the other places: the last of these renders four edits. The details view is remembered from
# its own state, so the tiles are chosen again.
_WRITE = chain(
    segment("view", "tiles"), segment("layout", "grid"), writes, TILE_MENU, item(re.compile("^edit$")), click(".ask textarea"),
    lambda page: page.locator(".ask textarea").fill("holding a wooden staff"), hover(".says-whole"),
)  # fmt: skip
_WRITTEN = chain(
    _WRITE,
    button("write it with my change", within=".ask-peek"),
    wait(".ask-peek .btn:text('write it again')"),
)
WRITTEN = [
    s("assets-ask-write", "assets", "edit in the bar › a change not written in yet", STILLS, _WRITE),
    s("assets-ask-written", "assets", "edit in the bar › the prompt written from the change", STILLS, _WRITTEN),
    s("assets-viewer-written", "assets", "image details › the prompt written from what was asked", STILLS,
      chain(_WRITTEN, button(re.compile(r"^render \d"), within=".ask"), open_edited, click(".lbx-fold-prompt .fold-head"))),
]  # fmt: skip

# The edit page with AI, also after the other places: the set remembers the way, and the last renders.
_WITH_AI = chain(
    button("with AI", within=".edit-options"), button(re.compile("^all "), within=".ask"),
    lambda page: page.locator(".ask textarea").fill("give her a red scarf"),
)  # fmt: skip
REDRAWN = [
    s("edit-ai-ask", "edit", "with AI › what should change", EDIT, _WITH_AI),
    s("edit-ai-how", "edit", "with AI › how it renders", EDIT, chain(_WITH_AI, click(".ask .fchip[title='how it renders']"))),
    s("edit-ai-choose", "edit", "with AI › choosing the new frames", EDIT,
      chain(_WITH_AI, button(re.compile(r"^render \d"), within=".ask"), wait(".film-tile.new"), wait("img.redrawn"))),
]  # fmt: skip

GAME = [
    *[s(f"game-{t}", "game", f"tab › {t}", f"#/game?tab={t}") for t in ("pipelines", "sources", "tags", "licences", "about")],
    s("game-prune", "game", "prune intermediates", "#/game", button(re.compile("^prune"))),
]  # fmt: skip

GUIDE = [
    *[s(f"guide-{p}", "guide", f"guide › {p}", f"#/guide?page={p}")
      for p in ("app-board", "app-edit", "tool-sprite-packer")],
]  # fmt: skip

GODOT = [
    s("game-godot", "game", "tab › Godot, files to sync", "#/game?tab=godot", scene="godot"),
    s(
        "game-godot-files",
        "game",
        "tab › Godot, a source unfolded to its files",
        "#/game?tab=godot",
        button(re.compile("^unfold Moss Imp", re.I), within=".game-table"),
        scene="godot",
    ),
    s(
        "shell-search-file",
        "shell",
        "the palette on a file's path, what made it",
        "#/game?tab=godot&find=res%3A%2F%2Fart%2Fmoss_imp%2Fidle.png",
        scene="godot",
    ),
]

# A second ComfyUI, *cloud*, that the pipeline runs on: after the states that have one saved.
_RENDER_HOST = '.render-bar [role="combobox"]'
HOSTS = [
    s("generate-pipeline-hosts", "generate", "step › pipeline, two ComfyUIs saved › runs on", f"{GEN}/pipeline",
      chain(cloud_host, click(".shape-fact .host-select [role=combobox]"))),
    s("generate-render-hosts", "generate", "step › render, two ComfyUIs saved › where it renders", f"{GEN}/render",
      chain(cloud_host, click(_RENDER_HOST))),
    s("game-pipelines-hosts", "game", "tab › pipelines, two ComfyUIs saved", "#/game?tab=pipelines", cloud_host),
    s("shell-jobs-hosts", "shell", "jobs page, two ComfyUIs saved", "#/projects/generate",
      chain(cloud_host, open_jobs, segment("show", "all"), click(".jstrip-title"))),
    s("shell-status-hosts", "shell", "status, a pipeline on another ComfyUI", "#/board",
      chain(cloud_host, button(re.compile("^ComfyUI"), within=".status-bar"))),
    s("generate-render-host-down", "generate", "step › render, its ComfyUI not answering", f"{GEN}/render",
      chain(cloud_down, wait(".render-bar .service-notice"))),
]  # fmt: skip

# A song's pipeline chosen: after every state that has the picture one.
SONG = [
    s("generate-pipeline-song", "generate", "step › pipeline, a song › where the prompt goes", f"{GEN}/pipeline",
      chain(song_pipeline, wait(".shape-takes"))),
    s("generate-params-add", "generate", "step › render, a song › add a parameter…", f"{GEN}/render",
      chain(song_pipeline, open_params, click(".param-add [role=combobox]"))),
    s("generate-params-added", "generate", "step › render, a song › an added parameter", f"{GEN}/render",
      chain(song_pipeline, open_params, click(".param-add [role=combobox]"), click(".dd-opt:has-text('bpm')"),
            wait(".param-group"))),
]  # fmt: skip

STATES: list[State] = [
    State("landing", "landing", "no game open", "#/", scene="landing"),
    *_places(),
    *SHELL,
    *BOARD,
    *RECIPES,
    *GENERATE,
    *EDIT_STATES,
    *SHEET_STATES,
    *LAYERS,
    *ASSETS,
    *PROMPTS,
    *CATALOG,
    *LEVELS,
    *STORY,
    *VOICES,
    *EFFECTS,
    *GAME,
    *GODOT,
    *GUIDE,
    *_settings(),
    *WRITTEN,
    *REDRAWN,
    *EDITOR,  # last: the picture editor makes its one-picture set the current one
    # After it: no set is open once its tabs are closed, and the states before it want theirs.
    s("edit-nothing-open", "edit", "no set open: the sets open lately", EDIT, close_every_tab),
    s("edit-magenta-offer", "edit", "panel › background, a frame on magenta", EDIT,
      chain(magenta_set, section("background"),
            wait('.edit-panel button:has-text("use settings for this background")'))),
    # The sheet place, where an open edit page neither keeps nor drops the hand work meanwhile.
    s("sheet-fold-offer", "sheet", "a set made the old way, offered to fold into its source", EDIT, chain(frame_set("deer-walk"), old_way_set)),
    s("sheet-fold-asks", "sheet", "folding it asks what would be lost", SHEET,
      button(re.compile("^fold into"), within=".fold-band")),
    # What was typed and not saved stays for as long as the page does, and a removed prompt is gone from the run.
    s("catalog-cell-unsaved", "catalog", "a cell with something typed and not saved", "#/catalog/coverage",
      chain(lambda page: page.locator(".cat-r[role=row]").filter(has_text="Moss Imp").get_by_role("button", name=re.compile("Moss Imp idle")).click(),
            lambda page: page.locator(".cat-drawer").get_by_role("textbox", name="notes").fill("the tail lags a beat behind"))),
    s("generate-prompt-removed", "generate", "a prompt removed, and the way back", f"{GEN}/prompts",
      lambda page: page.locator(".prow").first.get_by_role("button", name="remove this prompt").click()),
    # After every other state of their scenes: the listing they add to stays answered so.
    State("landing-missing", "landing", "a game made elsewhere, not found here", "#/",
          scene="landing", act=missing_game),
    s("game-sources-missing", "game", "tab › sources, a footage folder not found here",
      "#/game?tab=sources", missing_footage),
    *HOSTS,
    *SONG,
    # Last of all: the read they stop at goes unanswered, and its count stays what it was.
    s("game-opening", "shell", "a game opening: the cover over the window", EDIT, still_measuring(lambda page: page.reload())),
    s("edit-reading", "edit", "nothing read yet: the place's own anvil", "#/board", still_measuring(click(".place-edit"))),
]  # fmt: skip
