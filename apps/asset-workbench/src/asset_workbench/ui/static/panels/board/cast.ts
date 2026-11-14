// The catalog as a board needs it (board prototyping canvas 2026-11-13, E1; M1 step 3): a board
// that holds a character's card reads the open game's catalog and its coverage, as the catalog
// place does (`GET /catalog.json`, `GET /catalog/coverage.json`), and keeps three things true
// from it, none of them a step of undo:
//   - a card's name is the catalog's (useCastNames);
//   - a character with a card on this board is linked to the board in the catalog, by the card's
//     id, and unlinked when the card goes (useCastLinks): the character drawer's *from the
//     board* list. An undo or a redo that brings a card back or takes it off is followed too;
//   - what make… reads of a card is the character's (readingsOf): its portrait and references as
//     pictures, its name and description as a note.
// What is drawn is character.tsx's. The board itself keeps only `ref` and `name` (board.py).

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { playsOf } from "../../shared/catalog_slots.js";
import { GAP, bounds, freeSpot, newId } from "./model.js";
import type { BoardItem, CharacterItem, ChangeOptions, ItemPatch, NoteItem, PictureItem, Point } from "./model.js";
import { KINDS, pickedItem } from "./kinds.js";

export type CatalogData = Answer<"getCatalog">;
export type Coverage = Answer<"getCatalogCoverage">;
export type Character = Schema<"Character">;
type AnimType = Schema<"AnimType">;
type Link = Schema<"Link">;

// The game's catalog, null until read; `reload` reads it again.
export type Cast = { data: CatalogData | null; matrix: Coverage | null; reload: () => Promise<void> };

// A new card's frame: its head and its reel.
export const CARD = { w: 300, h: 176 };

export const createCharacter = (at: Point, character: { id: string; name: string }): CharacterItem => ({
  id: newId(), kind: "character", x: Math.round(at.x - CARD.w / 2), y: Math.round(at.y - CARD.h / 2), ...CARD,
  ref: character.id, name: character.name,
});

// The catalog as last read for the board shown, for what is asked with no component to ask from
// (readingsOf). A board opened starts with none.
let known: CatalogData | null = null;
const characterOf = (ref: string): Character | undefined => known?.characters.find((one) => one.id === ref);

// The board's catalog: read once the board holds a card (`isNeeded`), and again when asked.
export function useBoardCast(isNeeded: boolean): Cast {
  const [read, setRead] = useState<{ data: CatalogData; matrix: Coverage } | null>(null);
  useState(() => { known = null; });
  const reload = (): Promise<void> => Promise.all([api.catalog.read(), api.catalog.coverage()])
    .then(([data, matrix]) => { known = data; setRead({ data, matrix }); })
    .catch(() => undefined); // unread, a card shows its last name and nothing is linked
  useEffect(() => { if (isNeeded) reload(); }, [isNeeded]);
  return { data: read?.data ?? null, matrix: read?.matrix ?? null, reload };
}

// Whether a board holds a character's card, so its catalog is read.
export const hasCards = (items: ReadonlyArray<BoardItem> | undefined): boolean => !!items?.some((it) => it.kind === "character");

// The character cards among things.
export const cardsOf = (items: ReadonlyArray<BoardItem>): CharacterItem[] => items.filter((it): it is CharacterItem => it.kind === "character");

type Patch = (id: string, patch: ItemPatch, opts?: ChangeOptions) => void;

// A card whose character was renamed in the catalog takes the new name, quietly.
export function useCastNames(items: ReadonlyArray<BoardItem> | undefined, cast: Cast, patch: Patch): void {
  useEffect(() => {
    if (!cast.data || !items) return;
    for (const card of cardsOf(items)) {
      const name = cast.data.characters.find((one) => one.id === card.ref)?.name;
      if (name != null && name !== card.name) patch(card.id, { name }, { history: false });
    }
  }, [items, cast.data]);
}

type BoardLink = { project: string | null; board_id: string; item_ids: string[] };

// The character's links as a save takes them, its link to this board holding the cards `now`
// and none of the cards `gone`; null when it is so already. A link left with nothing is dropped.
function linksFor(character: Character, boardId: string, now: string[], gone: string[]): BoardLink[] | null {
  const mine = character.boards.find((link) => link.here && link.board_id === boardId);
  const linked = mine?.item_ids ?? [];
  const missing = now.filter((id) => !linked.includes(id));
  const stale = gone.filter((id) => linked.includes(id));
  if (!missing.length && !stale.length) return null;
  const ids = [...linked.filter((id) => !stale.includes(id)), ...missing];
  const others = character.boards.filter((link) => link !== mine).map(({ project, board_id, item_ids }) => ({ project, board_id, item_ids }));
  return ids.length ? [...others, { project: mine?.project ?? null, board_id: boardId, item_ids: ids }] : others;
}

