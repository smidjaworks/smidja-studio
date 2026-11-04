// The strip's right-click menu (sheet canvas, R2): on frames picked, make them a run (×2, or a
// loop until the game says) or take them out; on a run, take the run off. Opened on a frame
// outside any pick or run, that frame alone is picked first. The menu closes when the strip
// scrolls, as it does while playing, so opening it pauses.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { IconRepeat } from "../../../ui/icons.js";
import { ContextMenu } from "../../../ui/menus.js";
import { runLabel } from "./animate_model.js";
import type { Run } from "./animate_model.js";
import type { Runs } from "./animate_runs.js";

type Where = { x: number; y: number };
type Menu = { at: Where; run: Run } | { at: Where; run?: undefined; from: number; to: number };

type RunMenuOptions = {
  r: Runs;
  // reverse or boomerang is on: a loop until the game says cannot be made then.
  turned: boolean;
  pause: () => void;
  takeOut: (from: number, to: number) => void;
};

// The menu's state, what opens it, and the menu itself while it is open.
export function useRunMenu({ r, turned, pause, takeOut }: RunMenuOptions): { open: (src: number, where: Where) => void; menu: JSX.Element | null } {
  const [menu, setMenu] = useState<Menu | null>(null);
  const { at, picking } = r;
  const open = (src: number, where: Where) => {
    pause();
    const run = r.runs.find((o) => at(o.from) <= at(src) && at(src) <= at(o.to));
    if (picking && at(picking.from) <= at(src) && at(src) <= at(picking.to)) {
      setMenu({ at: where, from: picking.from, to: picking.to });
    } else if (run) {
      r.choose(run.from);
      setMenu({ at: where, run });
    } else {
      r.setPicking({ anchor: src, from: src, to: src });
      setMenu({ at: where, from: src, to: src });
    }
  };
  const pick = (m: Menu, id: string) => {
    if (m.run) { if (id === "off") r.takeOff(m.run); return; }
    if (id === "times") r.make(m.from, m.to, 2);
    else if (id === "until") r.make(m.from, m.to, 0);
    else if (id === "out") takeOut(m.from, m.to);
  };
  const shown = menu && (menu.run ? runLabel(menu.run.from, menu.run.to) : runLabel(menu.from, menu.to));
  return {
    open,
    menu: menu && <ContextMenu at={menu.at} label="the frames picked"
      head={<span>{menu.run ? "run" : "frames"} <b class="mono">{shown}</b></span>}
      items={menuItems(menu, r, turned)} onPick={(id: string) => pick(menu, id)} onClose={() => setMenu(null)} />,
  };
}

function menuItems(m: Menu, r: Runs, turned: boolean): MenuItem[] {
  if (m.run) return [{ id: "off", label: "take the run off" }];
  const label = runLabel(m.from, m.to);
  const busy = r.clashes(m.from, m.to);
  return [
    { id: "times", label: `play ${label} more than once`, icon: <IconRepeat size="sm" />,
      desc: busy ? "it shares frames with another run" : "a run: ×2, ×3… where it stands", disabled: busy },
    { id: "until", label: `loop ${label} until the game says`,
      desc: busy ? "it shares frames with another run" : r.hasUntil ? "another run already loops until the game says"
        : turned ? "turn reverse and boomerang off first" : "start, loop, end: three animations in Godot",
      disabled: busy || r.hasUntil || turned },
    "divider",
    { id: "out", label: `take ${label} out` },
  ];
}
