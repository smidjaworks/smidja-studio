"use strict";

// The pencil: whole pixels, 1 to 4 wide, joined by a straight line between the
// pointer's samples. A right drag erases (a still right click is the frame's menu); alt lends the picker; [ ] step the size.

import { html } from "../../../html.js";
import { IconPencil } from "../../../icons.js";
import { unionRect } from "../pixels.js";
import { Pills } from "../pills.js";
import { recordPixels } from "../store.js";
import { dab, inside, line, pencilFor } from "./paint.js";
import { Hint, Swatch } from "./options.js";

const PENCIL_SIZES = [[1, "1 px"], [2, "2"], [3, "3"], [4, "4"]];
const PENCIL_MODES = [["draw", "draw"], ["erase", "erase"]];

function PencilOptions({ tool, settings, setSettings, palette, sample }) {
  return html`<span class="option-label">size</span>
    <${Pills} value=${settings.pixelSize} options=${PENCIL_SIZES}
      onPick=${(pixelSize) => setSettings({ pixelSize })} />
    <${Swatch} settings=${settings} setSettings=${setSettings} palette=${palette} sample=${sample} />
    <span class="vsep"></span>
    <${Pills} value=${settings.pencilMode} options=${PENCIL_MODES}
      onPick=${(pencilMode) => setSettings({ pencilMode })} />
    <${Hint} tool=${tool} />`;
}

function drawTo(ctx, stroke, p) {
  const here = { x: Math.floor(p.x), y: Math.floor(p.y) };
  line(stroke.last || here, here, (x, y) => {
    for (const target of stroke.targets) {
      const rect = dab(target.frame, x, y, stroke.size, target.apply);
      if (!rect) continue;
      target.rect = unionRect(target.rect, rect);
      ctx.drew(target.frame, rect);
    }
  });
  stroke.last = here;
}

function start(ctx, event, p, erase) {
  const { colour, pixelSize } = ctx.live.current.settings;
  const stroke = {
    size: pixelSize,
    last: null,
    targets: ctx.targetFrames().map((f) => ({
      frame: f,
      before: { mask: f.mask.slice(), paint: f.paint.slice() },
      rect: null,
      apply: inside(f, pencilFor(f, colour, erase)),
    })),
  };
  ctx.capture(event);
  drawTo(ctx, stroke, p);
  return {
    coalesced: true,
    move: (sample) => drawTo(ctx, stroke, ctx.pixelAt(sample)),
    end() {
      const changed = [];
      for (const target of stroke.targets) {
        if (!target.rect) continue;
        recordPixels(target.frame, erase ? "pencil erase" : "pencil", target.rect, target.before);
        changed.push(target.frame);
      }
      ctx.finishOps(changed);
    },
  };
}

export default {
  id: "pencil", label: "pencil", Icon: IconPencil, key: "p", sep: true, alt: "picker",
  hint: "click paints one pixel · drag draws a line · right-drag erases · right-click for the menu · alt picks a colour · [ ] resize",
  cursor: "pixel",
  cursorSide: (settings) => settings.pixelSize,
  Options: PencilOptions,
  down: (ctx, event, p) => start(ctx, event, p, ctx.live.current.settings.pencilMode === "erase"),
  rightDown: (ctx, event, p) => start(ctx, event, p, true),
  // The brush's [ ] would size the brush; the pencil steps through its own sizes instead.
  onKey(ctx, event, key) {
    if (key !== "[" && key !== "]") return false;
    const sizes = PENCIL_SIZES.map(([size]) => size);
    const at = sizes.indexOf(ctx.live.current.settings.pixelSize);
    const next = Math.max(0, Math.min(sizes.length - 1, at + (key === "[" ? -1 : 1)));
    ctx.setSettings({ pixelSize: sizes[next] });
    return true;
  },
};
