"use strict";

// The tools of the edit workspace, in rail order. A tool is one record, and
// index.js knows tools only through it: adding one is a file beside this one
// and a line in TOOLS (its settings' defaults go in store.js SETTINGS).
//
//   id, label, Icon, key, hint   name, rail glyph, shortcut, the hint under the canvas
//   sep                          a rail separator before it
//   cursor                       "brush" (a circle) or "pixel" (a square on the pixel); none without
//   cursorSide(settings)         how many frame pixels across the cursor is
//   alt                          the id of the tool alt lends while held
//   viewClass                    a class on the viewport while it is in hand
//   withoutFrame                 it acts before a frame has loaded (the hand)
//   Options                      its part of the options bar: ({ tool, settings, setSettings, checkedCount })
//   down(ctx, event, p)          the left button went down at frame pixel p; returns a gesture
//                                { move(sample), end(), coalesced } to follow the drag, or nothing
//   rightDown(ctx, event, p)     the same for a right drag (it starts once the pointer moves; a still
//                                right click is the frame menu, menus.js)
//   hover(ctx, p)                the pointer moved with no gesture going
//   onKey(ctx, event, key)       a key while it is the selected tool; true when it took it
//   history                      { can(ctx, dir), step(ctx, dir) }: an undo of its own, asked
//                                before the frame's (dir -1 undo, +1 redo); step is true when it moved
//
// `ctx` is index.js's toolbox: store, live (fresh settings, zoom, active ...),
// frame(), targetFrames(), pixelAt(event), colourAt(p), drew(frame, rect),
// finishOps(frames), capture(event), startPan(event), setSettings, showBanner,
// selection ({ pick(fn, how), nudge(dx, dy), loop(points) }: the wand's and the
// lasso's way to the selection, select.js) and anchors (the placing work still
// kept in index.js).

import anchors from "./anchors.js";
import { colour, eraser, restore } from "./brush.js";
import hand from "./hand.js";
import lasso from "./lasso.js";
import pencil from "./pencil.js";
import picker from "./picker.js";
import wand from "./wand.js";

export const TOOLS = [hand, restore, eraser, colour, wand, lasso, pencil, picker, anchors];

// The tool record for an id; the eraser when the id is unknown.
export function toolById(id) {
  return TOOLS.find((t) => t.id === id) || eraser;
}
