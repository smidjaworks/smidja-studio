# Compose

## Purpose
Sprites attached to the open set (a weapon on a hand), each moving on its own frames, and the
animation they make together. The points a layer rides are the ones edit's anchors tool placed.
The server works out where every layer stands on every position; the page only draws it, so
what is drawn is what a save encodes.

## What the person sees
- Player: base and layers drawn where the server says; the selected layer is dragged or turned
  on the frame in view.
- Inspector: the layer's set, the point it rides, its place on the frame, and how its frames
  line up with the base (modes `fit`, `runs`, `once`, `pin`). A change applies to this frame,
  from here, or to all frames.
- Timeline: one column per composed position; rows for the base frame, the layer frame, where
  it was moved, and in front or behind.

## State
The document is layers with keyed frames; every edit function returns a new document so undo
holds the old one (`compose_model.js`). Save writes the composed animation and a layers file,
beside the plain animation from animate.

## Routes
`libs/sprite-workbench/src/sprite_workbench/web/routes/compose.py`: `state.json`, `layers`
(PUT), `layer/{name}/{i}`, `plan`, `save`.

## Code map
- `sw-static/stages/compose.js`, `compose_model.js`, `compose_inspector.js`,
  `compose_player.js`, `compose_timeline.js`
- `libs/sprite-workbench/src/sprite_workbench/compose.py`, `anchors.py`

## Decisions and open
- Shipped as commit 9785ea3. The attach-layers canvas (A/B/C layouts, D/E/F) had nothing
  picked when drawn; check the memory note before treating the layout as final.
