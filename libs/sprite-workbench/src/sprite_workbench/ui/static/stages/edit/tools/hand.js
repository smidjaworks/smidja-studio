"use strict";

// The hand: drag to pan. Space and the middle button lend it to any tool (index.js).

import { IconHand } from "../../../icons.js";
import { Hint } from "./options.js";

export default {
  id: "hand", label: "hand", Icon: IconHand, key: "h",
  hint: "drag to pan · scroll to zoom · hold space or the middle button with any tool",
  viewClass: "hand",
  withoutFrame: true,
  Options: Hint,
  down: (ctx, event) => ctx.view.startPan(event),
};
