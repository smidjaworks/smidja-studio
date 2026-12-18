// The magic wand: a click selects the colour region under it, on this frame or the checked batch, as
// in Photoshop. Shift adds to the selection, alt takes from it; Del erases what is selected (the
// one-click magic eraser this replaced). Arrows nudge the selection.

import type { JSX } from "preact";
import { IconWand } from "../../../../ui/icons.js";
import { howOf, wandSelection } from "../select.js";
import { nudgeKey } from "./lasso.js";
import { HowOptions } from "./options.js";
import { Check, checkedOf } from "../../../../ui/toggles.js";
import { Slider } from "../../../../ui/slider.js";
import { numberOf } from "../inputs.js";
import type { Tool, ToolOptionsProps } from "./types.js";
import { t, w } from "../../../../lib/i18n.js";

function WandOptions(props: ToolOptionsProps): JSX.Element {
  const { settings, setSettings } = props;
  return (
    <HowOptions {...props}>
      <Slider layout="option" label={t("tolerance")} min="0" max="100" value={settings.tolerance}
        onInput={(e: Event) => setSettings({ tolerance: numberOf(e) })} />
      <Check label={t("contiguous")} checked={settings.contiguous}
        onChange={(e) => setSettings({ contiguous: checkedOf(e) })} />
      <span class="vsep"></span>
    </HowOptions>
  );
}

const wand: Tool = {
  id: "wand", label: w("magic wand"), Icon: IconWand, sep: true,
  hint: w("click a colour region to select it · shift adds · alt takes away · del erases · ctrl+d deselects"),
  Options: WandOptions,
  down(ctx, event, p) {
    const x = Math.floor(p.x);
    const y = Math.floor(p.y);
    const { tolerance, contiguous, selectHow } = ctx.settings.get();
    ctx.selection.pick((f) => wandSelection(f, x, y, tolerance, contiguous), howOf(event, selectHow));
  },
  onKey: nudgeKey,
};

export default wand;
