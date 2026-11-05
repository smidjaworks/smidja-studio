// The pointer on the canvas: which frame pixel it is over (pointer_reads.ts), what a press, a drag and a lift do with
// the tool in hand (or the hand, a right press, a pipette), the wheel's zoom, the readout chip, and
// what follows an op: new thumbs, a fresh draw and the kept work sent a moment later (keepSoon).

import type { RefObject } from "preact";
import { wheelStep } from "../../../lib/view.js";
import { thumbOf, topColours } from "./pixels.js";
import { colourAt, pixelAt, readPixel, viewportOf, viewportPoint } from "./pointer_reads.js";
import { toolById } from "./tools/index.js";
import type { Gesture, PixelColour, Tool, ToolCtx } from "./tools/index.js";
import type { ClientPoint } from "./pointer_reads.js";
import type { Sampler } from "../../../ui/color_box.js";
import type { Toaster } from "../../../ui/banner.js";
import type { EditStore } from "./store.js";
import type { Live } from "./live.js";
import type { Frame, Point, Rect } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

// A right press on the frame that has not moved yet: where it was, the frame pixel, the tool.
export type RightPress = { x: number; y: number; p: Point | null; tool: Tool; event: PointerEvent };

export type PointerEnv = {
  bump: () => void;
  canvas: RefObject<HTMLCanvasElement | null>;
  cursorEl: RefObject<HTMLDivElement | null>;
  dirty: RefObject<Rect | null>;
  display: RefObject<ImageData | null>;
  effectiveTool: () => string;
  gesture: RefObject<Gesture | null>;
  keepSoon: () => void;
  live: Live;
  raf: RefObject<number>;
  readoutEl: RefObject<HTMLSpanElement | null>;
  readoutSwatch: RefObject<HTMLElement | null>;
  readoutText: RefObject<HTMLSpanElement | null>;
  rightPress: RefObject<RightPress | null>;
  sample: (sampler: Sampler | null) => void;
  sampler: RefObject<Sampler | null>;
  setChecked: StateSetter<Set<number>>;
  setHover: StateSetter<Point | null>;
  setPan: StateSetter<Point>;
  setSaved: StateSetter<boolean>;
  showBanner: Toaster;
  store: EditStore;
  viewport: RefObject<HTMLDivElement | null>;
  zoomBy: (factor: number, centre?: Point | null) => void;
  // Made after this (the tools' ctx, the frame's menu), reached at call time.
  late: () => { ctx: ToolCtx; openFrameMenu: (press: RightPress) => void };
};

export type Pointer = {
  viewportPoint: (event: ClientPoint) => Point;
  pixelAt: (event: ClientPoint) => Point;
  targetFrames: () => Frame[];
  checkAll: () => void;
  targetIndices: () => number[];
  finishOps: (frames: Frame[]) => void;
  colourAt: (p: Point) => PixelColour | null;
  framePalette: () => string[];
  capture: (event: PointerEvent) => void;
  startPan: (event: PointerEvent) => Gesture;
  onPointerDown: (event: PointerEvent) => void;
  onPointerMove: (event: PointerEvent) => void;
  onPointerUp: (event?: PointerEvent) => void;
  onWheel: (event: WheelEvent) => void;
};

// The frames a stroke or a key lands on: the active one and every
// checked one that is loaded and the same size.
function targetFrames(env: PointerEnv): Frame[] {
  const { active, checked } = env.live.current;
  const first = env.store.frames.get(active);
  if (!first) return [];
  const list = [first];
  checked.forEach((index) => {
    const f = env.store.frames.get(index);
    if (f && f !== first && f.width === first.width && f.height === first.height) list.push(f);
  });
  return list;
}

// After an op landed on some frames: new thumbs, a fresh full draw. What was
// saved no longer says what is on the canvas, so the button saves again.
// The work is kept a moment later, so a burst of strokes is one send.
function finishOps(env: PointerEnv, touchedFrames: Frame[]): void {
  const { store, raf, dirty } = env;
  if (store.saved) {
    store.saved = false;
    env.setSaved(false);
  }
  touchedFrames.forEach((f) => {
    f.version++;
    f.thumb = thumbOf(f);
  });
  env.keepSoon();
  if (raf.current) {
    cancelAnimationFrame(raf.current);
    raf.current = 0;
    dirty.current = null;
  }
  env.bump();
}

const capture = (env: PointerEnv, event: PointerEvent): void => viewportOf(env).setPointerCapture(event.pointerId);

// A pan: the gesture the hand returns, and the middle button's under any tool.
function startPan(env: PointerEnv, event: PointerEvent): Gesture {
  const from = viewportPoint(env, event);
  const panWas = env.live.current.pan;
  capture(env, event);
  return {
    move(sample) {
      const p = viewportPoint(env, sample);
      env.setPan({ x: panWas.x + (p.x - from.x), y: panWas.y + (p.y - from.y) });
    },
    end() {},
  };
}

