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

// The library's entries (null until first read) and the same by id: one object for every view.
type Library = { entries: LibraryEntry[] | null; byId: LibraryById };

let library: Library = { entries: null, byId: new Map() };
const listeners = new Set<(next: Library) => void>();

function publish(entries: LibraryEntry[]): void {
  library = { entries, byId: new Map(entries.map((entry) => [entry.id, entry])) };
  listeners.forEach((listener) => listener(library));
}

let asked = 0; // how many reads were started
let shown = 0; // the read whose answer is shown: an older one that comes later is dropped
let reading: { game: string | null; read: Promise<void> } | null = null; // the newest read, while in flight

// Read the library now, for a change just made: never answered by a read started before it.
export function loadLibrary(): Promise<void> {
  const turn = ++asked;
  const read = api.library.list()
    .then((answer) => { if (turn > shown) { shown = turn; publish(answer.entries); } })
    .catch(() => { if (!library.entries) publish([]); })
    .then(() => { if (turn === asked) reading = null; });
  reading = { game: api.addressGame(), read };
  return read;
}

// The library, read again when a view mounts, so a picture saved meanwhile appears; views that
// mount together share one read.
export function useLibrary(): Library {
  const [now, setNow] = useState<Library>(library);
  useEffect(() => {
    listeners.add(setNow);
    if (reading?.game !== api.addressGame()) loadLibrary();
    return () => { listeners.delete(setNow); };
  }, []);
  return now;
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
