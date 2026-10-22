// The address bar's half of "where you are". A hash, so every relative asset URL and the server's
// 404s stay as they are:
//
//   #/projects[/<id>]/workflow[/<step>]      #/catalog[/<tab>]
//   #/library                                #/prompts                  #/framesets
//
// The catalog was once a view of a project (#/projects[/<id>]/catalog[/<tab>]); such a link still
// opens it, now as the place it is.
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

export function formatRoute({ place, projectId = null, stage, tab = null }) {
  if (place === "library") return "#/library";
  if (place === "prompts") return "#/prompts";
  if (place === "framesets") return "#/framesets";
  if (place === "catalog") return tab ? `#/catalog/${tab}` : "#/catalog";
  const base = projectId ? `#/projects/${encodeURIComponent(projectId)}` : "#/projects";
  return stage ? `${base}/workflow/${stage}` : `${base}/workflow`;
}

// Null for a hash that names nothing known, so the caller falls back to resuming.
// `tabNames` are the catalog's tabs; an unknown one is a bad route, not a different page.
export function parseRoute(hash, stepNames, tabNames = []) {
  const { path, query } = split(hash);
  const parts = path.replace(/^\/?/, "").split("/").filter(Boolean);
  const params = Object.fromEntries(query);
  const route = (fields) => ({ place: "projects", projectId: null, stage: null, tab: null, params, ...fields });
  const catalog = (tab) => (tab && !tabNames.includes(tab) ? null : route({ place: "catalog", tab: tab || null }));
  if (parts[0] === "library" && parts.length === 1) return route({ place: "library" });
  if (parts[0] === "prompts" && parts.length === 1) return route({ place: "prompts" });
  if (parts[0] === "framesets" && parts.length === 1) return route({ place: "framesets" });
  if (parts[0] === "catalog" && parts.length <= 2) return catalog(parts[1]);
  if (parts[0] !== "projects") return null;
  // A project id sits before the view; the old shapes without one name the active project.
  let rest = parts.slice(1);
  let projectId = null;
  if (rest.length && rest[0] !== "workflow" && rest[0] !== "catalog") {
    try { projectId = decodeURIComponent(rest[0]); } catch (error) { return null; }
    rest = rest.slice(1);
  }
  if (rest[0] === "catalog" && rest.length <= 2) return catalog(rest[1]);
  if (rest[0] === "workflow" && rest.length <= 2) {
    if (rest.length === 1) return route({ projectId });
    return stepNames.includes(rest[1]) ? route({ projectId, stage: rest[1] }) : null;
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
