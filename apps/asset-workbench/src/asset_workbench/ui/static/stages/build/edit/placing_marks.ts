// The marks the anchors tool places, as placing.ts and placing_acts.ts both reach them: what placing
// is handed (`PlacingEnv`), the marks held with their undo, the frames a mark lands on, and `put`,
// which lays a mark on them clamped to the frame.

import * as marks from "./anchors.js";
import type { MarkBox, MarkKind, Marks, MarkValue, Measured } from "./anchors.js";
import type { Toaster } from "../../../ui/banner.js";
import type { AnchorSettings } from "./settings.js";
import type { EditStore, MarkStack } from "./store.js";
import type { Live, Survey } from "./live.js";
import type { Point, Size } from "./model/types.js";

export type PlacingEnv = {
  store: EditStore;
  live: Live;
  surveyRef: { current: Survey | null };
  setSaved: StateSetter<boolean>;
  bump: () => void;
  showTab: (id: string) => void;
  setAnchors: (patch: Partial<AnchorSettings>) => void;
  showBanner: Toaster;
  capture: (event: PointerEvent) => void;
  pixelAt: (event: { clientX: number; clientY: number }) => Point;
  targetIndices: () => number[];
  lassoPts: { current: number[][] };
  lastCorner: { current: number | null };
  setDraft: StateSetter<number[] | null>;
  setLasso: StateSetter<number[][] | null>;
  setLoop: StateSetter<number[][] | null>;
  setCorners: StateSetter<number[][] | null>;
  setRubber: StateSetter<number[] | null>;
};

// The marks as the store holds them, and the ways to change them with an undo step.
export type MarksHeld = {
  currentMarks: () => Marks;
  setHeld: (next: Marks) => void;
  snapshot: () => void;
  stepMarks: (from: MarkStack, to: MarkStack) => boolean;
};

// What every placing function reads: the editor's env and the marks held.
export type PlaceCtx = PlacingEnv & MarksHeld;

export const clampPair = (v: number[], size: Size): number[] =>
  [Math.max(0, Math.min(size.width, v[0])), Math.max(0, Math.min(size.height, v[1]))];

const clampBox = (v: number[], size: Size): number[] => {
  const x = Math.max(0, Math.min(size.width - 1, v[0]));
  const y = Math.max(0, Math.min(size.height - 1, v[1]));
  return [x, y, Math.max(1, Math.min(size.width - x, v[2])), Math.max(1, Math.min(size.height - y, v[3]))];
};

const clampShape = (v: MarkBox, size: Size): MarkBox => {
  if (Array.isArray(v)) return clampBox(v, size);
  if ("points" in v) return { ...v, points: v.points.map((q) => clampPair(q, size)) };
  return { ...v, box: clampBox(v.box, size) };
};

export function marksHeld({ store, setSaved, bump }: PlacingEnv): MarksHeld {
  const currentMarks = () => store.anchors || marks.empty();
  const setHeld = (next: Marks) => {
    store.anchors = next;
    if (store.saved) {
      store.saved = false;
      setSaved(false);
    }
    bump();
  };
  // The marks before a gesture, so ctrl+z with the anchors tool in hand takes the gesture back.
  const snapshot = () => {
    store.anchorHistory = [...(store.anchorHistory || []).slice(-49), currentMarks()];
    store.anchorRedo = [];
  };
  const stepMarks = (from: MarkStack, to: MarkStack) => {
    const list = store[from] || [];
    if (!list.length) return false;
    store[to] = [...(store[to] || []), currentMarks()];
    store[from] = list.slice(0, -1);
    setHeld(list[list.length - 1]);
    return true;
  };
  return { currentMarks, setHeld, snapshot, stepMarks };
}

export const frameIndices = (at: PlaceCtx): number[] => at.live.current.frames.map((f) => f.index);

// The frames a mark lands on, by the options bar's "apply to".
export function anchorTargets(at: PlaceCtx): number[] {
  const apply = at.live.current.settings.anchors.apply;
  if (apply === "all") return frameIndices(at);
  if (apply === "checked") return at.targetIndices();
  return [at.live.current.active];
}

export function frameSize(at: PlaceCtx): Size | null {
  const f = at.store.frames.get(at.live.current.active);
  return f ? { width: f.width, height: f.height } : null;
}

export function surveyed(at: PlaceCtx, index: number): Measured | null {
  const f = at.surveyRef.current && at.surveyRef.current.frames[index];
  return marks.isMeasured(f) ? f : null;
}

export const pointName = (at: PlaceCtx): string => at.live.current.settings.anchors.point || at.currentMarks().points[0] || "";

// What the tool puts at a pixel; a pivot follows each target's feet when asked to.
export function put(at: PlaceCtx, kind: MarkKind, value: MarkBox, name = ""): void {
  const set = at.live.current.settings.anchors;
  const size = frameSize(at);
  if (!size) return;
  let make: MarkValue;
  if (kind === "pivot") {
    const pair = clampPair(value as number[], size); // a pivot is placed as [x, y]
    make = (index: number) => {
      const s = set.follow ? surveyed(at, index) : null;
      return s ? [pair[0], s.foot + 1] : pair;
    };
  } else if (kind === "point") {
    make = clampPair(value as number[], size); // a point is placed as [x, y]
  } else {
    make = clampShape(value, size);
  }
  at.setHeld(marks.place(at.currentMarks(), anchorTargets(at), kind, make, name));
}
