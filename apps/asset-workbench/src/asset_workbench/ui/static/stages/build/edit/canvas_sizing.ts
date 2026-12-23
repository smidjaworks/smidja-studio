// The canvas tool's work (canvas 2026-12-23, A): what waits (what each side of the canvas gains, and
// what new room holds), what the bar, the size tab and the picture read of it, and setting it on
// every frame of the set as one step (transforming.ts `land`: the layers, the anchors and the
// selection move with the picture). The arithmetic is model/canvas.ts.

import { useLayoutEffect, useRef } from "../../../vendor/hooks.module.js";
import * as sel from "./select.js";
import { isMeasured } from "./anchors.js";
import { NO_SIDES, backdropOf, canvasGeometry, canvasSize, isChanged, isCut } from "./model/canvas.js";
import type { Room, Sides } from "./model/canvas.js";
import type { Frame, Size } from "./model/types.js";
import type { EditorState } from "./editor_state.js";
import type { View } from "./view.js";
import { everyIndex, land, loadFrames, nextGroup } from "./transforming.js";
import type { TransformingEnv } from "./transforming.js";
import { hexOf } from "../../../shared/colour_math.js";
import { t } from "../../../lib/i18n.js";

export type CanvasSizing = {
  isOn: boolean;
  sides: Sides;
  // The canvas as it would be.
  size: Size;
  isPending: boolean;
  room: Room;
  // The colour at the shown frame's edge, null when that is see-through.
  backdrop: string | null;
  // The frames whose character the canvas would cut, of those measured.
  cuts: number;
  frameCount: number;
  // Sides typed or picked rather than dragged: the view makes room for them.
  put: (sides: Sides) => void;
  setRoom: (room: Room) => void;
  cancel: () => void;
};

// The backdrop of the frame as it shows, read again only when the frame changed.
function useBackdrop(frame: Frame | null, isOn: boolean): string | null {
  const read = useRef<{ key: string; colour: string | null }>({ key: "", colour: null });
  const key = isOn && frame ? `${frame.index}:${frame.version}:${frame.width}x${frame.height}` : "";
  if (read.current.key !== key) {
    const rgb = key && frame ? backdropOf(sel.shown(frame), frame) : null;
    read.current = { key, colour: rgb && hexOf(rgb[0], rgb[1], rgb[2]) };
  }
  return read.current.colour;
}

function cutsOf(s: EditorState, frame: Frame, sides: Sides): number {
  if (!s.survey || !isChanged(sides)) return 0;
  return s.survey.frames.filter((f) => isMeasured(f) && isCut(frame, sides, { x: f.left, y: f.top, w: f.width, h: f.height })).length;
}

// What waits is dropped by another tool, and by whatever else changes the frames' size; not by
// another frame, since it is the set's.
function useDrops(s: EditorState, frame: Frame | null): void {
  const { tool } = s.settings;
  const size = useRef("");
  const drop = () => { s.setSides(NO_SIDES); s.setRoom(null); };
  useLayoutEffect(drop, [tool]);
  useLayoutEffect(() => {
    if (!frame) return;
    const now = `${frame.width}x${frame.height}`;
    if (size.current && size.current !== now) drop();
    size.current = now;
  }, [frame && frame.width, frame && frame.height]);
  // Its numbers are in the size tab.
  useLayoutEffect(() => { if (tool === "canvas") s.showTab("size"); }, [tool]);
}

export function useCanvasSizing(s: EditorState, frame: Frame | null, view: View): CanvasSizing {
  const isOn = s.settings.tool === "canvas" && !s.isAi;
  useDrops(s, frame);
  const backdrop = useBackdrop(frame, isOn);
  const sides = isOn ? s.sides : NO_SIDES;
  return {
    isOn, sides, backdrop,
    size: frame ? canvasSize(frame, sides) : { width: 0, height: 0 },
    isPending: isChanged(sides),
    room: s.room || (backdrop ? "backdrop" : "clear"),
    cuts: frame ? cutsOf(s, frame, sides) : 0,
    frameCount: s.frames.length,
    put: (next) => { s.setSides(next); view.reveal(frame, next); },
    setRoom: s.setRoom,
    cancel: () => { s.setSides(NO_SIDES); s.setRoom(null); },
  };
}

// While one is being set (its frames may still be loading), a second Enter sets nothing.
let isSetting = false;

// The sides waiting set on every frame of the set, in one step.
export async function setCanvas(env: TransformingEnv, s: EditorState, room: Room): Promise<void> {
  const { sides } = s.live.current;
  if (!isChanged(sides) || isSetting) return;
  isSetting = true;
  env.setBusy(true);
  try {
    const frames = await loadFrames(env, everyIndex(env));
    const group = nextGroup();
    for (const f of frames) {
      const { width, height } = canvasSize(f, sides);
      const fill = room === "backdrop" ? backdropOf(sel.shown(f), f) : null;
      land(env.store, f, canvasGeometry(f, sides), t("canvas {width}×{height}", { width, height }), group, false, fill);
    }
    // The picture stays where it is on the screen: the editor keeps a frame's middle still as its size changes.
    const { zoom } = s.live.current;
    s.setPan((p) => ({ x: p.x + ((sides.right - sides.left) * zoom) / 2, y: p.y + ((sides.bottom - sides.top) * zoom) / 2 }));
    // Dropped here too: a canvas only moved over the picture changes no size.
    s.setSides(NO_SIDES);
    s.setRoom(null);
    env.finishOps(frames);
  } catch (error) {
    env.showBanner.error(error as Error); // whatever a load throws is shown as it is
  } finally {
    isSetting = false;
    env.setBusy(false);
  }
}
