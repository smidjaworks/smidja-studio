// The hand: drag to pan. Space and the middle button lend it to any tool (index.tsx).

import { IconHand } from "../../../../ui/icons.js";
import type { Tool } from "./types.js";
import { w } from "../../../../lib/i18n.js";

const hand: Tool = {
  id: "hand", label: w("hand"), Icon: IconHand,
  hint: w("hand: drag to move the frame, scroll to zoom"),
  viewClass: "hand",
  withoutFrame: true,
  down: (ctx, event) => ctx.view.startPan(event),
};

export default hand;
