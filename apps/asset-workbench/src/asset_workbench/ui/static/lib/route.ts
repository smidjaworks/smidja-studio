// The address bar's half of "where you are". A hash, so every relative asset URL and the server's
// 404s stay as they are:
//
//   #/projects[/<id>]/generate[/<step>]      #/projects[/<id>]/compose[/<step>]
//   #/board   #/catalog[/<tab>]   #/assets   #/prompts   #/framesets   #/game[?tab=<tab>]   #/levels[?level=<area id>]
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
import { NAV_ITEMS as NAV } from "./nav.js";

export type Route = {
  place: string;
  projectId: string | null;
  stage: string | null;
  tab: string | null;
  half: string | null;
  params: Record<string, string>;
};
export type RouteTarget = { place: string; projectId?: string | null; stage?: string | null; tab?: string | null; half?: string | null };
type HashParamValue = string | number | boolean | null | undefined;

const PARAMS_EVENT = "routeparams";

function splitHash(hash: unknown): { path: string; query: URLSearchParams } {
  const body = String(hash || "").replace(/^#/, "");
  const at = body.indexOf("?");
  return { path: at < 0 ? body : body.slice(0, at), query: new URLSearchParams(at < 0 ? "" : body.slice(at + 1)) };
}

const partsOf = (path: string): string[] => path.replace(/^\/?/, "").split("/").filter(Boolean);

// The library's old address, #/library[?…], is the assets on what is kept (which is what the
// library was), and the gallery step's (…/generate/gallery[?image=…]) the assets on everything,
// its open image the open item: spelt so in place, before anything reads the address.
export function respellOld(): void {
  const { path, query } = splitHash(location.hash);
  const parts = partsOf(path);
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

// The rail's places and their paths come from nav.json. A place without a half is its path alone
// ("#/library"); the catalog adds a tab. A half's place is a view of the project ("#/projects/generate"),
// the last part of its path, with a project before it and a step after.
const segmentOf = (path: string): string => path.replace(/^#\/?/, "").split("/").pop() ?? "";
const PLAIN_PLACES: Record<string, string> = Object.fromEntries(NAV.filter((item) => !item.half).map((item) => [segmentOf(item.path), item.id]));
// Old addresses that still open a place (#/disk, now the game place's first tab).
const ALIASES: Record<string, string> = Object.fromEntries(NAV.flatMap((item) => (item.aliases || []).map((alias) => [segmentOf(alias), item.id])));
const PATH_OF: Record<string, string> = Object.fromEntries(NAV.map((item) => [item.id, item.path]));

// The project's two places, by the half of the chain they hold, and back ("workflow" is the old
// view that held both).
const VIEW_OF_HALF: Record<string, string> = Object.fromEntries(NAV.filter((item) => item.half).map((item) => [item.half, segmentOf(item.path)]));
const HALF_OF_VIEW: Record<string, string | null> = {
  ...Object.fromEntries(Object.entries(VIEW_OF_HALF).map(([half, view]) => [view, half])),
  workflow: null,
};
// A step whose name in the address is not its id (the stepper's name for it), and back.
const SEGMENT_OF_STEP: Record<string, string> = { generate: "render", compose: "scene" };
const STEP_OF_SEGMENT: Record<string, string> = { render: "generate", scene: "compose" };

// `half` says which of the project's places a step-less address names (make unless told).
export function formatRoute({ place, projectId = null, stage, tab = null, half = null }: RouteTarget): string {
  if (place === "catalog" && tab) return `${PATH_OF.catalog}/${tab}`;
  if (place !== "projects" && PATH_OF[place]) return PATH_OF[place];
  const base = projectId ? `#/projects/${encodeURIComponent(projectId)}` : "#/projects";
  const view = (half && VIEW_OF_HALF[half]) || VIEW_OF_HALF.make;
  return stage ? `${base}/${view}/${SEGMENT_OF_STEP[stage] || stage}` : `${base}/${view}`;
}

// The place a first segment names on its own (a plain place or an old alias), or null.
const plainPlaceOf = (segment: string | undefined): string | null => {
  if (segment === undefined) return null;
  if (Object.hasOwn(PLAIN_PLACES, segment)) return PLAIN_PLACES[segment];
  return Object.hasOwn(ALIASES, segment) ? ALIASES[segment] : null;
};

type RouteMaker = (fields: Partial<Route>) => Route;

// What follows #/projects[/<id>]: the catalog, one of the halves with or without a step, or the
// project alone.
function projectRoute(rest: string[], projectId: string | null, stepNames: ReadonlyArray<string>,
  route: RouteMaker, catalog: (tab: string | undefined) => Route | null): Route | null {
  if (rest[0] === "catalog" && rest.length <= 2) return catalog(rest[1]);
  if (Object.hasOwn(HALF_OF_VIEW, rest[0]) && rest.length <= 2) {
    const half = HALF_OF_VIEW[rest[0]];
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
  const catalog = (tab: string | undefined): Route | null => (tab && !tabNames.includes(tab) ? null : route({ place: "catalog", tab: tab || null }));
  const plain = plainPlaceOf(parts[0]);
  if (plain === "catalog" && parts.length <= 2) return catalog(parts[1]);
  if (plain && parts.length === 1) return route({ place: plain });
  if (parts[0] !== "projects") return null;
  // A project id sits before the view; the old shapes without one name the active project.
  let rest = parts.slice(1);
  let projectId: string | null = null;
  if (rest.length && !Object.hasOwn(HALF_OF_VIEW, rest[0]) && rest[0] !== "catalog") {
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
    const pushed = Object.keys(updates).filter((key) => updates[key] != null && updates[key] !== "");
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
