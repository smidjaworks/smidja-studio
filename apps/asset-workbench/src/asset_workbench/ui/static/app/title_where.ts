// Where the window stands, for the title bar's middle (TODO canvas 2026-12-19, ok-b2): after the
// game's name, its place, then the step and the generate tab shown there ("generate › render ›
// tab 1"). The game's part is its menu's (app/game_menu.tsx); this is the rest.

import { t, tw } from "../lib/i18n.js";
import { placeItem } from "../lib/route.js";
import { STEPS, halfOf, placeOfHalf } from "./steps.js";
import type { Shell } from "./shell.js";

const labelOf = (place: string): string => {
  const item = placeItem(place);
  return item ? tw(item.label) : place;
};

// A frames step's place and the step, or make's place, its step and the generate tab.
function stepCrumbs(shell: Shell): string[] {
  const stage = shell.core.steps.stage;
  const half = halfOf(stage);
  const place = half ? placeOfHalf(half) : undefined;
  const step = STEPS.find((one) => one.id === stage);
  const crumbs = [place ? labelOf(place) : null, step ? tw(step.name) : null];
  const tabs = shell.generateTabs.tabs;
  if (half === "make" && tabs && tabs.tabs.length > 1) crumbs.push(shell.generateTabs.names[tabs.active] ?? null);
  return crumbs.filter((crumb, at): crumb is string => !!crumb && crumb !== crumbs[at - 1]);
}

export function whereCrumbs(shell: Shell): string[] {
  const { place } = shell.core;
  if (shell.jobsPage.isShown) return [t("jobs")];
  if (place.isInProjects) return stepCrumbs(shell);
  return [labelOf(place.place)];
}
