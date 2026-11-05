// The hand: drag to pan. Space and the middle button lend it to any tool (index.tsx).

import { IconHand } from "../../../../ui/icons.js";
import { Hint } from "./options.js";
import type { Tool } from "./types.js";
import { w } from "../../../../lib/i18n.js";

const hand: Tool = {
  id: "hand", label: w("hand"), Icon: IconHand,
  hint: w("drag to pan · scroll to zoom · hold space or the middle button with any tool"),
  viewClass: "hand",
  withoutFrame: true,
  Options: Hint,
  down: (ctx, event) => ctx.view.startPan(event),
};

export default hand;
