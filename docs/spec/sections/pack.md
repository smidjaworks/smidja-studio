# Pack

## Purpose
`pack-sprites`' knobs in a settings card, the sheet drawn in a preview card beside it. The
layout is recomputed as the knobs turn; Save runs the real writer, so the sheet and atlas are
exactly what the command writes, plus the engine file when an engine is ticked (`--export`).

## What the person sees
- Settings card, preview card, and three views of the result: the sheet, a play view, and a
  data view.
- Play view: the packed sheet played through the atlas, each frame cut at its box and put back
  at its offset, so a wrong order or a box off by a pixel shows before saving.
- Data view: per frame, where it sits on the sheet and the pivot, boxes and points set in
  edit's anchors tool. Read from the layout, so it is what a save writes.

## State
Nothing is kept until Save; the server computes the layout from the knobs.

## Routes
`libs/sprite-workbench/src/sprite_workbench/web/routes/pack.py`: `layout`, `preview`,
`snap-preview`, `save`.

## Code map
- `sw-static/stages/pack.js`, `pack_data.js`, `pack_play.js`
- `libs/sprite-workbench/src/sprite_workbench/pack.py`; the tool is `tools/sprite-packer`
- game export: `static/stages/catalog/game_export.js`, `catalog/export.py`

## Decisions and open
- Game-asset board 2 (anchors, game export) is built; see [edit.md](edit.md).
