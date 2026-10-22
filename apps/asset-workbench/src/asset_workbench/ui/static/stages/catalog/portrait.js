"use strict";

// What a link points at, as a picture. A link is only a pointer ({kind, ref, project}), so to show it this reads
// the library once, shared by everything on the page, so a star changed in the viewer shows in the
// character list at once. A frame set has no star: it shows its first frame.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { sourceOf } from "../../shared/sources.js";

let entries = null; // the library's entries, or null until first read
const listeners = new Set();

function publish(next) {
  entries = next;
  listeners.forEach((fn) => fn(next));
}

export function loadLibrary() {
  return api.library.list().then((d) => publish(d.entries)).catch(() => publish(entries || []));
}

// The library's entries by id, read again whenever a view mounts, so a picture saved meanwhile appears.
export function useLibrary() {
  const [now, setNow] = useState(entries);
  useEffect(() => {
    listeners.add(setNow);
    loadLibrary();
    return () => listeners.delete(setNow);
  }, []);
  return { entries: now, byId: new Map((now || []).map((e) => [e.id, e])) };
}

// Star or tag entries; the shared list changes as soon as the server has answered.
export function markLibrary(ids, change) {
  return api.library.mark(ids, change).then(() => loadLibrary());
}

// The thumbnail a link shows, or "" when its target is gone or unknown.
export function linkThumb(link, byId, width) {
  if (!link || link.ok === false) return "";
  // A library entry may have gone from the library while the link stayed.
  const entry = byId.get(link.ref);
  if (link.kind === "library" && !(entry && entry.exists !== false)) return "";
  return sourceOf(link).thumbUrl(link, width);
}

// The last part of a folder's path, for naming the project a frame set is in.
export function folderLabel(path) {
  const parts = String(path || "").split(/[\\/]/).filter(Boolean);
  return parts.length ? parts[parts.length - 1] : String(path || "");
}

// Its name for people: the library entry's label (or prompt), the frame set's name and its project.
export function linkLabel(link, byId) {
  if (!link) return "";
  if (link.kind === "frameset") return link.project ? `${link.ref} · ${folderLabel(link.project)}` : link.ref;
  const entry = byId.get(link.ref);
  return entry ? entry.label || entry.prompt || link.ref : link.ref;
}

export function entrySize(entry) {
  const p = (entry && entry.params) || {};
  return p.width && p.height ? `${p.width} x ${p.height}` : "";
}
