// The tools of the edit workspace, in rail order. A tool is one record (its type is types.ts's
// Tool), and index.tsx knows tools only through it: adding one is a file beside this one and a line
// in TOOLS (its settings' defaults go in settings.ts SETTINGS).
//
//   id, label, Icon, hint        name, rail glyph, the hint under the canvas (its key: stage_keys.ts, "tool.<id>")
//   sep                          a rail separator before it
//   cursor                       "brush" (a circle) or "pixel" (a square on the pixel); none without
//   cursorSide(settings)         how many frame pixels across the cursor is
//   alt                          the id of the tool alt lends while held
//   viewClass                    a class on the viewport while it is in hand
//   withoutFrame                 it acts before a frame has loaded (the hand)
//   Options                      its part of the options bar: ({ tool, settings, setSettings, palette, sample,
//                                shades, transform })
//   down(ctx, event, p)          the left button went down at frame pixel p; returns a gesture
//                                { move(sample), end(), coalesced } to follow the drag, or nothing
//   rightDown(ctx, event, p)     the same for a right drag (it starts once the pointer moves; a still
//                                right click is the frame menu, menus.tsx)
//   hover(ctx, p)                the pointer moved with no gesture going
//   onKey(ctx, event, key)       a key while it is the selected tool; true when it took it
//   history                      { can(ctx, dir), step(ctx, dir) }: an undo of its own, asked
//                                before the frame's (dir -1 undo, +1 redo); step is true when it moved
//
// `ctx` is what a tool gets, in groups (types.ts ToolCtx); a tool imports nothing from the editor or
// the store:
//   doc        frame() the frame on the canvas; targets() it and every checked frame of its size;
//              edit(frames, roles) an edit session over the layers playing `roles` ("cut", "paint":
//              model/layers.ts ROLES) on those frames -- its targets carry `frame` and `layers`,
//              `touched(target, rect)` grows the step and draws it; commit(session, label) records
//              one history step per frame that changed (model/session.ts)
//   view       pixelAt(event), colourAt(p), capture(event), startPan(event), zoom()
//   settings   get() the settings now, set(patch)
//   selection  pick(fn, how), nudge(dx, dy), loop(points): the wand's and the lasso's way to the
//              selection (select.ts, model/mask.ts)
//   anchors    the anchors tool's placing work (placing.ts) and the half-made shapes: start,
//              corners(), loop(), rubber, dropDraft, dropCorner, closePolygon, acceptLoop, nudge,
//              stepMarks, history(which), acts
//   transform  the transform tool's free turn (transforming.ts): angle() and setAngle(a) the angle
//              previewed, centre() what it turns about, pending(), apply(), cancel()
//   canvas     the canvas tool's sides waiting (canvas_sizing.ts): sides() and setSides(s), pending(),
//              apply(), cancel()

import anchors from "./anchors.js";
import canvas from "./canvas.js";
import transform from "./transform.js";
import { colour, eraser, restore } from "./brush.js";
import hand from "./hand.js";
import lasso from "./lasso.js";
import pencil from "./pencil.js";
import picker from "./picker.js";
import wand from "./wand.js";
import type { Tool } from "./types.js";

export type { AnchorsCtx, Gesture, PixelColour, OnSample, Tool, ToolCtx, ToolOptionsProps, CanvasBar, TransformBar } from "./types.js";

export const TOOLS: Tool[] = [hand, restore, eraser, colour, wand, lasso, pencil, picker, anchors, transform, canvas];

// The tool record for an id; the eraser when the id is unknown.
export function toolById(id: string): Tool {
  return TOOLS.find((tool) => tool.id === id) || eraser;
}
