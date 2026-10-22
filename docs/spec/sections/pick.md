# Pick

## Purpose
The folder of extracted frames arrives measured; the selection leaves as a list of indices.
It opens with the suggested frames picked, and while the person has not changed that by hand
the picks follow the knobs (`pick-frames`' flags).

## What the person sees
- A grid of frames with the knobs beside it; a picks tray along the foot (picks in frame
  order, which is the play order), played as a loop, with the save that ends the stage.
- A pick clicked in the tray is found in the grid; its x unpicks it. Past a count the tray
  counts the rest instead of drawing them.

## State
Selection and knobs are page state with undo (`useHistory`, `useUndoKeys`); knob values are
remembered between visits. Save writes the picked set as a new frame set.

## Routes
`libs/sprite-workbench/src/sprite_workbench/web/routes/pick.py`: `frames.json`, `sizes.json`,
`thumb/{i}`, `frame/{i}`, `group`, `save`.

## Code map
- `sw-static/stages/pick.js`, `sw-static/stages/pick_tray.js`
- `libs/sprite-workbench/src/sprite_workbench/pick.py`; the tool is `tools/frame-picker`
- hand-off and pick detail: `static/shared/handoff.js`, `static/shared/pickdetail.js`

## Decisions and open
- Declutter redesign: option C (leaner view plus a picks tray) was picked and merged.
- Frame-pick methods work must rebase onto it.
