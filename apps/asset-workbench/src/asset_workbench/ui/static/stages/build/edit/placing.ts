// The anchors tool's placing work: what a press, a drag, a click on a polygon corner, a freehand
// loop and the arrows do to the marks (the anchors section's buttons are placing_acts.ts). The marks
// and their arithmetic are anchors.ts, the marks held and `put` placing_marks.ts; the half-made
// shapes the canvas draws (a box being dragged, polygon corners, the loop) are state the editor
// keeps and hands in through `env` with the rest of what placing needs. tools/anchors.tsx reaches this through `ctx.anchors`.

import * as marks from "./anchors.js";
import type { MarkKind, Measured, Polygon } from "./anchors.js";
import { anchorTargets, clampPair, frameIndices, frameSize, marksHeld, pointName, put, surveyed } from "./placing_marks.js";
import type { MarksHeld, PlaceCtx, PlacingEnv } from "./placing_marks.js";
import { makeAnchorActs } from "./placing_acts.js";
import type { AnchorActs } from "./placing_acts.js";
import type { Gesture } from "./tools/types.js";
import type { Point } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

type Going =
  | { freehand: true; kind: MarkKind }
  | { freehand?: false; kind: MarkKind; start: Point; name: string; shape: string };

const BOX_KINDS: MarkKind[] = ["hurtbox", "hitbox"];

const roundPoint = (p: Point): Point => ({ x: Math.round(p.x), y: Math.round(p.y) });

// The corner of a polygon within a few screen pixels of `p`, or -1.
const cornerNear = (at: PlaceCtx, points: number[][], p: Point): number =>
  points.findIndex((q) => Math.hypot(q[0] - p.x, q[1] - p.y) * at.live.current.zoom <= 9);

// A press on a box kind: a polygon's corner taken to a drag, a polygon corner added, or a freehand
// loop begun; undefined when it is a plain box, dragged out as any other mark.
function startOnBox(at: PlaceCtx, event: PointerEvent, p: Point, kind: MarkKind): Gesture | null | undefined {
  const shape = at.live.current.settings.anchors.shape;
  const there = marks.entryOf(at.currentMarks(), at.live.current.active)[kind as "hurtbox" | "hitbox"]; // a box kind
  const i = there && !Array.isArray(there) && "points" in there && !at.live.current.corners ? cornerNear(at, there.points, p) : -1;
  if (i >= 0) {
    at.snapshot();
    at.capture(event);
    return { move: (sample) => moveCorner(at, kind, i, at.pixelAt(sample)), end() {} };
  }
  if (shape === "polygon") {
    addCorner(at, roundPoint(p));
    return null;
  }
  if (shape !== "freehand") return undefined;
  at.lassoPts.current = [[p.x, p.y]];
  at.setLoop(null);
  at.setLasso([[p.x, p.y]]);
  return placingGesture(at, event, { kind, freehand: true });
}

// A press with the anchors tool; the gesture that follows its drag, or nothing for a click.
export function startPlacing(at: PlaceCtx, event: PointerEvent, p: Point): Gesture | null {
  const set = at.live.current.settings.anchors;
  const start = roundPoint(p);
  if (set.place === "point" && !pointName(at)) {
    at.showTab("anchors");
    at.showBanner.error(t("name a point in the anchors tab first (hand, head, muzzle ...)"));
    return null;
  }
  const kind = set.place;
  if (BOX_KINDS.includes(kind)) {
    const onBox = startOnBox(at, event, p, kind);
    if (onBox !== undefined) return onBox;
  }
  at.snapshot();
  const going: Going = { kind, start, name: kind === "point" ? pointName(at) : "", shape: set.shape };
  if (BOX_KINDS.includes(kind)) at.setDraft(marks.boxBetween(start, start, frameSize(at)!)); // a press lands only on a frame held
  else put(at, kind, [start.x, start.y], going.name);
  return placingGesture(at, event, going);
}

function placingGesture(at: PlaceCtx, event: PointerEvent, going: Going): Gesture {
  at.capture(event);
  return { move: (sample) => keepPlacing(at, going, at.pixelAt(sample)), end: () => endPlacing(at, going) };
}

function keepPlacing(at: PlaceCtx, going: Going, p: Point): void {
  if (going.freehand) {
    const points = at.lassoPts.current;
    const last = points[points.length - 1];
    if (Math.hypot(last[0] - p.x, last[1] - p.y) * at.live.current.zoom >= 3) {
      points.push([p.x, p.y]);
      at.setLasso([...points]);
    }
    return;
  }
  const here = roundPoint(p);
  if (BOX_KINDS.includes(going.kind)) at.setDraft(marks.boxBetween(going.start, here, frameSize(at)!)); // the frame pressed on
  else put(at, going.kind, [here.x, here.y], going.name);
}

