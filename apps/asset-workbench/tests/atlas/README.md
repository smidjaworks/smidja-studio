# The design atlas

The page as it is, on a Claude Design canvas: **Smidja Studio as is**
(`https://claude.ai/artifact/NeFQHZQLSWEuguv96CoUcY`). Every board is the page's own markup,
frozen in a browser and styled by `style.css` and `build.css` themselves, so it looks like the page
and can be edited like a design. A design canvas starts from copies of these boards. The atlas
itself is never edited: each refresh rewrites every board.

This folder is the capture. It is not a test of the app: it is skipped unless `AW_ATLAS_OUT` names
a folder, and `affected-tests.py` never runs it.

| file            | what it is                                                                                             |
| --------------- | ------------------------------------------------------------------------------------------------------ |
| `states.py`     | the inventory: each state's id, canvas page, route, scene, theme and what to do there first            |
| `seed.py`       | the filled scene: the fox girl's frames as renders, a frame set, sheet, animation, board, quest, level |
| `voices.py`     | the voices scene: two voices, a dialog, named lines in every state, clips shaped like speech           |
| `effects.py`    | the effects scene, on the voices scene's server: sounds in every state, actions with none yet          |
| `acts.py`       | the steps a state takes before it is frozen: click a button, a menu item, a tab, right-click, keys     |
| `freeze.js`     | in the page: canvases and video frames become pictures, field values become attributes, scripts go     |
| `test_atlas.py` | one test per scene (landing, empty, filled, voices, …), each state into `$AW_ATLAS_OUT/<id>/`    |

Each state's folder holds `dom.html` (the frozen `<body>`), `images/`, `meta.json` and `shot.png`
(for checking only, never published). `_styles/` holds the two stylesheets as the server serves them.

## Refreshing the canvas

From the repository's root:

```sh
python scripts/docker_tests.py --out out/atlas apps/asset-workbench tests/atlas
python scripts/design-atlas.py stage out/atlas ROOT     # ROOT: a scratch folder for the canvas
```

`stage` writes `ROOT/upload/`: `atlas.css` (both stylesheets, `:root` and `body` rewritten to the
board's `.atlas-root`, which carries its theme) and each picture once, named by its hash. Upload
them to the canvas as assets (the Artifact tool, `asset: true`, 25 a call) and write
`ROOT/blobs.json`, `{file name: "/_blob/<id>"}`. Then:

```sh
python scripts/design-atlas.py build out/atlas ROOT --previous <the canvas's canvas.json> --ref main@<sha>
```

and publish `ROOT/project/canvas.json` with every `project/*.dc.html` to the canvas's URL (one call
holds them: about 8 MB for 235 boards; only pictures not yet in `blobs.json` need uploading). A state no longer listed leaves its old board behind: send it as `null`.
`AW_ATLAS_ONLY=board-filled,edit-filled` captures only those states (the others in `out/atlas`
stay). A state that fails writes `error.txt` and `failed.png` (the page when it gave up) and the
rest go on; a whole run takes about 13 minutes.

## Adding a state

A line in `states.py`. `act` takes the page after the route has loaded and drives it with
Playwright (open a dialog, pick a tab); the capture waits until nothing is loading before it
freezes. A state that needs content the filled scene lacks adds it to `seed.py`;
`fill` answers the ids a route may name (`{area}`, `{quest}`, `{item}`). States run in the list's
order in one page, so one that leaves the game changed (the picture editor makes its one-picture
set the current one) goes at the end. Helpers in `acts.py` (`button`, `item`, `rclick`, `chain`, ...)
keep each line short; take the opener a test in `tests/e2e` already uses rather than guessing.

## What a board cannot hold

- Anything moving: a board is one moment. A playing animation is its current frame.
- Scroll positions: a box scrolled down starts at its top on the board.
- Fonts: the capture runs in Linux Chromium, the canvas in the viewer's browser, so text measures
  a little differently and a tall panel can run past the board's bottom edge.
