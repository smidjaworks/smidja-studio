"use strict";

// The anchors tool: place a pivot, boxes and named points. The marks and their
// arithmetic are ../anchors.js; the placing work is ../placing.js, reached
// here through `ctx.anchors` with the half-made shapes the canvas draws.

import { html } from "../../../../lib/html.js";
import { IconAnchor } from "../../../../ui/icons.js";
import { knob } from "../../../../lib/knobs.js";
import { APPLY, PLACES, SHAPES } from "../anchors.js";
import { Pills } from "../pills.js";
import { Check } from "../../../../ui/toggles.js";

const ARROWS = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] };

function AnchorOptions({ settings, setSettings, checkedCount }) {
  return html`<span class="option-label">place</span>
    <${Pills} value=${settings.anchors.place}
      options=${PLACES} onPick=${(place) => setSettings({ anchors: { place } })} />
    <span class="option-label" title="the shape of a hurtbox or hitbox">shape</span>
    <${Pills} value=${settings.anchors.shape} options=${SHAPES}
      onPick=${(shape) => {
        // A shape is for a box: choosing one from pivot or point moves to the hurtbox.
        const box = settings.anchors.place === "hurtbox" || settings.anchors.place === "hitbox";
        setSettings({ anchors: box ? { shape } : { shape, place: "hurtbox" } });
      }} />
    <span class="option-label">apply to</span>
    <${Pills} value=${settings.anchors.apply}
      options=${APPLY.map(([key, text]) => [key, key === "checked" ? `checked · ${checkedCount}` : text])}
      onPick=${(apply) => setSettings({ anchors: { apply } })} />
    <${Check} label="pivot follows foot line" checked=${settings.anchors.follow}
      onChange=${(e) => setSettings({ anchors: { follow: e.currentTarget.checked } })} />`;
}

export default {
  id: "anchors", label: "anchors", Icon: IconAnchor, sep: true,
  hint: "click or drag to place · arrows nudge · ctrl+d copies the previous frame's marks",
  viewClass: "anchoring",
  Options: AnchorOptions,
  down: (ctx, event, p) => ctx.anchors.start(event, p),
  // The rubber band from the last polygon corner to the pointer.
  hover(ctx, p) {
    if (ctx.anchors.corners()) ctx.anchors.rubber(p);
  },
  onKey(ctx, event, key) {
    const a = ctx.anchors;
    const corners = a.corners();
    const loop = a.loop();
    if (key === "escape" && (corners || loop)) {
      a.dropDraft();
      return true;
    }
    if (key === "enter" && (corners || loop)) {
      event.preventDefault();
      corners ? a.closePolygon(corners) : a.acceptLoop();
      return true;
    }
    if (key === "backspace" && corners) {
      event.preventDefault();
      a.dropCorner();
      return true;
    }
    if (key === "delete") {
      event.preventDefault();
      a.acts.deleteMark(event.shiftKey);
      return true;
    }
    if ((event.ctrlKey || event.metaKey) && key === "d") {
      event.preventDefault();
      a.acts.copyPrevious();
      return true;
    }
    const step = ARROWS[key];
    const by = event.shiftKey ? knob("edit", "nudge_shift", 8) : 1;
    // No mark to nudge: the arrows step frames, as with any tool.
    if (step && a.nudge(step[0] * by, step[1] * by)) {
      event.preventDefault();
      return true;
    }
    return false;
  },
  // Marks have their own undo, ahead of the frame's strokes while this tool is in hand.
  history: {
    can: (ctx, dir) => !!ctx.anchors.history(dir < 0 ? "anchorHistory" : "anchorRedo").length,
    step: (ctx, dir) => (dir < 0 ? ctx.anchors.stepMarks("anchorHistory", "anchorRedo") : ctx.anchors.stepMarks("anchorRedo", "anchorHistory")),
  },
};