// Every character whose link to the board is not what its cards say, with the links to save.
function owedLinks(data: CatalogData, boardId: string, cards: CharacterItem[], seen: ReadonlyMap<string, string>) {
  return data.characters.flatMap((character) => {
    const now = cards.filter((card) => card.ref === character.id).map((card) => card.id);
    const gone = [...seen].filter(([id, ref]) => ref === character.id && !now.includes(id)).map(([id]) => id);
    const boards = linksFor(character, boardId, now, gone);
    return boards ? [{ id: character.id, boards }] : [];
  });
}

// The catalog's link from a character to this board follows its cards: put on, it is linked by
// the card's id; taken off (or undone), unlinked. The catalog is read again after a write.
export function useCastLinks(boardId: string, items: ReadonlyArray<BoardItem> | undefined, cast: Cast): void {
  const seenRef = useRef<Map<string, string>>(new Map());
  const busyRef = useRef(false);
  const cards = cardsOf(items ?? []);
  const key = cards.map((card) => `${card.id}:${card.ref}`).join(" ");
  useEffect(() => {
    if (!cast.data || !items || busyRef.current) return;
    const owed = owedLinks(cast.data, boardId, cards, seenRef.current);
    seenRef.current = new Map(cards.map((card) => [card.id, card.ref]));
    if (!owed.length) return;
    busyRef.current = true;
    Promise.all(owed.map((body) => api.catalog.characters.save(body))).catch(() => undefined)
      .then(() => { busyRef.current = false; return cast.reload(); });
  }, [key, cast.data]);
}

const isKept = (link: Link | null): link is Link => !!link && link.kind === "library" && link.ok !== false;

// The library entries a character is drawn from, each once: its portrait, its references, then
// the sheets its animations are packed in.
export function partRefs(data: CatalogData, character: Character): string[] {
  const pictures = [character.portrait, ...character.references].filter(isKept).map((link) => link.ref);
  const sheets = data.animations.filter((slot) => slot.character_id === character.id && slot.sheet_ref && slot.sheet_ok !== false)
    .map((slot) => slot.sheet_ref as string);
  return [...new Set([...pictures, ...sheets])];
}

// *lay out its parts*: the character's portrait, references and sheets as board pictures (a sheet
// plays, as any library sheet does), in a row beside its card, in a group named after it. The
// things to put on the board; none when it has no kept part.
export async function laidOut(card: CharacterItem, refs: string[], items: ReadonlyArray<BoardItem>): Promise<BoardItem[]> {
  const answers = await Promise.all(refs.map((ref) => api.board.picture({ library_id: ref }).catch(() => null)));
  let x = 0;
  const pictures = answers.filter((answer) => answer !== null).map((answer) => {
    const made = pickedItem(answer, { x: 0, y: 0 });
    const placed = { ...made, x, y: 0 };
    x += made.w + 16;
    return placed;
  });
  const frame = bounds(pictures);
  if (!frame) return [];
  const group = { ...KINDS.group.create(frame), name: card.name };
  const free = freeSpot(items, { ...group, x: card.x + card.w + GAP, y: card.y });
  const by = { x: free.x - group.x, y: free.y - group.y };
  return [group, ...pictures].map((it) => ({ ...it, x: it.x + by.x, y: it.y + by.y }));
}

// What make… reads of a card (kinds.tsx, `readsAs`): the character's portrait and references as
// pictures, its name and description as a note. Nothing of a character the catalog no longer
// has, or before the catalog is read.
export function readingsOf(card: CharacterItem): BoardItem[] {
  const character = characterOf(card.ref);
  if (!character) return [];
  const frame = { x: card.x, y: card.y, w: card.w, h: card.h };
  const refs = [...new Set([character.portrait, ...character.references].filter(isKept).map((link) => link.ref))];
  const pictures = refs.map((ref, at): PictureItem =>
    ({ ...frame, id: `${card.id}-p${at}`, kind: "picture", source: { kind: "library", ref }, name: character.name }));
  const words: NoteItem = { ...frame, id: `${card.id}-n`, kind: "note", text: [`# ${character.name}`, character.description.trim()].filter(Boolean).join("\n\n") };
  return [...pictures, words];
}

// One column of a card's reel: an animation type the character has made (`url` plays it) or
// still owes (required, nothing to play).
export type ReelSlot = { type: AnimType; url: string | null };

// A reel's slots that play, in their order.
export type MadeSlot = { type: AnimType; url: string };
export const madeOf = (reel: ReadonlyArray<ReelSlot>): MadeSlot[] =>
  reel.flatMap(({ type, url }) => (url ? [{ type, url }] : []));

// The card's reel, in the catalog's order of animation types: for each type the character
// requires or has, what plays of it (the first of its directions that plays), as the coverage
// matrix and the slots say.
export function reelOf(data: CatalogData, matrix: Coverage, character: Character): ReelSlot[] {
  const row = matrix.rows.find((one) => one.character_id === character.id);
  if (!row) return [];
  return matrix.anim_types.flatMap((type): ReelSlot[] => {
    const cell = row.cells[type.id];
    if (!cell) return [];
    const slots = data.animations.filter((slot) => slot.character_id === character.id && slot.anim_type_id === type.id);
    const url = slots.map((slot) => playsOf(slot)).find((plays) => !!plays) ?? null;
    return url || cell.required ? [{ type, url }] : [];
  });
}
