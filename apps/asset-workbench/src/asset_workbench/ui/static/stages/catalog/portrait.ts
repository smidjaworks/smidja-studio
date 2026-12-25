// What a link points at, as a picture. A link is only a pointer ({kind, ref, project}), so to show it this reads
// the library once, shared by everything on the page, so a star changed in the viewer shows in the
// character list at once. A frame set has no star: it shows its first frame.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { sourceOf } from "../../shared/sources.js";
import { sizeText } from "../../lib/format.js";
import { gameNameAt } from "../../shared/game_names.js";

export type LibraryEntry = Schema<"LibraryEntry">;
export type LibraryById = Map<string, LibraryEntry>;
// A link as the catalog holds it; `ok` false once its target is gone.
export type LinkLike = { kind: string; ref: string; project?: string | null; ok?: boolean };

// Whether two links point at the same thing.
export const sameLink = (a: LinkLike, b: LinkLike): boolean =>
  a.kind === b.kind && a.ref === b.ref && (a.project || null) === (b.project || null);

type Listener = (next: LibraryEntry[]) => void;

let entries: LibraryEntry[] | null = null; // the library's entries, or null until first read
const listeners = new Set<Listener>();

function publish(next: LibraryEntry[]): void {
  entries = next;
  listeners.forEach((listener) => listener(next));
}

export function loadLibrary(): Promise<void> {
  return api.library.list().then((answer) => publish(answer.entries)).catch(() => publish(entries || []));
}

// The library's entries by id, read again whenever a view mounts, so a picture saved meanwhile appears.
export function useLibrary(): { entries: LibraryEntry[] | null; byId: LibraryById } {
  const [now, setNow] = useState<LibraryEntry[] | null>(entries);
  useEffect(() => {
    listeners.add(setNow);
    loadLibrary();
    return () => { listeners.delete(setNow); };
  }, []);
  return { entries: now, byId: new Map((now || []).map((entry) => [entry.id, entry])) };
}

// Star or tag entries; the shared list changes as soon as the server has answered.
export function markLibrary(ids: string[], change: Omit<BodyOf<"markLibrary">, "ids">): Promise<void> {
  return api.library.mark(ids, change).then(() => loadLibrary());
}

// The thumbnail a link shows, or "" when its target is gone or unknown.
export function linkThumb(link: LinkLike | null | undefined, byId: LibraryById, width?: number): string {
  if (!link || link.ok === false) return "";
  // A library entry may have gone from the library while the link stayed.
  const entry = byId.get(link.ref);
  if (link.kind === "library" && !(entry && entry.exists !== false)) return "";
  return sourceOf(link).thumbUrl(link, width);
}

// Its name for people: the library entry's label (or prompt), the frame set's name and its project.
export function linkLabel(link: LinkLike | null | undefined, byId: LibraryById): string {
  if (!link) return "";
  if (link.kind === "frameset") return link.project ? `${link.ref} · ${gameNameAt(link.project)}` : link.ref;
  const entry = byId.get(link.ref);
  return entry ? entry.label || entry.prompt || link.ref : link.ref;
}

export function entrySize(entry: LibraryEntry | null | undefined): string {
  const params = (entry && entry.params) || {};
  return sizeText(params.width as number | null | undefined, params.height as number | null | undefined); // params is free-form JSON
}
