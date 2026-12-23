// What a tool gets (tools/types.ts says what each part holds): its way to the frames (doc), the
// canvas (view), the settings, the selection, the anchors' placing work and the transform's.
// The editor makes it on every render and keeps it in `ctxRef` for the keys.

import { number } from "../../../ui/fields.js";
import { beginEdit } from "./model/session.js";
import { NO_SIDES, isChanged } from "./model/canvas.js";
import { angleOf } from "./transforming.js";
import type { Transforming } from "./transforming.js";
import { markDirty } from "./editor_effects.js";
import type { EditorState } from "./editor_state.js";
import type { Placing } from "./placing.js";
import type { Pointer } from "./pointer.js";
import type { Selecting } from "./selecting.js";
import { toolById } from "./tools/index.js";
import type { AnchorsCtx, ToolCtx } from "./tools/index.js";

// Made after the ctx, reached at call time.
type CtxLate = () => { selecting: Selecting; transforming: Transforming; applyTurn: () => void; applyCanvas: () => void };

// The tool in effect: the hand while space is held or the frames are changed with AI, the tool's `alt` while alt is.
export function effectiveTool(s: EditorState): string {
  const { settings, spaceHeld, altHeld, isAi } = s.live.current;
  if (spaceHeld || isAi) return "hand";
  const chosen = toolById(settings.tool);
  return altHeld && chosen.alt ? chosen.alt : chosen.id;
}

function anchorsCtx(s: EditorState, placing: Placing): AnchorsCtx {
  return {
    start: placing.startPlacing,
    corners: () => s.live.current.corners,
    loop: () => s.live.current.loop,
    history: (which) => s.store[which] || [],
    rubber: (p) => s.setRubber([Math.round(p.x), Math.round(p.y)]),
    dropDraft: () => {
      s.setCorners(null);
      s.setRubber(null);
      s.setLoop(null);
    },
    dropCorner: () => {
      const rest = (s.live.current.corners || []).slice(0, -1);
      s.setCorners(rest.length ? rest : null);
    },
    closePolygon: placing.closePolygon,
    acceptLoop: placing.acceptLoop,
    nudge: placing.nudge,
    stepMarks: placing.stepMarks,
    acts: placing.anchorActs,
  };
}

function transformCtx(s: EditorState, late: CtxLate): ToolCtx["transform"] {
  return {
    angle: () => number(s.live.current.turnText) || 0,
    setAngle: (a) => s.setTurnText(String(angleOf(a))),
    centre: () => {
      const box = late().transforming.boxOf(s.store.frames.get(s.live.current.active));
      return box && { x: box.x + box.w / 2, y: box.y + box.h / 2 };
    },
    pending: () => !!((number(s.live.current.turnText) ?? 0) % 360),
    apply: () => late().applyTurn(),
    cancel: () => s.setTurnText(""),
  };
}

function canvasCtx(s: EditorState, late: CtxLate): ToolCtx["canvas"] {
  return {
    sides: () => s.live.current.sides,
    setSides: s.setSides,
    pending: () => isChanged(s.live.current.sides),
    apply: () => late().applyCanvas(),
    cancel: () => { s.setSides(NO_SIDES); s.setRoom(null); },
  };
}

export function makeToolCtx(s: EditorState, pointer: Pointer, placing: Placing, late: CtxLate): ToolCtx {
  const { store, live } = s;
  return {
    doc: {
      frame: () => store.frames.get(live.current.active),
      targets: pointer.targetFrames,
      // A tool changed `rect` of a frame: drawn at once if it is the frame on the canvas.
      edit: (frames, roles) => beginEdit(frames, roles, (f, rect) => f.index === live.current.active && markDirty(s, rect)),
      commit: (session, label) => pointer.finishOps(session.commit(label)),
    },
    view: { pixelAt: pointer.pixelAt, colourAt: pointer.colourAt, capture: pointer.capture, startPan: pointer.startPan, zoom: () => live.current.zoom },
    settings: { get: () => live.current.settings, set: s.setSettings },
    // Reached at call time: the selection's actions are made after this (selecting.ts).
    selection: {
      pick: (pick, how) => late().selecting.pickSelection(pick, how),
      nudge: (dx, dy) => late().selecting.nudgeSelection(dx, dy),
      loop: s.setSelLoop,
    },
    anchors: anchorsCtx(s, placing),
    // Reached at call time: the transform's work is made after this (transforming.ts).
    transform: transformCtx(s, late),
    canvas: canvasCtx(s, late),
  };
}