function endPlacing(at: PlaceCtx, going: Going): void {
  if (going.freehand) {
    const path = at.lassoPts.current;
    at.setLasso(null);
    if (path.length >= 3) at.setLoop(path);
    return;
  }
  if (BOX_KINDS.includes(going.kind)) {
    at.setDraft((box) => {
      if (box) put(at, going.kind, marks.withShape(going.shape, box));
      return null;
    });
  }
}

// A click with the polygon shape: another corner, or the one that closes it.
function addCorner(at: PlaceCtx, p: Point): void {
  const list = at.live.current.corners || [];
  const zoom = at.live.current.zoom;
  const near = (q: number[], d: number) => Math.hypot(q[0] - p.x, q[1] - p.y) * zoom <= d;
  const now = performance.now();
  const doubled = !!at.lastCorner.current && now - at.lastCorner.current < 400 && list.length >= 3 && near(list[list.length - 1], 4);
  at.lastCorner.current = now;
  if (list.length >= 3 && (near(list[0], 10) || doubled)) {
    closePolygon(at, list);
    return;
  }
  if (list.some((q) => q[0] === p.x && q[1] === p.y)) return;
  at.setCorners([...list, [p.x, p.y]]);
  at.setRubber([p.x, p.y]);
}

export function closePolygon(at: PlaceCtx, list: number[][]): void {
  const size = frameSize(at);
  const poly = size && marks.polygonFrom(list, size);
  if (!poly || marks.selfIntersects(poly.points)) {
    at.showBanner.error(t("those corners enclose no area or cross each other; click them in order round the outline"));
    return;
  }
  at.snapshot();
  put(at, at.live.current.settings.anchors.place, poly);
  at.setCorners(null);
  at.setRubber(null);
}

// A corner dragged: the outline follows unless it would cross itself.
function moveCorner(at: PlaceCtx, kind: MarkKind, i: number, p: Point): void {
  const size = frameSize(at);
  const here = marks.entryOf(at.currentMarks(), at.live.current.active)[kind as "hurtbox" | "hitbox"]; // a box kind
  if (!size || !here || Array.isArray(here) || !("points" in here)) return;
  const to = clampPair([Math.round(p.x), Math.round(p.y)], size);
  const points = here.points.map((q, k) => (k === i ? to : q));
  if (!marks.selfIntersects(points)) put(at, kind, { shape: "polygon", points });
}

// The loop, as the polygon the simplify slider asks for.
export function loopShape(at: PlaceCtx): Polygon | null {
  const size = frameSize(at);
  const { simplify, convex } = at.live.current.settings.anchors;
  const keep = Math.round(marks.MAX_CORNERS - (simplify / 100) * (marks.MAX_CORNERS - 3));
  return at.live.current.loop && size ? marks.polygonFrom(at.live.current.loop, size, keep, convex) : null;
}

export function acceptLoop(at: PlaceCtx): void {
  const shape = loopShape(at);
  if (!shape) {
    at.showBanner.error(t("that loop encloses no area; draw it again"));
    return;
  }
  at.snapshot();
  put(at, at.live.current.settings.anchors.place, shape);
  at.setLoop(null);
}

// Arrow keys move the selected mark; false when there is none on this frame, so they step frames.
function nudge(at: PlaceCtx, dx: number, dy: number): boolean {
  const set = at.live.current.settings.anchors;
  const size = frameSize(at);
  const here = marks.entryOf(at.currentMarks(), at.live.current.active);
  const name = pointName(at);
  const present = set.place === "point" ? (here.points || {})[name] : here[set.place];
  if (!size || !present) return false;
  at.setHeld(marks.move(at.currentMarks(), anchorTargets(at), set.place, name, dx, dy, size));
  return true;
}

export type Placing = MarksHeld & {
  frameIndices: () => number[];
  surveyed: (index: number) => Measured | null;
  startPlacing: (event: PointerEvent, p: Point) => Gesture | null;
  closePolygon: (list: number[][]) => void;
  loopShape: () => Polygon | null;
  acceptLoop: () => void;
  anchorActs: AnchorActs;
  nudge: (dx: number, dy: number) => boolean;
};

export function makePlacing(env: PlacingEnv): Placing {
  const held = marksHeld(env);
  const at: PlaceCtx = { ...env, ...held };
  return {
    ...held,
    frameIndices: () => frameIndices(at),
    surveyed: (index) => surveyed(at, index),
    startPlacing: (event, p) => startPlacing(at, event, p),
    closePolygon: (list) => closePolygon(at, list),
    loopShape: () => loopShape(at),
    acceptLoop: () => acceptLoop(at),
    anchorActs: makeAnchorActs(at),
    nudge: (dx, dy) => nudge(at, dx, dy),
  };
}
