// The anchors section's buttons, typed numbers and keys on the marks (placing.ts is the pointer's
// work): set or clear a mark, clear a kind off this frame or the set, add one where the character
// stands, copy the previous frame's, name and drop points, make an outline convex.

import * as marks from "./anchors.js";
import type { ClearScope, MarkBox, MarkKind } from "./anchors.js";
import { anchorTargets, frameSize, put, surveyed } from "./placing_marks.js";
import type { PlaceCtx } from "./placing_marks.js";
import { tn } from "../../../lib/i18n.js";

export type AnchorActs = {
  set: (kind: MarkKind, value: MarkBox, name?: string) => void;
  clear: (kind: MarkKind, name?: string) => void;
  clearScope: (scope: ClearScope, here: boolean) => void;
  deleteMark: (whole: boolean) => void;
  add: (kind: MarkKind) => void;
  copyPrevious: () => void;
  pick: (name: string) => void;
  makeConvex: (kind: MarkKind) => void;
  drop: (name: string) => void;
  addName: (name: string) => void;
};

function clearMark(at: PlaceCtx, kind: MarkKind, name = ""): void {
  at.snapshot();
  at.setHeld(marks.clear(at.currentMarks(), anchorTargets(at), kind, name));
}

// From the clear menu: one kind of mark (or all) off every frame, or off this frame only.
function clearScope(at: PlaceCtx, scope: ClearScope, here: boolean): void {
  const held = at.currentMarks();
  const active = at.live.current.active;
  const n = marks.countOf(held, scope, here ? active : null);
  if (!n) return;
  at.snapshot();
  at.setHeld(marks.clearKind(held, scope, here ? [active] : undefined));
  at.showBanner.done(here
    ? tn(n, "removed {n} mark from frame {frame}; ctrl+z brings it back", "removed {n} marks from frame {frame}; ctrl+z brings them back", { frame: active + 1 })
    : tn(n, "removed {n} mark; ctrl+z brings it back", "removed {n} marks; ctrl+z brings them back"));
}

// Del takes the mark the tool is set to; Shift+Del every mark on the frame.
function deleteMark(at: PlaceCtx, whole: boolean): void {
  const set = at.live.current.settings.anchors;
  const here = marks.entryOf(at.currentMarks(), at.live.current.active);
  if (whole) return clearScope(at, "all", true);
  const present = set.place === "point" ? (here.points || {})[set.point] : here[set.place];
  if (!present) return;
  clearMark(at, set.place, set.point);
}

// A mark of `kind` where the character stands, or in the middle of the frame when it is not measured.
function addMark(at: PlaceCtx, kind: MarkKind): void {
  const size = frameSize(at);
  const s = surveyed(at, at.live.current.active);
  if (!size) return;
  if (kind === "pivot") {
    put(at, "pivot", s ? marks.footPivot(s) : [Math.round(size.width / 2), size.height]);
  } else if (s) {
    const wide = kind === "hitbox" ? Math.max(1, Math.round(s.width / 3)) : s.width;
    put(at, kind, [kind === "hitbox" ? s.left + s.width : s.left, s.top, wide, s.height]);
  } else {
    put(at, kind, [Math.round(size.width / 4), Math.round(size.height / 4), Math.round(size.width / 2), Math.round(size.height / 2)]);
  }
}

// The selected box's outline as its convex hull.
function makeConvex(at: PlaceCtx, kind: MarkKind): void {
  const there = marks.entryOf(at.currentMarks(), at.live.current.active)[kind as "hurtbox" | "hitbox"]; // only a box has an outline
  const hull = there && !Array.isArray(there) && "points" in there && marks.convexOf(there);
  if (!hull) return;
  at.snapshot();
  put(at, kind, hull);
}

function copyPrevious(at: PlaceCtx): void {
  const active = at.live.current.active;
  if (active > 0) at.snapshot();
  if (active > 0) at.setHeld(marks.copyFrom(at.currentMarks(), active - 1, active));
}

export function makeAnchorActs(at: PlaceCtx): AnchorActs {
  return {
    set: (kind, value, name = "") => put(at, kind, value, name),
    clear: (kind, name = "") => clearMark(at, kind, name),
    clearScope: (scope, here) => clearScope(at, scope, here),
    deleteMark: (whole) => deleteMark(at, whole),
    add: (kind) => addMark(at, kind),
    copyPrevious: () => copyPrevious(at),
    pick: (name) => at.setAnchors({ point: name, place: "point" }),
    makeConvex: (kind) => makeConvex(at, kind),
    drop: (name) => {
      at.snapshot();
      at.setHeld(marks.removePoint(at.currentMarks(), name));
    },
    addName: (name) => {
      at.snapshot();
      at.setHeld(marks.addPoint(at.currentMarks(), name));
      at.setAnchors({ point: name, place: "point" });
    },
  };
}
