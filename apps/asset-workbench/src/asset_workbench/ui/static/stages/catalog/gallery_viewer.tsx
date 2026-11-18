// A character's gallery opened big (TODO canvas 2026-11-18-b, G2): a double-click on a tile or its
// enlarge button opens the assets' viewer (shared/lightbox.tsx) on the pictures the filter
// shows, stepping through them in the grid's order, with the sections the assets place shows.
// A library picture has what the viewer offers it there: its star and tags, its history and what
// it was made from, open in another program and describe's tag suggestions; *open in assets* goes
// to it there, and remove takes it out of this gallery (asked first, it stays in assets).

import type { JSX } from "preact";
import { Lightbox } from "../../shared/lightbox.js";
import type { LightboxItem, MarkChange } from "../../shared/lightbox_details.js";
import type { ItemAction } from "../../shared/item_menu.js";
import { sourceOf } from "../../shared/sources.js";
import { linkLabel, markLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { assetsHref } from "./gallery_model.js";
import type { GalleryRef } from "./gallery_model.js";
import type { Character } from "./state.js";
import { t } from "../../lib/i18n.js";

// A tile as the viewer shows it: the library entry it points at, or only its picture and name.
type ViewedRef = LightboxItem & { link: GalleryRef; entryId?: string };

function viewedOf(link: GalleryRef, byId: LibraryById): ViewedRef {
  const entry = link.kind === "library" ? byId.get(link.ref) : undefined;
  const src = sourceOf(link).imageUrl(link);
  if (entry) return { ...entry, id: link.id, entryId: entry.id, link, src } as unknown as ViewedRef;
  return { id: link.id, link, src, label: link.caption || linkLabel(link, byId) } as unknown as ViewedRef;
}

// The library entry a viewed tile is, when it is one.
const entryOf = (item: LightboxItem): string | undefined => (item as ViewedRef).entryId;

type GalleryViewerProps = {
  character: Character;
  shown: GalleryRef[];
  byId: LibraryById;
  at: number;
  onIndex: (at: number) => void;
  onClose: () => void;
  onTakeOut: (ids: Set<string>) => void;
};

export function GalleryViewer({ character, shown, byId, at, onIndex, onClose, onTakeOut }: GalleryViewerProps): JSX.Element {
  const items = shown.map((link) => viewedOf(link, byId));
  const library = (item: LightboxItem) => entryOf(item) || "";
  const openInAssets = (item: LightboxItem): ItemAction => ({
    id: "assets", label: t("open in assets"), onPick: () => { location.hash = assetsHref(character, [(item as ViewedRef).link]); },
  });
  return (
    <Lightbox items={items} index={Math.min(at, items.length - 1)} onIndex={onIndex} onClose={onClose} place="assets"
      heading={t("gallery of {name}", { name: character.name })}
      onMark={items.every(entryOf) ? (item: LightboxItem, change: MarkChange) => { markLibrary([library(item)], change); } : undefined}
      historyOf={items.every(entryOf) ? (item: LightboxItem) => ({ kind: "library", id: library(item) }) : undefined}
      editorOf={(item: LightboxItem) => (entryOf(item) ? { kind: "library", id: library(item) } : null)}
      suggestOf={items.every(entryOf) ? (item: LightboxItem) => ({ library_id: library(item) }) : null}
      alsoOf={(item: LightboxItem) => (entryOf(item) ? [openInAssets(item)] : [])}
      onDelete={(item: LightboxItem) => onTakeOut(new Set([(item as ViewedRef).link.id]))} />
  );
}
