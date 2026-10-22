# Edit

## Purpose
Clean up the picked frames before they are packed or animated: paint with tools, remove the
background, resize, level character heights, and place anchors (pivot, boxes, named points).

## What the person sees
- A tool rail (hand, restore brush, eraser, colour brush, magic eraser), an options bar that
  follows the tool, the frame on a checkerboard at its own pixels, a properties panel, the
  frame's history beside it, and a filmstrip of every frame underneath.
- Background removal is an explicit action on this frame or on a checked batch. "Compare
  methods" swaps the workspace for the frame keyed every way background-remover can, side by
  side, with linked zoom; "use this" hands the method back to the panel.
- Resize shows the frame at the size it will be saved (`resized.js`); the tools work on the
  source view.
- Size strip over the filmstrip: one bar per frame against the median and the drift band,
  with a way to a new set at one height. A measure switch turns it off for sets that hold an
  item or tile and no character. Its knobs live in the normalise dialog.
- Anchors: pivot, hurtbox, hitbox and named points per frame, in the frame's own pixels. The
  shape row is always in the options bar. Outlines are kept as drawn (concave allowed, convex
  optional). The fold is a list of marks with one inspector.

## State
Resize and background removal make a new, linked frame set; they never edit in place. Anchors
are kept beside the cutouts (`anchors.py`). Tool pointer work is in `edit/index.js`; the held
state and its arithmetic are pure functions in `anchors.js` and `store.js`.

## Routes
`libs/sprite-workbench/src/sprite_workbench/web/routes/edit.py`: `frames.json`, `source/{i}`,
`frame/{i}`, `resize`, `size`, `save`. Normalise, likeness, mirror and remove-set flows are
in asset-workbench: `web/routes/build.py`, `static/stages/build/`.

## Code map
- `sw-static/stages/edit/` (`index.js` is the only file the rest imports; parts beside it)
- `libs/sprite-workbench/src/sprite_workbench/{edit,anchors,resize,size}.py`
- `static/stages/build/` (normalise, likeness, mirror, removeset, framesource)

## Decisions and open
- Edit panel redesign: option A (fold to summary) built and merged; B tabs, C nodes, D
  contextual bars, E layers were not picked.
- Resize and remove-background make a new linked set (since 0bbd09f).
- Background-removal method picker: dropdown (A) and compare grid (C) built; tiles (B) open.
- Item history (lineage per item): A built; B, C open.
