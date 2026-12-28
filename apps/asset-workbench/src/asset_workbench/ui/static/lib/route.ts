// The address bar's half of "where you are". A hash, so every relative asset URL and the server's
// 404s stay as they are:
//
//   #/projects[/<id>]/generate[/<step>]      #/projects[/<id>]/compose[/<step>]
//   #/board   #/catalog[/<tab>]   #/assets   #/prompts   #/game[?tab=<tab>]   #/levels[?level=<area id>]
//   #/sound[?side=voices|effects]   #/settings[/<section>]   #/jobs
//
// Settings is the app's own dialog, not a place of the rail (it is no item of nav.json): it opens
// with a game or none, over the place shown, and cannot be turned off. Its section is named by
// its id, as the settings list has it (#/settings/web_search, #/settings/model_prompts).
// The jobs page (#/jobs, panels/jobs/page.tsx) is no item of nav.json either: a place the router
// knows that the rail does not list, opened from the jobs pill, the palette and Shift+J.
//
// Generate and compose are the two halves of a project's steps; a step is named as the stepper
// names it (the generate step is "render", the compose step "scene"). Older links still open:
// #/projects[/<id>]/workflow[/<step>] with a step's id, and the catalog as a view of a project
// (#/projects[/<id>]/catalog[/<tab>]), now the place it is; #/disk, now the game place's first tab;
// #/library and the gallery step (#/projects[/<id>]/generate/gallery), now the assets place.
//
// then `?key=value` for what a page keeps on top of that (the open image, the library's filters).
// The path is the App's; the query belongs to whichever page wrote it, and a new path drops it.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { NAV_ITEMS as NAV, type NavItem } from "./nav.js";
import { enabledOnly, withMarks, type FeatureMark } from "./flags.js";

// A place as the rail, the palette and its own head are handed it: nav.json's item with its
// feature's marks (experimental, added in) joined on.
type PlaceItem = NavItem & FeatureMark;

export type Route = {
  place: string;
  projectId: string | null;
  stage: string | null;
  tab: string | null;
  half: string | null;
  params: Record<string, string>;
};
type RouteTarget = { place: string; projectId?: string | null; stage?: string | null; tab?: string | null; half?: string | null };
type HashParamValue = string | number | boolean | null | undefined;

const PARAMS_EVENT = "routeparams";

// What a route to the settings dialog calls its place; its `tab` is the section.
export const SETTINGS_PLACE = "settings";
// The jobs page's place: off the rail, but a place like the others (its address, Back, a reload).
export const JOBS_PLACE = "jobs";

