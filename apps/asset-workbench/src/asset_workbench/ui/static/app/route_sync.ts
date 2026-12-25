// The address follows the page: a hash per place, project and step (or catalog tab), so a
// reload, Back or a pasted link returns to it. Held back while a project named in the address is
// being opened or a step is still being resolved, so the hash asked for is not overwritten.
//
// An address that moves from outside (a link, a typed address, Back) must not be written over
// by the page's old place, query and all: a write for a change still being drawn (a catalog
// tab read late) once put #/catalog back over #/assets?state=kept. `routeSeen` is the path the
// page last wrote or took in; a different one waits for its hashchange. `adopting` is the place
// that hashchange asked for, until the page shows it: a write for any other place is stale. One
// that moves again before the page has shown the first is waited for like any other.
//
// The settings dialog (app/settings_dialog.ts) is over whichever place is shown and has its own
// address, #/settings/<section>. Opened from a place it is one history entry, marked
// `{settings: true}` so closing it steps back over it to the address it was opened from, query
// and all; going from section to section replaces that entry. An address to settings from
// outside (a link, Back, Forward) opens the dialog; any other address closes it.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useLatest } from "../lib/hooks.js";
import { formatRoute, hashPath, respellOld, setHashParams, SETTINGS_PLACE } from "../lib/route.js";
import type { Route } from "../lib/route.js";
import { halfOf, placeOfHalf } from "./steps.js";
import { readRoute } from "./start.js";
import type { Start } from "./start.js";
import type { ShellCore } from "./core.js";
import type { ShellActions } from "./navigation.js";
import type { SettingsDialogState } from "./settings_dialog.js";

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

// Whether the address moved from outside and its hashchange is still to come: `hash` is not to
// be written over it.
const isWaited = (core: ShellCore, hash: string): boolean => {
  const at = hashPath(location.hash);
  return core.address.routeSeen.current !== null && at !== core.address.routeSeen.current && at !== hash.slice(1);
};

// The settings dialog's address, or null while it must not be written.
function settingsHash(core: ShellCore, settingsDialog: SettingsDialogState): string | null {
  const hash = formatRoute({ place: SETTINGS_PLACE, tab: settingsDialog.section });
  return isWaited(core, hash) ? null : hash;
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
  if (address.adopting.current !== null) {
    if (place !== address.adopting.current) return null;
    address.adopting.current = null;
  }
  return isWaited(core, hash) ? null : hash;
}

// Put `hash` in the address. Settings pushes one entry of its own (marked, so leaving steps back
// over it) and replaces it from section to section; a place replaces an address only spelled the
// old way, and otherwise pushes once the page has written an address at all.
function writeHash(core: ShellCore, settingsDialog: SettingsDialogState, hash: string): void {
  const now = readRoute();
  if (settingsDialog.isOpen) {
    if (now?.place === SETTINGS_PLACE) history.replaceState(history.state, "", hash);
    else history.pushState({ settings: true }, "", hash);
    return;
  }
  const query = location.hash.includes("?") ? location.hash.slice(location.hash.indexOf("?")) : "";
  if (history.state?.leavingSettings) history.replaceState(null, "", hash);
  else if (isRespelling(core, now)) history.replaceState(history.state, "", hash + query);
  else history[core.address.isWritten.current ? "pushState" : "replaceState"](null, "", hash);
}

// Settings was left with nothing under it to name (no game open, or its step still unknown): the
// address stops naming settings, so a reload does not open it again.
function dropSettingsAddress(core: ShellCore): void {
  if (readRoute()?.place !== SETTINGS_PLACE) return;
  history.replaceState(null, "", location.pathname + location.search);
  core.address.routeSeen.current = hashPath(location.hash);
}

// Write the address for what is shown (the settings dialog, when it is, else the place), then any
// query a history step left for it.
export function useRouteWrite(core: ShellCore, settingsDialog: SettingsDialogState): void {
  const { address } = core;
  const { place, isInProjects } = core.place;
  const { stage } = core.steps;
  useEffect(() => {
    if (!settingsDialog.isOpen && (!address.isSettled || (isInProjects && !stage))) { dropSettingsAddress(core); return; }
    const hash = settingsDialog.isOpen ? settingsHash(core, settingsDialog) : hashToWrite(core);
    if (hash === null) return;
    if (hashPath(location.hash) !== hash.slice(1)) writeHash(core, settingsDialog, hash);
    address.isWritten.current = true;
    address.routeSeen.current = hashPath(location.hash);
    if (address.pendingParams.current && !settingsDialog.isOpen) {
      setHashParams(address.pendingParams.current);
      address.pendingParams.current = null;
    }
  }, [place, stage, isInProjects, core.listedActive, core.catalog.tab, address.isSettled, settingsDialog.isOpen, settingsDialog.section]);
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

// The address moved from outside: show what it names. Settings is opened by its address and
// closed by any other, whatever place is under it.
function followHash(core: ShellCore, actions: ShellActions, settingsDialog: SettingsDialogState): void {
  const { address, activeId } = core;
  respellOld();
  const route = readRoute();
  if (route?.place === SETTINGS_PLACE) {
    settingsDialog.open(route.tab);
    address.routeSeen.current = hashPath(location.hash);
    return;
  }
  settingsDialog.closeNow();
  // Taken in as it is: one the page cannot read is written over by the next change.
  if (!route) { address.routeSeen.current = hashPath(location.hash); return; }
  const target = route.projectId && route.projectId !== activeId && core.projects.entries.some((entry) => entry.id === route.projectId)
    ? route.projectId : activeId;
  if (isShown(core, route, target)) { address.routeSeen.current = hashPath(location.hash); return; }
  address.adopting.current = route.place;
  address.routeSeen.current = hashPath(location.hash);
  core.place.setPlace(route.place);
  if (route.place === "catalog" && route.tab) core.catalog.setTab(route.tab);
  if (route.place !== "projects" || !target) return;
  // Setting the step here would be overwritten by openEntry's stale copy of it, so it goes along.
  if (target !== activeId) actions.openEntry(target, route.stage);
  else if (route.stage) core.steps.setStage(target, route.stage);
  else if (route.half) actions.goPlace(placeOfHalf(route.half));
}

export function useHashChange(core: ShellCore, actions: ShellActions, settingsDialog: SettingsDialogState): void {
  // What the page shows now, not at its last effects: an address that moves in between is asked
  // against the place just drawn, or it is taken for shown when it no longer is.
  const latest = useLatest({ core, actions, settingsDialog });
  useEffect(() => {
    const handleHash = () => followHash(latest.current.core, latest.current.actions, latest.current.settingsDialog);
    window.addEventListener("hashchange", handleHash);
    return () => window.removeEventListener("hashchange", handleHash);
  }, []);
}
