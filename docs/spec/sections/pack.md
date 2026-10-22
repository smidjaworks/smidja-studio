# Pack

## Purpose
`pack-sprites`' knobs in a settings card, the sheet drawn in a preview card beside it. The layout
is recomputed as the knobs turn; Save runs the real writer, so the sheet and atlas are exactly what
the command writes, plus the engine files when an engine is ticked. Pack reads the cutouts
(falling back to the picks, then the raw set) and writes `sheets/<set>.png` and `.json`.

## What the person sees
- **Settings card**: layout (`grid` or `packed`) with columns / rows / cell for a grid or max width
  for packed; padding, margin, background; power-of-two and square (packed only); *trim*
  (crop transparent borders before packing).
- **Pixel snap** (*snap to the art's grid*): pixel size (a number or `auto`), a shared palette of
  at most N colours, and *keep size* (scale the clean pixels back up). A before/after preview of
  one frame (`snap-preview`) shows the new pixels as squares; the palette is drawn as swatches.
- **Exports**: Godot `.tres` (a SpriteFrames of AtlasTexture regions), Aseprite `.aseprite.json`,
  Unity `.png.meta`, each beside the sheet; with one ticked, an animation name, fps and loop apply
  to the exported animation, and the button reads `save sheet + N exports`.
- **Frame data**: write each frame's pivot, boxes and points (the anchors saved in edit) into the
  atlas under `data`. A pivot is written for every frame. It cannot share a save with pixel snap
  (snap resizes the frames the anchors sit on); the server refuses the combination.
- **Preview card** with three views: *sheet* (the composed sheet, shown at most 1280 wide,
  with an occupancy bar and `% used`), *play* (the sheet played as an animation through the atlas:
  each frame cut at its box and put back at its offset in its source frame, so a wrong order, a box
  off by a pixel or a trimmed frame that jumps shows before saving), and *data* (per frame, where
  it sits on the sheet and its pivot, boxes and points; offers to turn frame data on).
- With frame data on, the atlas also carries `drift`: frames whose character height is off the
  set's median, which game export uses to hold a sheet back.

## State
Nothing is kept until Save. The server loads sources once per trim / snap setting and caches them
(only the latest two snapped sets are kept), so turning a layout knob afterwards is pure geometry.
Knobs are remembered between visits. Save refuses an existing sheet or export file unless
overwrite is on, copies the finished sheet and its manifest into the library when the host names
one, and records it (`SaveFlow.pack`).

## Routes
`libs/sprite-workbench/.../web/routes/pack.py` (under `/build`): `pack/layout`, `pack/preview`,
`pack/snap-preview`, `pack/save`. Bodies are the knobs, as `KnobBody`.

## Code map
- `sw-static/stages/pack.js` (the page and its knobs), `pack_play.js`, `pack_data.js`
- `libs/sprite-workbench/src/sprite_workbench/pack.py` (`PackStage`, `pack_settings`), `anchors.py`
- `tools/sprite-packer` is the packer, pixel snap, atlas and engine writers
- Game export (many sheets at once, from the catalog): `static/stages/catalog/game_export.js`,
  `services/game_export.py`; see [catalog](catalog.md).
- Tests: `libs/sprite-workbench/tests/test_pack.py`; `tests/e2e/frames/{test_pack_exports,
  test_pack_pixel_snap,test_pack_play}.py`.

## Decisions and open
- Game-asset board 2 (anchors, game export) is built; board 1 (character size) too.
- Boards 3 (palette, style, pixel art) and 4 (tiles, scene, expressions, 9-slice) are designed and
  unbuilt; see [catalog](catalog.md).
