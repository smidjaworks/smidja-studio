# Compose

## Purpose
Sprites attached to the open set (a weapon on a hand), each moving on its own frames, and the
animation they make together. A layer rides a **point** of the base (the `hand` placed in edit's
anchors tool) by its own **grip** (its pivot, or a point of its own). The server works out where
every layer stands on every played position; the page only draws it, so what is drawn is what a
save encodes. Compose borrows animate's knobs and encoder.

## What the person sees
- Header knobs, the animate set: format, fps, loop, reverse, boomerang, scale, resample
  (`nearest`, `bilinear`, `bicubic`), background.
- **Layer list**: each layer has a visibility check and a name; *attach* chooses a frame set
  (up to 8 layers, at most 96 played positions). A layer whose set is gone stays in the document,
  shown as gone.
- **Player**: base and layers drawn where the server says. Tools: *move* (drag the selected layer
  on the frame in view) and *turn* (rotate clockwise about the grip). Arrows nudge (shift = 5 px),
  Del lets it follow the hand again, ctrl+d copies the previous frame's key. *Show the point*
  draws the point it rides.
- **Inspector**: the layer's set, the point and grip, its place on the frame in view, and how its
  frames line up with the base (see modes). A change applies to **this frame**, **from here**, or
  **all frames** (`SCOPES`).
- **Timeline**: one column per composed position; rows for the base frame, the layer frame, where
  it was moved (a key), and in front or behind.

## Document (`compose.json`, one per base set)
Layers with `id`, `set`, `to` (point), `grip`, `mode`, `speed`, `start`, `at`, `before`, `after`,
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
`PUT compose/layers`, `compose/layer/{name}/{i}`, `compose/plan`, `compose/save`.

## Code map
- `sw-static/stages/compose.js` (page, keys, save), `compose_model.js`, `compose_inspector.js`,
  `compose_player.js`, `compose_timeline.js`; `edit/pills.js`
- `libs/sprite-workbench/src/sprite_workbench/compose.py` (maths and `ComposeStage`),
  `anchors.py`, `animate.py`
- Layer sets come from the host's frame sets (`get_layers` in sprite-workbench's `web/deps.py`).
- Tests: `libs/sprite-workbench/tests/{test_compose,test_compose_routes}.py`.

## Decisions and open
- Shipped as 9785ea3. The attach-layers canvas had A / B / C layouts plus D / E / F drawn with
  nothing picked at the time; the built page is its own take, so ask before reshaping it.
