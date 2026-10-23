# Compose

## Purpose
Sprites attached to the open set (a weapon on a hand), each moving on its own frames, and the
animation they make together. A layer rides a **point** of the base (the `hand` placed in edit's
anchors tool) by its own **grip** (its pivot, or a point of its own). The server works out where
every layer stands on every played position; the page only draws it, so what is drawn is what a
save encodes. Compose borrows animate's knobs and encoder. Its base is the frames the sheet is
packed from (served by `compose/base/{i}` and `compose/base-thumb/{i}`); basing it on one of the
sheet's named animations is step D of the 2026-10-23 canvas, still open.

## What the person sees
- Header knobs, the animate set: format, fps, loop, reverse, boomerang, scale, resample
  (`nearest`, `bilinear`, `bicubic`), background.
- **Layer list**: each layer has a visibility check, a thumbnail and a name (up to 8 layers, at
  most 96 played positions). A layer whose set is gone stays in the document, shown as gone.
- **Source drawer** (*+ add layer*, or *replace* in the inspector): tabs *gallery* (the host's
  renders and library through the shared inline picker, `pickers.md`; several pictures numbered in pick order become one layer), *frame sets*
  (first frame shown; a strip picks the window of frames, click starts it, shift-click ends it) and
  *file*; *ride* picks the point. Picture files dropped on the preview, or the drawer, add a layer.
- **Player**: base and layers drawn where the server says. Tools: *move* (drag the selected layer
  on the frame in view) and *turn* (rotate clockwise about the grip). Arrows nudge (shift = 5 px),
  Del lets it follow the hand again, ctrl+d copies the previous frame's key. *Show the point*
  draws the point it rides.
- **Inspector**: duplicate / replace / remove, the layer's set and its frame window, the point and grip, its place on the frame in view, and how its
  frames line up with the base (see modes). A change applies to **this frame**, **from here**, or
  **all frames** (`SCOPES`).
- **Timeline**: one column per composed position; rows for the base frame, the layer frame, where
  it was moved (a key), and in front or behind.

## Document (`compose.json`, one per base set)
Layers with `id`, `set` (a project set, or `image:<name>`), `use` (optional `[first, last]` window
of the set's frames; `start` and `pin` count inside it), `to` (point), `grip`, `mode`, `speed`, `start`, `at`, `before`, `after`,
`pin`, `between`, `missing`, `order`, `flip`, `visible`, `dx`, `dy`, `rot`, and `frames`: keys named
by the base frame's file stem (so numbers survive a re-sorted folder), each `{dx, dy, rot, z}`.
- Modes: `runs` (cycles at `speed` frames a position; the animation is as long as both take to line
  up again), `fit` (its frames spread over the base's positions), `once` (plays from position `at`
  then rests: `before` / `after` are `first`, `last` or `hidden`), `pin` (each position names the
  frame it shows; null hides it).
- A frame without a key follows the hand with the layer's own offset; between two keys it is worked
  out (`between`: `hold`, `linear`, `ease`; `missing`: `hold`, `interpolate`, `hide`).

## State
- Every edit function in `compose_model.js` returns a new document, never touching the old one,
  so undo holds the previous (`useHistory`). Each change is `PUT /compose/layers`, which checks it
  (`compose.clean`) and answers the state plus a plan.
- Composed frames are drawn into a cache folder (`<output>/compose/<set>-drawn/`) only when the
  document, resample or any source file changed; animate's stage then times and encodes them.
- Save writes `anims/<set>-compose.<ext>` and a `.layers.json` beside it (the sockets for an
  engine that puts the layers together itself); it refuses an existing layers file unless
  overwrite is on.

## Routes
`libs/sprite-workbench/.../web/routes/compose.py` (under `/build`): `compose/state.json`,
`PUT compose/layers`, `compose/base/{i}`, `compose/base-thumb/{i}`, `compose/layer/{name}/{i}`, `POST compose/images/{name}` (one picture, the
request body, as the next frame of `image:<name>`), `compose/plan`, `compose/save`.

## Code map
- `sw-static/stages/compose.js` (page, keys, save), `compose_model.js`, `compose_inspector.js`,
  `compose_player.js`, `compose_timeline.js`, `compose_sources.js` (drawer), `compose_strip.js`;
  `edit/pills.js`. The drawer's gallery tab is the host's `stages/build/compose_gallery.js`, passed
  to the page as `Gallery`.
- `libs/sprite-workbench/src/sprite_workbench/compose.py` (maths and `ComposeStage`),
  `anchors.py`, `animate.py`
- Layer sets come from the host's frame sets (`get_layers` in sprite-workbench's `web/deps.py`).
- Tests: `libs/sprite-workbench/tests/{test_compose,test_compose_routes}.py`.

## Decisions and open
- Shipped as 9785ea3. The attach-layers canvas had A / B / C layouts plus D / E / F drawn with
  nothing picked at the time; the built page is its own take, so ask before reshaping it.
- Imported pictures live in `<output>/compose/<set>-images/<name>/` (`WithImages` in `compose.py`),
  uploaded from the page so a layer outlives the gallery; not removed with the layer, since undo
  may bring it back. A plan row's `child` counts inside the window, `file` in the whole set.
- Gallery pictures are taken as already cut out. Not built from the canvas: live preview of a
  hovered picture, dragging rows to reorder, solo, dragging from the gallery tab (only files drop).
