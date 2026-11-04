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
// aliases, feature) and drawn by the shared ui/nav_rail.js; lib/route.js reads their paths from
// the same list and answers the places turned on (`navItems`), which is all the rail is given.

import type { JSX } from "preact";
import { NavRail } from "../ui/nav_rail.js";
import type { NavItem } from "../ui/nav_rail.js";
import { navItems } from "../lib/route.js";
import { t } from "../lib/i18n.js";

// A count on a place, and what it counts.
type PlaceBadge = { count: number; title: string };

type PlacesRailProps = { place: string | null; onPlace: (id: string) => void; badges?: Record<string, PlaceBadge> };

export function PlacesRail({ place, onPlace, badges = {} }: PlacesRailProps): JSX.Element {
  // Every place in nav.json names an icon, and a half only as make or build; lib/nav.js's JSDoc
  // leaves both open, so the rail's stricter shape is said here.
  const items = navItems() as NavItem[];
  return NavRail({ items, current: place, onPick: onPlace, badges, label: t("places") });
}
