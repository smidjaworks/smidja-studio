// The address bar's half of "where you are". A hash, so every relative asset URL and the server's
// 404s stay as they are:
//
//   #/projects[/<id>]/generate[/<step>]      #/projects[/<id>]/compose[/<step>]
//   #/catalog[/<tab>]   #/library   #/prompts   #/framesets   #/game[?tab=<tab>]   #/levels[?level=<area id>]
//
// Generate and compose are the two halves of a project's steps; a step is named as the stepper
// names it (the generate step is "render", the compose step "scene"). Older links still open:
// #/projects[/<id>]/workflow[/<step>] with a step's id, and the catalog as a view of a project
// (#/projects[/<id>]/catalog[/<tab>]), now the place it is; #/disk, now the game place's first tab.
//
// then `?key=value` for what a page keeps on top of that (the open image, the library's filters).
// The path is the App's; the query belongs to whichever page wrote it, and a new path drops it.

import { useEffect, useState } from "../vendor/hooks.module.js";

const PARAMS_EVENT = "routeparams";

function split(hash) {
  const body = String(hash || "").replace(/^#/, "");
  const at = body.indexOf("?");
  return { path: at < 0 ? body : body.slice(0, at), query: new URLSearchParams(at < 0 ? "" : body.slice(at + 1)) };
}

export function hashPath(hash) {
  return split(hash).path;
}

// The places whose route is their name alone; the catalog adds a tab, projects a project and a step.
const PLAIN_PLACES = ["library", "prompts", "framesets", "game", "levels"];

// The project's two places, by the half of the chain they hold, and back.
const VIEW_OF_HALF = { make: "generate", build: "compose" };
const HALF_OF_VIEW = { generate: "make", compose: "build", workflow: null };
// A step whose name in the address is not its id (the stepper's name for it), and back.
const SEGMENT_OF_STEP = { generate: "render", compose: "scene" };
const STEP_OF_SEGMENT = { render: "generate", scene: "compose" };

// `half` says which of the project's places a step-less address names (make unless told).
export function formatRoute({ place, projectId = null, stage, tab = null, half = null }) {
  if (PLAIN_PLACES.includes(place)) return `#/${place}`;
  if (place === "catalog") return tab ? `#/catalog/${tab}` : "#/catalog";
  const base = projectId ? `#/projects/${encodeURIComponent(projectId)}` : "#/projects";
  const view = VIEW_OF_HALF[half] || "generate";
  return stage ? `${base}/${view}/${SEGMENT_OF_STEP[stage] || stage}` : `${base}/${view}`;
}

// Null for a hash that names nothing known, so the caller falls back to resuming.
// `tabNames` are the catalog's tabs; an unknown one is a bad route, not a different page.
export function parseRoute(hash, stepNames, tabNames = []) {
  const { path, query } = split(hash);
  const parts = path.replace(/^\/?/, "").split("/").filter(Boolean);
  const params = Object.fromEntries(query);
  const route = (fields) => ({ place: "projects", projectId: null, stage: null, tab: null, half: null, params, ...fields });
  const catalog = (tab) => (tab && !tabNames.includes(tab) ? null : route({ place: "catalog", tab: tab || null }));
  if (PLAIN_PLACES.includes(parts[0]) && parts.length === 1) return route({ place: parts[0] });
  if (parts[0] === "disk" && parts.length === 1) return route({ place: "game" });
  if (parts[0] === "catalog" && parts.length <= 2) return catalog(parts[1]);
  if (parts[0] !== "projects") return null;
  // A project id sits before the view; the old shapes without one name the active project.
  let rest = parts.slice(1);
  let projectId = null;
  if (rest.length && !Object.hasOwn(HALF_OF_VIEW, rest[0]) && rest[0] !== "catalog") {
    try { projectId = decodeURIComponent(rest[0]); } catch (error) { return null; }
    rest = rest.slice(1);
  }
  if (rest[0] === "catalog" && rest.length <= 2) return catalog(rest[1]);
  if (Object.hasOwn(HALF_OF_VIEW, rest[0]) && rest.length <= 2) {
    const half = HALF_OF_VIEW[rest[0]];
    if (rest.length === 1) return route({ projectId, half });
    // The old address used a step's id; the new one its name. Both open it.
    const stage = rest[0] === "workflow" ? rest[1] : STEP_OF_SEGMENT[rest[1]] || rest[1];
    return stepNames.includes(stage) ? route({ projectId, stage, half }) : null;
  }
  return rest.length === 0 && projectId ? route({ projectId }) : null;
}

export function hashParams() {
  return Object.fromEntries(split(location.hash).query);
}

// Merge `updates` into the hash's query (null or "" removes a key). Replaces the history entry unless
// `push` is set, so typing in a filter does not fill Back; opening something does. Neither fires
// `hashchange`, so the change is announced for useHashParam instead.
export function setHashParams(updates, { push = false } = {}) {
  const { path, query } = split(location.hash);
  for (const [key, value] of Object.entries(updates)) {
    if (value === null || value === undefined || value === "") query.delete(key);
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
export function dropHashParam(key) {
  if (history.state?.pushed?.includes(key)) {
    history.back();
    return true;
  }
  setHashParams({ [key]: null });
  return false;
}

// One query value, read from the address and kept in step with it (Back, a pasted link, other writers).
export function useHashParam(key) {
  const [value, setValue] = useState(() => hashParams()[key] ?? null);
  useEffect(() => {
    const sync = () => setValue(hashParams()[key] ?? null);
    sync();
    window.addEventListener("hashchange", sync);
    window.addEventListener(PARAMS_EVENT, sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener(PARAMS_EVENT, sync);
    };
  }, [key]);
  return value;
}
