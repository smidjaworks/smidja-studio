// One change to some frames' layers as a tool makes it: what each target was when it began, the
// rect it has touched so far, and one history step per target when it is committed. A tool asks
// for one through `ctx.doc.edit(frames, roles)` (roles as model/layers.ts ROLES names them), writes
// the role layers' pixels, says where with `touched`, and ends with `ctx.doc.commit(session, label)`.

import { unionRect } from "../pixels.js";
import { recordPatch, layersNow } from "./history.js";
import { layerFor } from "./layers.js";
import type { Role, RoleLayers } from "./layers.js";
import type { Frame, Pixels, Rect } from "./types.js";

// What a stamp does to one pixel `i` (its RGBA offset `j`) at coverage `c`.
export type PixelApply = (i: number, j: number, c: number) => void;

// One frame of a session: its role layers, what they were, the rect touched, and the stamp a tool
// set on it for the stroke (`apply`).
export type Target = {
  frame: Frame;
  ids: string[];
  layers: RoleLayers;
  before: Record<string, Pixels>;
  rect: Rect | null;
  apply?: PixelApply;
};

export type Session = {
  targets: Target[];
  touched: (target: Target, rect: Rect | null) => void;
  commit: (label: string) => Frame[];
};

// A role can stand for several layers (`paints`); its target entry is then a list. Every role is
// read, whichever were asked for, so a target's `layers` is whole (the frame keeps one of each).
function targetOf(frame: Frame, roles: Role[]): Target {
  const ids = [...new Set(roles.flatMap((role) => [layerFor(frame, role)].flat().map((layer) => layer.id)))];
  const layers: RoleLayers = { cut: layerFor(frame, "cut"), paint: layerFor(frame, "paint"), paints: layerFor(frame, "paints") };
  return { frame, ids, layers, before: layersNow(frame, ids), rect: null };
}

export function beginEdit(frames: Frame[], roles: Role[], drew: (frame: Frame, rect: Rect) => void): Session {
  const targets = frames.map((frame) => targetOf(frame, roles));
  return {
    targets,
    // `rect` of the target's frame changed: grown into what the step records, and drawn.
    touched(target, rect) {
      if (!rect) return;
      target.rect = unionRect(target.rect, rect);
      drew(target.frame, rect);
    },
    // A history step called `label` on every target that changed; those frames.
    commit(label) {
      const changed: Frame[] = [];
      for (const target of targets) {
        if (!target.rect) continue;
        recordPatch(target.frame, label, target.ids, target.rect, target.before);
        changed.push(target.frame);
      }
      return changed;
    },
  };
}
