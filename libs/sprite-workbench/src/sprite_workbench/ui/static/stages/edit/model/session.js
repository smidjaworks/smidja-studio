"use strict";

// One change to some frames' layers as a tool makes it: what each target was when it began, the
// rect it has touched so far, and one history step per target when it is committed. A tool asks
// for one through `ctx.doc.edit(frames, roles)` (roles as model/layers.js ROLES names them), writes
// the role layers' pixels, says where with `touched`, and ends with `ctx.doc.commit(session, label)`.

import { unionRect } from "../pixels.js";
import { recordPatch, layersNow } from "./history.js";
import { layerFor } from "./layers.js";

// A role can stand for several layers (`paints`); its target entry is then a list.
export function beginEdit(frames, roles, drew) {
  const targets = frames.map((frame) => {
    const ids = [...new Set(roles.flatMap((role) => [layerFor(frame, role)].flat().map((layer) => layer.id)))];
    return { frame, ids, layers: Object.fromEntries(roles.map((role) => [role, layerFor(frame, role)])), before: layersNow(frame, ids), rect: null };
  });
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
      const changed = [];
      for (const target of targets) {
        if (!target.rect) continue;
        recordPatch(target.frame, label, target.ids, target.rect, target.before);
        changed.push(target.frame);
      }
      return changed;
    },
  };
}