function splitHash(hash: unknown): { path: string; query: URLSearchParams } {
  const body = String(hash || "").replace(/^#/, "");
  const at = body.indexOf("?");
  return { path: at < 0 ? body : body.slice(0, at), query: new URLSearchParams(at < 0 ? "" : body.slice(at + 1)) };
}

const partsOf = (path: string): string[] => path.replace(/^\/?/, "").split("/").filter(Boolean);

// The library's old address, #/library[?…], is the assets on what is kept (which is what the
// library was), and the gallery step's (…/generate/gallery[?image=…]) the assets on everything,
// its open image the open item: spelt so in place, before anything reads the address. The frame
// sets place's, #/framesets, is the assets' *frame sets* chip (build places rethink canvas 2026-11-17).
export function respellOld(): void {
  const { path, query } = splitHash(location.hash);
  const parts = partsOf(path);
  if (parts.length === 1 && parts[0] === "framesets") {
    history.replaceState(history.state, "", "#/assets?state=all&kind=frameset");
    window.dispatchEvent(new Event(PARAMS_EVENT));
    return;
  }
  const isLibrary = parts.length === 1 && parts[0] === "library";
  const isGallery = parts[0] === "projects" && parts[parts.length - 1] === "gallery";
  if (!isLibrary && !isGallery) return;
  const image = query.get("image");
  if (image !== null) {
    if (!query.has("item")) query.set("item", image);
    query.delete("image");
  }
  if (!query.has("state")) query.set("state", isLibrary ? "kept" : "all");
  history.replaceState(history.state, "", "#/assets?" + query.toString());
  window.dispatchEvent(new Event(PARAMS_EVENT));
}

export function hashPath(hash: unknown): string {
  return splitHash(hash).path;
}

// The rail's places and their paths come from nav.json, as many as are turned on (settings ›
// features, lib/flags.ts): the router knows no other, so an address to a place turned off names
// nothing, as any unknown address does, and the page falls back as it always has. Read on every
// call, never kept, so they follow what the server said. A place without a half is its path
// alone ("#/library"); the catalog adds a tab. A half's place is a view of the project
// ("#/projects/generate"), the last part of its path, with a project before it and a step after.
// Each comes with its feature's marks (`experimental`, `added_in`), read off it like its label.
export function navItems(): PlaceItem[] {
  return withMarks(withRunHeadings(new Set(enabledOnly(NAV))));
}

// One place on, as navItems hands it (its head reads its marks off it), or undefined.
export function placeItem(id: string): PlaceItem | undefined {
  return navItems().find((item) => item.id === id);
}

// A run's heading sits on its first place; with that one off, the next place of the run shown
// carries it. The foot is no run's, so a heading owed when it comes is dropped.
function withRunHeadings(shown: ReadonlySet<NavItem>): NavItem[] {
  const items: NavItem[] = [];
  let owed: string | undefined;
  for (const item of NAV) {
    if (item.heading) owed = item.heading;
    else if (item.group === "foot") owed = undefined;
    if (!shown.has(item)) continue;
    items.push(owed && !item.heading ? { ...item, heading: owed } : item);
    owed = undefined;
  }
  return items;
}

// Whether `place` is one the router can open now ("projects" is the App's name for the halves).
export function isPlace(place: string): boolean {
  return place === "projects" || place === JOBS_PLACE || navItems().some((item) => item.id === place);
}

const segmentOf = (path: string): string => path.replace(/^#\/?/, "").split("/").pop() ?? "";
const plainPlaces = (): Record<string, string> =>
  Object.fromEntries(navItems().filter((item) => !item.half).map((item) => [segmentOf(item.path), item.id]));
// Old addresses that still open a place (#/disk, now the game place's first tab; #/voices, now a side of the sound place).
const aliases = (): Record<string, string> =>
  Object.fromEntries(navItems().flatMap((item) => (item.aliases || []).map((alias) => [segmentOf(alias), item.id])));
const pathOf = (): Record<string, string> => Object.fromEntries(navItems().map((item) => [item.id, item.path]));

// The project's places, by the half of the chain they hold, and back ("workflow" is the old
// view that held both; "compose" the old one place of every frames step, which opens on edit
// unless its step says another).
const viewOfHalf = (): Record<string, string> =>
  Object.fromEntries(navItems().filter((item) => item.half).map((item) => [item.half, segmentOf(item.path)]));
const halfOfView = (): Record<string, string | null> => ({
  ...Object.fromEntries(Object.entries(viewOfHalf()).map(([half, view]) => [view, half])),
  workflow: null,
  compose: "edit",
});
// A step whose name in the address is not its id (the stepper's name for it), and back.
const SEGMENT_OF_STEP: Record<string, string> = { generate: "render", compose: "scene" };
const STEP_OF_SEGMENT: Record<string, string> = { render: "generate", scene: "compose" };

// `half` says which of the project's places a step-less address names (make unless told).
export function formatRoute({ place, projectId = null, stage, tab = null, half = null }: RouteTarget): string {
  const paths = pathOf();
  if (place === SETTINGS_PLACE) return tab ? `#/${SETTINGS_PLACE}/${tab}` : `#/${SETTINGS_PLACE}`;
  if (place === JOBS_PLACE) return `#/${JOBS_PLACE}`;
  if (place === "catalog" && tab && paths.catalog) return `${paths.catalog}/${tab}`;
  if (place !== "projects" && paths[place]) return paths[place];
  const base = projectId ? `#/projects/${encodeURIComponent(projectId)}` : "#/projects";
  const views = viewOfHalf();
  const view = (half && views[half]) || views.make;
  return stage ? `${base}/${view}/${SEGMENT_OF_STEP[stage] || stage}` : `${base}/${view}`;
}

// The query of a place's address: the asked values that are set.
export type PlaceParams = Record<string, string | null | undefined>;

// A place's address opened on what `params` ask: placeHref("assets", { state: "all", q }).
export function placeHref(place: string, params: PlaceParams = {}): string {
  const asked = Object.entries(params).filter((pair): pair is [string, string] => !!pair[1]);
  return formatRoute({ place }) + (asked.length ? "?" + new URLSearchParams(asked).toString() : "");
}

// The place a first segment names on its own (a plain place or an old alias), or null.
const plainPlaceOf = (segment: string | undefined): string | null => {
  if (segment === undefined) return null;
  const plain = plainPlaces();
  if (Object.hasOwn(plain, segment)) return plain[segment];
  const old = aliases();
  return Object.hasOwn(old, segment) ? old[segment] : null;
};

type RouteMaker = (fields: Partial<Route>) => Route;

// What follows #/projects[/<id>]: the catalog, one of the halves with or without a step, or the
// project alone.
function projectRoute(rest: string[], projectId: string | null, stepNames: ReadonlyArray<string>,
  route: RouteMaker, catalog: (tab: string | undefined) => Route | null): Route | null {
  if (rest[0] === "catalog" && rest.length <= 2) return catalog(rest[1]);
  const halves = halfOfView();
  if (Object.hasOwn(halves, rest[0]) && rest.length <= 2) {
    const half = halves[rest[0]];
    if (rest.length === 1) return route({ projectId, half });
    if (rest[1] === "gallery") return route({ place: "assets" });
    // The old address used a step's id; the new one its name. Both open it.
    const stage = rest[0] === "workflow" ? rest[1] : STEP_OF_SEGMENT[rest[1]] || rest[1];
    return stepNames.includes(stage) ? route({ projectId, stage, half }) : null;
  }
  return rest.length === 0 && projectId ? route({ projectId }) : null;
}

// Null for a hash that names nothing known, so the caller falls back to resuming.
// `tabNames` are the catalog's tabs; an unknown one is a bad route, not a different page.
export function parseRoute(hash: unknown, stepNames: ReadonlyArray<string>, tabNames: ReadonlyArray<string> = []): Route | null {
  const { path, query } = splitHash(hash);
  const parts = partsOf(path);
  const params = Object.fromEntries(query);
  const route: RouteMaker = (fields) => ({ place: "projects", projectId: null, stage: null, tab: null, half: null, params, ...fields });
  const catalog = (tab: string | undefined): Route | null =>
    !isPlace("catalog") || (tab && !tabNames.includes(tab)) ? null : route({ place: "catalog", tab: tab || null });
  // Whichever section it names: the dialog shows the one it has, or the one it was last on.
  if (parts[0] === SETTINGS_PLACE && parts.length <= 2) return route({ place: SETTINGS_PLACE, tab: parts[1] || null });
  if (parts[0] === JOBS_PLACE && parts.length === 1) return route({ place: JOBS_PLACE });
  const plain = plainPlaceOf(parts[0]);
  if (plain === "catalog" && parts.length <= 2) return catalog(parts[1]);
  if (plain && parts.length === 1) return route({ place: plain });
  if (parts[0] !== "projects") return null;
  // A project id sits before the view; the old shapes without one name the active project.
  let rest = parts.slice(1);
  let projectId: string | null = null;
  if (rest.length && !Object.hasOwn(halfOfView(), rest[0]) && rest[0] !== "catalog") {
    try { projectId = decodeURIComponent(rest[0]); } catch (error) { return null; }
    rest = rest.slice(1);
  }
  return projectRoute(rest, projectId, stepNames, route, catalog);
}

export function hashParams(): Record<string, string> {
  return Object.fromEntries(splitHash(location.hash).query);
}

const isEmptyParam = (value: HashParamValue): boolean => value === null || value === undefined || value === "";

// Merge `updates` into the hash's query (null or "" removes a key). Replaces the history entry unless
// `push` is set, so typing in a filter does not fill Back; opening something does. Neither fires
// `hashchange`, so the change is announced for useHashParam instead.
export function setHashParams(updates: Record<string, HashParamValue>, { push = false }: { push?: boolean } = {}): void {
  const { path, query } = splitHash(location.hash);
  for (const [key, value] of Object.entries(updates)) {
    if (isEmptyParam(value)) query.delete(key);
    else query.set(key, String(value));
  }
  const text = query.toString();
  const next = "#" + path + (text ? "?" + text : "");
  if (next !== location.hash) {
    // An entry that was pushed remembers which keys it added, so closing can step back over it.
    const pushed = Object.keys(updates).filter((key) => !isEmptyParam(updates[key]));
    if (push) history.pushState({ pushed }, "", next);
    else history.replaceState(history.state, "", next);
  }
  window.dispatchEvent(new Event(PARAMS_EVENT));
}

// Take `key` out of the address. If opening it pushed a history entry, step back over that entry
// instead (so Back does not meet the same page twice) and return true; the caller then waits for
// the address to change. Otherwise the key is simply removed and false comes back.
export function dropHashParam(key: string): boolean {
  if (history.state?.pushed?.includes(key)) {
    history.back();
    return true;
  }
  setHashParams({ [key]: null });
  return false;
}

// Call `listener` whenever the address's query may have changed (a new hash, or setHashParams);
// the unsubscribe comes back.
export function onHashParams(listener: () => void): () => void {
  window.addEventListener("hashchange", listener);
  window.addEventListener(PARAMS_EVENT, listener);
  return () => {
    window.removeEventListener("hashchange", listener);
    window.removeEventListener(PARAMS_EVENT, listener);
  };
}

// One query value, read from the address and kept in step with it (Back, a pasted link, other writers).
export function useHashParam(key: string): string | null {
  const [value, setValue] = useState<string | null>(() => hashParams()[key] ?? null);
  useEffect(() => {
    const sync = (): void => setValue(hashParams()[key] ?? null);
    sync();
    return onHashParams(sync);
  }, [key]);
  return value;
}
