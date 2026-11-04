// The address follows the page: a hash per place, project and step (or catalog tab), so a
// reload, Back or a pasted link returns to it. Held back while a project named in the address is
// being opened or a step is still being resolved, so the hash asked for is not overwritten.
//
// An address that moves from outside (a link, a typed address, Back) must not be written over
// by the page's old place, query and all: a write for a change still being drawn (a catalog
// tab read late) once put #/catalog back over #/assets?state=kept. `routeSeen` is the path the
// page last wrote or took in; a different one waits for its hashchange. `adopting` is the place
// that hashchange asked for, until the page shows it: a write for any other place is stale.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { formatRoute, hashPath, respellOld, setHashParams } from "../lib/route.js";
import type { Route } from "../lib/route.js";
import { halfOf, placeOfHalf } from "./steps.js";
import { readRoute } from "./start.js";
import type { Start } from "./start.js";
import type { ShellCore } from "./core.js";
import type { ShellActions } from "./navigation.js";

export function useAddressRefs(start: Start) {
  const isWritten = useRef(false);
  const routeSeen = useRef<string | null>(null);
  const adopting = useRef<string | null>(null);
  // What a history step asks to open once the place or step it lives in is shown: the
  // query the route write would drop ({item} for the library, {image} for the gallery).
  const pendingParams = useRef<Record<string, string> | null>(null);
  const wantedProject = useRef<string | null>(start.route?.projectId ?? null);
  // False while a project named in the address is still being opened.
  const [isSettled, setSettled] = useState(!start.route?.projectId);
  return { isWritten, routeSeen, adopting, pendingParams, wantedProject, isSettled, setSettled };
}

export type AddressRefs = ReturnType<typeof useAddressRefs>;

// A project named in the address is opened once the list is known; one that is not there is ignored.
export function useOpenAskedProject(core: ShellCore, actions: ShellActions): void {
  const { address, projects } = core;
  useEffect(() => {
    if (address.isSettled || !projects.hasEntries) return;
    const id = address.wantedProject.current;
    address.wantedProject.current = null;
    const settle = () => address.setSettled(true);
    if (!id || id === core.listedActive || !projects.entries.some((entry) => entry.id === id)) {
      settle();
      return;
    }
    api.projects.open(id)
      .then((answer) => actions.landOn(answer, id, null))
      .then(projects.refresh)
      .catch((error) => core.showBanner.error(error))
      .then(settle);
  }, [projects.hasEntries, address.isSettled]);
}

// Whether the address names what is shown, only spelled the old way (a workflow link): its query stays.
function isRespelling(core: ShellCore, now: Route | null): boolean {
  const { place } = core.place;
  const { stage } = core.steps;
  return !!now && now.place === place &&
    (place !== "projects" || ((!now.stage || now.stage === stage) && (!now.projectId || now.projectId === core.listedActive))) &&
    (place !== "catalog" || !now.tab || now.tab === core.catalog.tab);
}

// The hash for what is shown, or null while it must not be written.
function hashToWrite(core: ShellCore): string | null {
  const { place, isInProjects, isCatalogOpen } = core.place;
  const { stage } = core.steps;
  const { address } = core;
  const hash = formatRoute({
    place, projectId: isInProjects ? core.listedActive : null, stage, tab: isCatalogOpen ? core.catalog.tab : null,
    half: halfOf(stage),
  });
  const at = hashPath(location.hash);
  if (address.adopting.current !== null) {
    if (place !== address.adopting.current) return null;
    address.adopting.current = null;
  } else if (address.routeSeen.current !== null && at !== address.routeSeen.current && at !== hash.slice(1)) return null;
  return hash;
}

// Write the address for what is shown, then any query a history step left for it.
export function useRouteWrite(core: ShellCore): void {
  const { address } = core;
  const { place, isInProjects } = core.place;
  const { stage } = core.steps;
  useEffect(() => {
    if (!address.isSettled || (isInProjects && !stage)) return;
    const hash = hashToWrite(core);
    if (hash === null) return;
    if (hashPath(location.hash) !== hash.slice(1)) {
      const query = location.hash.includes("?") ? location.hash.slice(location.hash.indexOf("?")) : "";
      if (isRespelling(core, readRoute())) history.replaceState(history.state, "", hash + query);
      else history[address.isWritten.current ? "pushState" : "replaceState"](null, "", hash);
    }
    address.isWritten.current = true;
    address.routeSeen.current = hashPath(location.hash);
    if (address.pendingParams.current) {
      setHashParams(address.pendingParams.current);
      address.pendingParams.current = null;
    }
  }, [place, stage, isInProjects, core.listedActive, core.catalog.tab, address.isSettled]);
}

// Whether `route` names what is shown: a change of the query alone (the lightbox, Back from it)
// is the page's own business.
function isShown(core: ShellCore, route: Route, target: string | null): boolean {
  const { place } = core.place;
  const { stage } = core.steps;
  return route.place === place &&
    (route.place !== "catalog" || !route.tab || route.tab === core.catalog.tab) &&
    (route.place !== "projects" || (target === core.activeId &&
      (route.stage ? route.stage === stage : !route.half || route.half === halfOf(stage))));
}

// The address moved from outside: show what it names.
function followHash(core: ShellCore, actions: ShellActions): void {
  const { address, activeId } = core;
  respellOld();
  const route = readRoute();
  // Taken in as it is: one the page cannot read is written over by the next change.
  if (!route) { address.routeSeen.current = hashPath(location.hash); return; }
  const target = route.projectId && route.projectId !== activeId && core.projects.entries.some((entry) => entry.id === route.projectId)
    ? route.projectId : activeId;
  if (isShown(core, route, target)) { address.routeSeen.current = hashPath(location.hash); return; }
  address.adopting.current = route.place;
  core.place.setPlace(route.place);
  if (route.place === "catalog" && route.tab) core.catalog.setTab(route.tab);
  if (route.place !== "projects" || !target) return;
  // Setting the step here would be overwritten by openEntry's stale copy of it, so it goes along.
  if (target !== activeId) actions.openEntry(target, route.stage);
  else if (route.stage) core.steps.setStage(target, route.stage);
  else if (route.half) actions.goPlace(placeOfHalf(route.half));
}

export function useHashChange(core: ShellCore, actions: ShellActions): void {
  useEffect(() => {
    const handleHash = () => followHash(core, actions);
    window.addEventListener("hashchange", handleHash);
    return () => window.removeEventListener("hashchange", handleHash);
  });
}
