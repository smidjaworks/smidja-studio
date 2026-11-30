// The jobs page as the shell holds it (canvas Fn4GGNfo, J1): a place the router knows at #/jobs
// that the rail does not list (lib/route.ts, JOBS_PLACE), drawn by panels/jobs/page.tsx. It is
// opened from the jobs bar's *open as a page*, the palette's *jobs* and Shift+J (the shell
// keymap's `jobsPage`, which settings › keys can rebind); the bar's drawer closes as it opens.
// While it shows, the title bar's pill is lit. Its *← <place>*, Escape (the `jobs` scope's
// `back`), Shift+J again and a click on the pill go back: to the address it was opened from when
// this window opened it (one step back in the history, query and all), else to the game's steps.

import { useRef } from "../vendor/hooks.module.js";
import { tw } from "../lib/i18n.js";
import { useKeymap } from "../lib/keymap.js";
import { JOBS_PLACE, placeItem } from "../lib/route.js";
import { halfOf, placeOfHalf } from "./steps.js";
import type { ShellCore } from "./core.js";
import type { ShellActions } from "./navigation.js";

// The page opened: the jobs drawer gives way to it (a pinned bar stays pinned, out of sight).
export function openJobsPage(core: ShellCore, actions: Pick<ShellActions, "goPlace">): void {
  if (!core.jobsRail.isPinned) core.jobsRail.hide();
  actions.goPlace(JOBS_PLACE);
}

// The rail's name for a place shown ("generate" for a step of the make half), or null.
function labelOf(place: string, stage: string | null): string | null {
  const id = place === "projects" ? placeOfHalf(halfOf(stage) ?? "make") : place;
  const item = id ? placeItem(id) : undefined;
  return item ? tw(item.label) : null;
}

// Where the page was opened from: the place's name while another place shows, and whether this
// window went from it to the page (a reload of #/jobs came from nowhere it can step back to).
function useCameFrom(core: ShellCore) {
  const { place } = core.place;
  const label = useRef<string | null>(null);
  const previous = useRef<string | null>(null);
  const isFromHere = useRef(false);
  if (place !== JOBS_PLACE) label.current = labelOf(place, core.steps.stage);
  else if (previous.current !== null && previous.current !== JOBS_PLACE) isFromHere.current = true;
  previous.current = place;
  return { label: label.current, isFromHere };
}

export function useJobsPage(core: ShellCore, actions: ShellActions) {
  const isShown = core.place.place === JOBS_PLACE;
  const cameFrom = useCameFrom(core);
  const back = (): void => {
    if (cameFrom.isFromHere.current) { cameFrom.isFromHere.current = false; history.back(); } else actions.goPlace("projects");
  };
  const open = (): void => openJobsPage(core, actions);
  const isDrawerOpen = (core.jobsRail.isOpen && !core.jobsRail.isPinned) || (core.activity.isOpen && !core.activity.isPinned);
  useKeymap("shell", { jobsPage: () => { if (isShown) back(); else open(); } }, { active: core.projects.hasFolder === true });
  // A drawer open over the page hears Escape first (app/activity.ts).
  useKeymap("jobs", { back }, { active: isShown && !isDrawerOpen });
  return { isShown, backLabel: cameFrom.isFromHere.current ? cameFrom.label : null, open, back };
}

export type JobsPage = ReturnType<typeof useJobsPage>;
