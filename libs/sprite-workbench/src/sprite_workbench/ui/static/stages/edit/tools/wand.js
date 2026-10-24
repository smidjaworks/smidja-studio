"use strict";

// The magic eraser: one click clears a colour region, on this frame or the checked batch.

import { html } from "../../../html.js";
import { Check, Slider } from "../../../components.js";
import { IconWand } from "../../../icons.js";
import { recordWand } from "../store.js";
import { wand } from "./paint.js";

function WandOptions({ settings, setSettings }) {
  return html`<${Slider} layout="option" label="tolerance" min="0" max="100" value=${settings.tolerance}
      onInput=${(e) => setSettings({ tolerance: Number(e.currentTarget.value) })} />
    <${Check} label="contiguous" checked=${settings.contiguous}
      onChange=${(e) => setSettings({ contiguous: e.currentTarget.checked })} />`;
}

export default {
  id: "wand", label: "magic eraser", Icon: IconWand, key: "w",
  hint: "click a colour region to erase it",
  Options: WandOptions,
  down(ctx, event, p) {
    const f0 = ctx.frame();
    const px = Math.floor(p.x);
    const py = Math.floor(p.y);
    if (px < 0 || py < 0 || px >= f0.width || py >= f0.height) return;
    const { tolerance, contiguous, select } = ctx.live.current.settings;
    const changed = [];
    for (const f of ctx.targetFrames()) {
      const before = f.mask.slice();
      const rect = wand(f, px, py, tolerance, contiguous, select.limit ? f.selection : null);
      if (!rect) continue;
      recordWand(f, rect, before);
      changed.push(f);
    }
    ctx.finishOps(changed);
  },
};
