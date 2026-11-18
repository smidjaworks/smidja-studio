// A character's gallery apart from its drawing (gallery.tsx): which pictures a filter shows, how
// many each role has, what is picked (click, shift-click a range, ctrl-click one more) and the
// writes: a role or a caption on one or many, the portrait, taking pictures out, adding files.

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { toggled } from "../../lib/collections.js";
import { useRangePick } from "../../lib/range_pick.js";
import { DRAWN_FROM } from "../../shared/character_refs.js";
import type { RefRole } from "../../shared/character_refs.js";
import { readImageFile } from "../../shared/picker.js";
import type { Act, Character } from "./state.js";
import { t, tn, tw } from "../../lib/i18n.js";

export type GalleryRef = Character["references"][number];
export type GalleryFilter = "all" | RefRole;

export const roleOf = (ref: GalleryRef): RefRole => ref.role || DRAWN_FROM;

export const shownOf = (refs: ReadonlyArray<GalleryRef>, filter: GalleryFilter): GalleryRef[] =>
  refs.filter((ref) => filter === "all" || roleOf(ref) === filter);

export const countOf = (refs: ReadonlyArray<GalleryRef>, filter: GalleryFilter): number => shownOf(refs, filter).length;

// The assets on this character's pictures (`character:` finds every one of them); one picture's
// opens it there.
export function assetsHref(character: Character, refs: ReadonlyArray<GalleryRef>): string {
  const term = /\s/.test(character.name) ? `character:"${character.name}"` : `character:${character.name}`;
  const one: Record<string, string> = refs.length === 1 && refs[0].kind === "library" ? { item: refs[0].ref } : {};
  return "#/assets?" + new URLSearchParams({ state: "all", q: term, ...one }).toString();
}

// What is picked, by id: a click picks one alone, ctrl- or cmd-click (or a tile's tick) adds or drops
// one, shift-click the range from the last one clicked among those shown.
export function useGalleryPick() {
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const pick = useRangePick((ref: GalleryRef) => ref.id, {
    plain: "only",
    onRange: (range) => setPicked(new Set(range.map((ref) => ref.id))),
    onToggle: (ref) => setPicked((now: Set<string>) => toggled(now, ref.id)),
    onOnly: (ref) => setPicked(new Set([ref.id])),
  });
  const click = (id: string, event: MouseEvent, shown: ReadonlyArray<GalleryRef>) => {
    const ref = shown.find((one) => one.id === id);
    if (ref) pick.click(ref, event, shown);
  };
  const toggle = (id: string) => setPicked((now: Set<string>) => toggled(now, id));
  return { picked, click, toggle, clear: () => setPicked(new Set()), keepOnly: (ids: Set<string>) => setPicked(ids) };
}

const linkOf = ({ kind, ref, project }: GalleryRef) => ({ kind, ref, project });

// The writes of the gallery; each reads the catalog again (act) and says what it did.
export function galleryWrites(character: Character, act: Act) {
  const refs = character.references || [];
  const update = (ids: string[], change: { role?: RefRole; caption?: string }, said: string) =>
    act(api.catalog.characters.updateRefs({ character_id: character.id, ids, ...change }), said);
  return {
    setRole: (ids: string[], role: RefRole) => update(ids, { role }, tn(ids.length, "{n} picture is {role} now", "{n} pictures are {role} now", { role: tw(role) })),
    setCaption: (id: string, caption: string) => update([id], { caption }, t("saved the caption")),
    usePortrait: (ref: GalleryRef) => act(api.catalog.characters.save({ id: character.id, portrait: linkOf(ref) }), t("{name} has a new portrait", { name: character.name })),
    takeOut: (ids: Set<string>) => act(api.catalog.characters.save({ id: character.id, references: refs.filter((ref) => !ids.has(ref.id)).map(linkOf) }),
      tn(ids.size, "took {n} picture out of the gallery", "took {n} pictures out of the gallery")),
    addFiles: (files: File[], role: RefRole) => act(Promise.all(files.map((file) => readImageFile(file)
      .then((read) => api.board.picture({ upload: { name: read.name, data: read.data } }))))
      .then((kept) => api.catalog.characters.addReferences({ id: character.id, role, pictures: kept.map((one) => ({ kind: one.source.kind, ref: one.source.ref })) })),
    tn(files.length, "added {n} picture", "added {n} pictures")),
  };
}
