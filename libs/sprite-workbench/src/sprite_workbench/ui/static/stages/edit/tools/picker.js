"use strict";

// The picker: a click takes the colour of the pixel as the frame shows it.

import { html } from "../../../html.js";
import { IconPipette } from "../../../icons.js";
import { Hint, Swatch } from "./options.js";

function PickerOptions({ tool, settings, setSettings, palette }) {
  return html`<${Swatch} settings=${settings} setSettings=${setSettings} palette=${palette} />
    <${Hint} tool=${tool} />`;
}

export default {
  id: "picker", label: "picker", Icon: IconPipette, key: "i",
  hint: "click a pixel to take its colour",
  cursor: "pixel",
  cursorSide: () => 1,
  Options: PickerOptions,
  down(ctx, event, p) {
    const at = ctx.colourAt(p);
    if (at && at.alpha) ctx.setSettings({ colour: at.hex });
  },
};
