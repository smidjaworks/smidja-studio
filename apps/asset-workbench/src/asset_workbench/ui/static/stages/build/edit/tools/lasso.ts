// The lasso: drag a loop and what it encloses is selected, on this frame and the checked ones. Shift
// adds to the selection and alt takes from it; arrows nudge it. The selection itself is select.ts's;
// the loop being drawn is shown by index.tsx through `ctx.selection.loop`.

import { IconLasso } from "../../../../ui/icons.js";
import { howOf, loopSelection } from "../select.js";
import { HowOptions } from "./options.js";
import type { Tool, ToolCtx } from "./types.js";
import { nudgeOf } from "./nudge.js";
import { w } from "../../../../lib/i18n.js";

// Arrows move the selection with a select tool in hand (shift: 8 px); false when there is none, so
// they step frames as before.
export function nudgeKey(ctx: ToolCtx, event: KeyboardEvent, key: string): boolean {
  const by = nudgeOf(event, key);
  if (!by || event.ctrlKey || event.metaKey) return false;
  if (!ctx.selection.nudge(by.dx, by.dy)) return false;
  event.preventDefault();
  return true;
}

const lasso: Tool = {
  id: "lasso", label: w("lasso"), Icon: IconLasso,
  hint: w("lasso: drag a loop to select what is in it"),
  Options: HowOptions,
  down(ctx, event, p) {
    const how = howOf(event, ctx.settings.get().selectHow);
    const points = [[p.x, p.y]];
    ctx.view.capture(event);
    ctx.selection.loop(points);
    return {
      move(sample) {
        const q = ctx.view.pixelAt(sample);
        const last = points[points.length - 1];
        // A point every few screen pixels is fine enough for a loop round pixels.
        if (Math.hypot(q.x - last[0], q.y - last[1]) * ctx.view.zoom() < 3) return;
        points.push([q.x, q.y]);
        ctx.selection.loop([...points]);
      },
      end() {
        ctx.selection.loop(null);
        if (points.length < 3) return;
        ctx.selection.pick((f) => loopSelection(points, f.width, f.height), how);
      },
    };
  },
  onKey: nudgeKey,
};

export default lasso;
