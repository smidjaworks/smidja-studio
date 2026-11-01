"use strict";

// The magic wand: a click selects the colour region under it, on this frame or the checked batch, as
// in Photoshop. Shift adds to the selection, alt takes from it; Del erases what is selected (the
// one-click magic eraser this replaced). Arrows nudge the selection.

import { html } from "../../../../lib/html.js";
import { IconWand } from "../../../../ui/icons.js";
import { howOf, wandSelection } from "../select.js";
import { nudgeKey } from "./lasso.js";
import { HowOptions } from "./options.js";
import { Check } from "../../../../ui/toggles.js";
import { Slider } from "../../slider.js";

function WandOptions(props) {
  const { settings, setSettings } = props;
  return html`<${HowOptions} ...${props}>
    <${Slider} layout="option" label="tolerance" min="0" max="100" value=${settings.tolerance}
      onInput=${(e) => setSettings({ tolerance: Number(e.currentTarget.value) })} />
    <${Check} label="contiguous" checked=${settings.contiguous}
      onChange=${(e) => setSettings({ contiguous: e.currentTarget.checked })} />
    <span class="vsep"></span>
  <//>`;
}

export default {
  id: "wand", label: "magic wand", Icon: IconWand, sep: true,
  hint: "click a colour region to select it · shift adds · alt takes away · del erases · ctrl+d deselects",
  Options: WandOptions,
  down(ctx, event, p) {
    const x = Math.floor(p.x);
    const y = Math.floor(p.y);
    const { tolerance, contiguous, selectHow } = ctx.settings.get();
    ctx.selection.pick((f) => wandSelection(f, x, y, tolerance, contiguous), howOf(event, selectHow));
  },
  onKey: nudgeKey,
};