function onPointerDown(env: PointerEnv, event: PointerEvent): void {
  // The middle button pans under any tool, as in Figma.
  if (event.button === 1) {
    event.preventDefault();
    env.gesture.current = startPan(env, event);
    return;
  }
  const tool = toolById(env.effectiveTool());
  const loaded = !!env.store.frames.get(env.live.current.active);
  const p = loaded && env.canvas.current ? pixelAt(env, event) : null;
  if (event.button === 2) {
    env.rightPress.current = { x: event.clientX, y: event.clientY, p, tool, event };
    capture(env, event);
    return;
  }
  if (event.button !== 0) return;
  if (env.sampler.current) {
    takeSample(env, event, p);
    return;
  }
  if (!p && !tool.withoutFrame) return;
  env.gesture.current = tool.down(env.late().ctx, event, p as Point) || null; // null only for a tool that acts withoutFrame
}

// A click with a colour picker's pipette armed: the pixel's colour, if it has one. No mousedown
// follows, so the picker keeps the focus and stays open; a see-through pixel keeps it armed (the
// press goes no further, where the picker would hear it as a press elsewhere), off the frame gives up.
function takeSample(env: PointerEnv, event: PointerEvent, p: Point | null): void {
  event.preventDefault();
  const sampler = env.sampler.current!; // armed: the press came here because it is
  const at = p && colourAt(env, p);
  if (at && at.alpha) {
    sampler.take(at.hex);
    env.sample(null);
  } else if (at) {
    event.stopPropagation();
    env.showBanner.error(t("that pixel is see-through; click one with a colour, or esc"));
  } else {
    sampler.cancel();
    env.sample(null);
  }
}

// A right press that moved is no menu: the tool's right drag starts where the press was.
function leaveRightPress(env: PointerEnv, event: PointerEvent): void {
  const right = env.rightPress.current;
  if (!right || Math.hypot(event.clientX - right.x, event.clientY - right.y) <= 3) return;
  env.rightPress.current = null;
  if (right.tool.rightDown && right.p) {
    env.gesture.current = right.tool.rightDown(env.late().ctx, right.event, right.p) || null;
  }
}

// The brush's circle follows the pointer; the pencil's square the pixel the pointer is on.
function moveCursor(env: PointerEnv, event: PointerEvent, tool: Tool, isLoaded: boolean): void {
  const cursor = env.cursorEl.current;
  if (!cursor) return;
  const now = env.live.current;
  if (tool.cursor === "pixel") {
    if (!isLoaded) return;
    const at = pixelAt(env, event);
    const reach = (tool.cursorSide!(now.settings) - 1) >> 1; // a pixel cursor says its side
    cursor.style.left = now.pan.x + (Math.floor(at.x) - reach) * now.zoom + "px";
    cursor.style.top = now.pan.y + (Math.floor(at.y) - reach) * now.zoom + "px";
    return;
  }
  const p = viewportPoint(env, event);
  cursor.style.left = p.x + "px";
  cursor.style.top = p.y + "px";
}

function onPointerMove(env: PointerEnv, event: PointerEvent): void {
  readPixel(env, event);
  const tool = toolById(env.effectiveTool());
  const isLoaded = !!env.canvas.current && !!env.store.frames.get(env.live.current.active);
  leaveRightPress(env, event);
  const sampler = env.sampler.current;
  if (sampler && isLoaded && !env.gesture.current) {
    const at = colourAt(env, pixelAt(env, event));
    if (at && at.alpha) sampler.preview(at.hex);
  }
  moveCursor(env, event, tool, isLoaded);
  const going = env.gesture.current;
  if (going) {
    const samples = going.coalesced && event.getCoalescedEvents ? event.getCoalescedEvents() : [];
    for (const sample of samples.length ? samples : [event]) going.move(sample);
    return;
  }
  if (tool.hover && isLoaded) tool.hover(env.late().ctx, pixelAt(env, event));
}

// Up, cancelled or capture lost (which follows an up): the gesture ends once. A right press let
// go where it was is the frame's menu.
function onPointerUp(env: PointerEnv, event?: PointerEvent): void {
  const right = env.rightPress.current;
  env.rightPress.current = null;
  if (right && event && event.type === "pointerup") env.late().openFrameMenu(right);
  const going = env.gesture.current;
  env.gesture.current = null;
  if (going) going.end();
}

export function makePointer(env: PointerEnv): Pointer {
  const { live } = env;
  return {
    viewportPoint: (event) => viewportPoint(env, event),
    pixelAt: (event) => pixelAt(env, event),
    targetFrames: () => targetFrames(env),
    // Read through `live`, so the keys' handler (bound once) checks the frames there are now.
    checkAll: () => env.setChecked(new Set(live.current.frames.map((f) => f.index))),
    targetIndices: () => {
      const { active, checked } = live.current;
      return [active, ...[...checked].filter((i) => i !== active)];
    },
    finishOps: (frames) => finishOps(env, frames),
    colourAt: (p) => colourAt(env, p),
    // The frame's own colours, read as a colour picker opens.
    framePalette: () => topColours(env.display.current),
    capture: (event) => capture(env, event),
    startPan: (event) => startPan(env, event),
    onPointerDown: (event) => onPointerDown(env, event),
    onPointerMove: (event) => onPointerMove(env, event),
    onPointerUp: (event) => onPointerUp(env, event),
    onWheel: (event) => {
      event.preventDefault();
      env.zoomBy(wheelStep(event), viewportPoint(env, event));
    },
  };
}
