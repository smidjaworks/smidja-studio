"use strict";

// The anchors tool's placing work: what a press, a drag, a click on a polygon corner, a freehand
// loop, the arrows and the anchors section's buttons do to the marks. The marks and their
// arithmetic are anchors.js; the half-made shapes the canvas draws (a box being dragged, polygon
// corners, the loop) are state the editor keeps and hands in through `env` with the rest of what
// placing needs. tools/anchors.js reaches this through `ctx.anchors`.

import * as marks from "./anchors.js";
import { plural } from "../../../lib/format.js";

export function makePlacing(env) {
  const { store, live, surveyRef, setSaved, bump, setSettings, setAnchors, showBanner, capture, pixelAt, targetIndices, lassoPts, lastCorner, setDraft, setLasso, setLoop, setCorners, setRubber } = env;

  const frameIndices = () => live.current.frames.map((f) => f.index);
  // The frames a mark lands on, by the options bar's "apply to".
  const anchorTargets = () => {
    const apply = live.current.settings.anchors.apply;
    if (apply === "all") return frameIndices();
    if (apply === "checked") return targetIndices();
    return [live.current.active];
  };
  const setHeld = (next) => {
    store.anchors = next;
    if (store.saved) {
      store.saved = false;
      setSaved(false);
    }
    bump();
  };
  const currentMarks = () => store.anchors || marks.empty();
  // The marks before a gesture, so ctrl+z with the anchors tool in hand takes the gesture back.
  const snapshot = () => {
    store.anchorHistory = [...(store.anchorHistory || []).slice(-49), currentMarks()];
    store.anchorRedo = [];
  };
  const stepMarks = (from, to) => {
    const list = store[from] || [];
    if (!list.length) return false;
    store[to] = [...(store[to] || []), currentMarks()];
    store[from] = list.slice(0, -1);
    setHeld(list[list.length - 1]);
    return true;
  };
  const frameSize = () => {
    const f = store.frames.get(live.current.active);
    return f ? { width: f.width, height: f.height } : null;
  };
  const surveyed = (index) => {
    const f = surveyRef.current && surveyRef.current.frames[index];
    return f && f.height ? f : null;
  };
  const clampPair = (v, size) => [Math.max(0, Math.min(size.width, v[0])), Math.max(0, Math.min(size.height, v[1]))];
  const clampBox = (v, size) => {
    const x = Math.max(0, Math.min(size.width - 1, v[0]));
    const y = Math.max(0, Math.min(size.height - 1, v[1]));
    return [x, y, Math.max(1, Math.min(size.width - x, v[2])), Math.max(1, Math.min(size.height - y, v[3]))];
  };
  const clampShape = (v, size) => {
    if (Array.isArray(v)) return clampBox(v, size);
    if (v.points) return { ...v, points: v.points.map((q) => clampPair(q, size)) };
    return { ...v, box: clampBox(v.box, size) };
  };
  const pointName = () => live.current.settings.anchors.point || currentMarks().points[0] || "";

  // What the tool puts at a pixel; a pivot follows each target's feet when asked to.
  function put(kind, value, name = "") {
    const set = live.current.settings.anchors;
    const size = frameSize();
    if (!size) return;
    let make;
    if (kind === "pivot") {
      const at = clampPair(value, size);
      make = (index) => {
        const s = set.follow ? surveyed(index) : null;
        return s ? [at[0], s.foot + 1] : at;
      };
    } else if (kind === "point") {
      make = clampPair(value, size);
    } else {
      make = clampShape(value, size);
    }
    setHeld(marks.place(currentMarks(), anchorTargets(), kind, make, name));
  }

  const BOX_KINDS = ["hurtbox", "hitbox"];

  // The corner of a polygon within a few screen pixels of `p`, or -1.
  const cornerNear = (points, p) => points.findIndex((q) => Math.hypot(q[0] - p.x, q[1] - p.y) * live.current.zoom <= 9);

  // A press with the anchors tool; the gesture that follows its drag, or nothing for a click.
  function startPlacing(event, p) {
    const set = live.current.settings.anchors;
    const size = frameSize();
    const at = { x: Math.round(p.x), y: Math.round(p.y) };
    if (set.place === "point" && !pointName()) {
      setSettings({ section: "anchors" });
      showBanner.error("name a point in the anchors section first (hand, head, muzzle ...)");
      return null;
    }
    const kind = set.place;
    if (BOX_KINDS.includes(kind)) {
      // A polygon already there gives up a corner to a drag.
      const there = marks.entryOf(currentMarks(), live.current.active)[kind];
      const i = there && there.points && !live.current.corners ? cornerNear(there.points, p) : -1;
      if (i >= 0) {
        snapshot();
        capture(event);
        const corner = { kind, i };
        return { move: (sample) => moveCorner(corner, pixelAt(sample)), end() {} };
      }
      if (set.shape === "polygon") {
        addCorner(at);
        return null;
      }
      if (set.shape === "freehand") {
        lassoPts.current = [[p.x, p.y]];
        setLoop(null);
        setLasso([[p.x, p.y]]);
        return placingGesture(event, { kind, freehand: true });
      }
    }
    snapshot();
    const going = { kind, start: at, name: kind === "point" ? pointName() : "", shape: set.shape };
    if (BOX_KINDS.includes(kind)) setDraft(marks.boxBetween(at, at, size));
    else put(kind, [at.x, at.y], going.name);
    return placingGesture(event, going);
  }

  function placingGesture(event, going) {
    capture(event);
    return { move: (sample) => keepPlacing(going, pixelAt(sample)), end: () => endPlacing(going) };
  }

  function keepPlacing(going, p) {
    const size = frameSize();
    const at = { x: Math.round(p.x), y: Math.round(p.y) };
    if (going.freehand) {
      const last = lassoPts.current[lassoPts.current.length - 1];
      if (Math.hypot(last[0] - p.x, last[1] - p.y) * live.current.zoom >= 3) {
        lassoPts.current.push([p.x, p.y]);
        setLasso([...lassoPts.current]);
      }
    } else if (BOX_KINDS.includes(going.kind)) setDraft(marks.boxBetween(going.start, at, size));
    else put(going.kind, [at.x, at.y], going.name);
  }

  function endPlacing(going) {
    if (going.freehand) {
      const path = lassoPts.current;
      setLasso(null);
      if (path.length >= 3) setLoop(path);
      return;
    }
    if (BOX_KINDS.includes(going.kind)) {
      setDraft((box) => {
        if (box) put(going.kind, marks.withShape(going.shape, box));
        return null;
      });
    }
  }

  // A click with the polygon shape: another corner, or the one that closes it.
  function addCorner(at) {
    const list = live.current.corners || [];
    const zoom = live.current.zoom;
    const near = (q, d) => Math.hypot(q[0] - at.x, q[1] - at.y) * zoom <= d;
    const now = performance.now();
    const doubled = lastCorner.current && now - lastCorner.current < 400 && list.length >= 3 && near(list[list.length - 1], 4);
    lastCorner.current = now;
    if (list.length >= 3 && (near(list[0], 10) || doubled)) {
      closePolygon(list);
      return;
    }
    if (list.some((q) => q[0] === at.x && q[1] === at.y)) return;
    setCorners([...list, [at.x, at.y]]);
    setRubber([at.x, at.y]);
  }

  function closePolygon(list) {
    const size = frameSize();
    const poly = size && marks.polygonFrom(list, size);
    if (!poly || marks.selfIntersects(poly.points)) {
      showBanner.error("those corners enclose no area or cross each other; click them in order round the outline");
      return;
    }
    snapshot();
    put(live.current.settings.anchors.place, poly);
    setCorners(null);
    setRubber(null);
  }

  // A corner dragged: the outline follows unless it would cross itself.
  function moveCorner(going, p) {
    const size = frameSize();
    const here = marks.entryOf(currentMarks(), live.current.active)[going.kind];
    if (!size || !here || !here.points) return;
    const to = clampPair([Math.round(p.x), Math.round(p.y)], size);
    const points = here.points.map((q, i) => (i === going.i ? to : q));
    if (!marks.selfIntersects(points)) put(going.kind, { shape: "polygon", points });
  }

  // The loop, as the polygon the simplify slider asks for.
  const loopShape = () => {
    const size = frameSize();
    const keep = Math.round(marks.MAX_CORNERS - (live.current.settings.anchors.simplify / 100) * (marks.MAX_CORNERS - 3));
    return live.current.loop && size ? marks.polygonFrom(live.current.loop, size, keep, live.current.settings.anchors.convex) : null;
  };
  const acceptLoop = () => {
    const shape = loopShape();
    if (!shape) {
      showBanner.error("that loop encloses no area; draw it again");
      return;
    }
    snapshot();
    put(live.current.settings.anchors.place, shape);
    setLoop(null);
  };

  // Typed numbers, buttons and keys on the marks.
  const anchorActs = {
    set: (kind, value, name = "") => put(kind, value, name),
    clear: (kind, name = "") => {
      snapshot();
      setHeld(marks.clear(currentMarks(), anchorTargets(), kind, name));
    },
    // From the clear menu: one kind of mark (or all) off every frame, or off this frame only.
    clearScope: (scope, here) => {
      const held = currentMarks();
      const a = live.current.active;
      const n = marks.countOf(held, scope, here ? a : null);
      if (!n) return;
      snapshot();
      setHeld(marks.clearKind(held, scope, here ? [a] : undefined));
      showBanner.done(`removed ${plural(n, "mark")}${here ? ` from frame ${a + 1}` : ""}; ctrl+z brings ${n === 1 ? "it" : "them"} back`);
    },
    // Del takes the mark the tool is set to; Shift+Del every mark on the frame.
    deleteMark: (whole) => {
      const set = live.current.settings.anchors;
      const a = live.current.active;
      const here = marks.entryOf(currentMarks(), a);
      if (whole) return anchorActs.clearScope("all", true);
      const present = set.place === "point" ? (here.points || {})[set.point] : here[set.place];
      if (!present) return;
      anchorActs.clear(set.place, set.point);
    },
    add: (kind) => {
      const size = frameSize();
      const s = surveyed(live.current.active);
      if (!size) return;
      if (kind === "pivot") {
        put("pivot", s ? marks.footPivot(s) : [Math.round(size.width / 2), size.height]);
      } else if (s) {
        const wide = kind === "hitbox" ? Math.max(1, Math.round(s.width / 3)) : s.width;
        put(kind, [kind === "hitbox" ? s.left + s.width : s.left, s.top, wide, s.height]);
      } else {
        put(kind, [Math.round(size.width / 4), Math.round(size.height / 4), Math.round(size.width / 2), Math.round(size.height / 2)]);
      }
    },
    copyPrevious: () => {
      const a = live.current.active;
      if (a > 0) snapshot();
      if (a > 0) setHeld(marks.copyFrom(currentMarks(), a - 1, a));
    },
    pick: (name) => setAnchors({ point: name, place: "point" }),
    // The selected box's outline as its convex hull.
    makeConvex: (kind) => {
      const there = marks.entryOf(currentMarks(), live.current.active)[kind];
      const hull = there && there.points && marks.convexOf(there);
      if (!hull) return;
      snapshot();
      put(kind, hull);
    },
    drop: (name) => {
      snapshot();
      setHeld(marks.removePoint(currentMarks(), name));
    },
    addName: (name) => {
      snapshot();
      setHeld(marks.addPoint(currentMarks(), name));
      setAnchors({ point: name, place: "point" });
    },
  };

  // Arrow keys move the selected mark; false when there is none on this frame, so they step frames.
  function nudge(dx, dy) {
    const set = live.current.settings.anchors;
    const size = frameSize();
    const here = marks.entryOf(currentMarks(), live.current.active);
    const name = pointName();
    const present = set.place === "point" ? (here.points || {})[name] : here[set.place];
    if (!size || !present) return false;
    setHeld(marks.move(currentMarks(), anchorTargets(), set.place, name, dx, dy, size));
    return true;
  }


  return { frameIndices, anchorTargets, setHeld, currentMarks, snapshot, stepMarks, frameSize, surveyed, clampPair, clampBox, clampShape, pointName, put, BOX_KINDS, cornerNear, startPlacing, placingGesture, keepPlacing, endPlacing, addCorner, closePolygon, moveCorner, loopShape, acceptLoop, anchorActs, nudge };
}
