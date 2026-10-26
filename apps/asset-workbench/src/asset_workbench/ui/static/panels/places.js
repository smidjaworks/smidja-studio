"use strict";

// The rail of places down the window's left edge, under the project tabs, in three named runs
// (places rail canvas 2026-10-26, C). *make*: the board (the game's ideas, the first stage),
// generate and compose (the open project's steps, one half each), joined as one flow (group "flow";
// idea board canvas 2026-10-25, R2). *kept*, in the order the flow uses them: the open game's saved
// prompts, the library of saved images, its frame sets. *plan*: the catalog of what the game needs
// and the levels its areas are drawn as. At its foot, apart from the runs, the game itself: its
// disk, pipelines and footage (canvas 2026-10-24, 2A). The tabs stay up and lit in every place;
// choosing one keeps the place. `badges` puts a count on a place (what waits in compose).
//
// The places are declared in lib/nav.json (id, label, icon, path, title, group, heading, half,
// aliases) and drawn by the shared ui/nav_rail.js; lib/route.js reads their paths from the same list.

import { NavRail } from "../ui/nav_rail.js";
import NAV from "../lib/nav.json" with { type: "json" };
import { t } from "../lib/i18n.js";

/** @type {import("../ui/nav_rail.js").NavItem[]} */
export const PLACES = NAV;

export function PlacesRail({ place, onPlace, badges = {}, hidden = [] }) {
  return NavRail({ items: PLACES, current: place, onPick: onPlace, badges, hidden, label: t("places") });
}
