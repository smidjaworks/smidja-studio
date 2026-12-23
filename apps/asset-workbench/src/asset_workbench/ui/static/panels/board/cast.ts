// The catalog as a board needs it (board prototyping canvas 2026-11-13, E1; M1 step 3): a board
// that holds a character's card reads the open game's catalog and its coverage, as the catalog
// place does (`GET /catalog.json`, `GET /catalog/coverage.json`), and keeps three things true
// from it, none of them a step of undo:
//   - a card's name is the catalog's (useCastNames);
//   - a character with a card on this board is linked to the board in the catalog, by the card's
//     id, and unlinked once the card is not on it (useCastLinks): the character drawer's *from the
//     board* list. An undo or a redo that brings a card back or takes it off is followed too;
//   - what make… reads of a card is the character's (readingsOf): its portrait and references as
//     pictures, its name and description as a note.
// What is drawn is character.tsx's. The board itself keeps only `ref` and `name` (board.py).

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { useBanner } from "../../ui/banner.js";
import { playsOf } from "../../shared/catalog_slots.js";
import { drawnFrom } from "../../shared/character_refs.js";
import { GAP, bounds, freeSpot, newId } from "./model.js";
import type { BoardItem, CharacterItem, ChangeOptions, ItemPatch, NoteItem, PictureItem, Point } from "./model.js";
import { KINDS, pickedItem } from "./kinds.js";

export type CatalogData = Answer<"getCatalog">;
export type Coverage = Answer<"getCatalogCoverage">;
export type Character = Schema<"Character">;
type AnimType = Schema<"AnimType">;
type Link = Schema<"Link">;

// The game's catalog and its coverage as a board has read them, each null until read: what a
// card's height and what make… reads of it are worked out from (kinds.tsx, `tall`, `readsAs`).
export type CastRead = { data: CatalogData | null; matrix: Coverage | null };

// The board's catalog; `reload` reads it again.
export type Cast = CastRead & { reload: () => Promise<boolean> };

// A card's measures, as style.css draws them (`.bd-char-*`): a new card's width; its head alone
// (a 44 px portrait in 8 px of padding and a 1 px border); the 8 px between its parts; a reel
// cell and a sound's line with the gap to the next; the padding and border at its two sides.
export const CARD_W = 300;
const HEAD_H = 62;
const PART_GAP = 8;
const ANIM = { w: 64, h: 82, gap: 10 };
const SOUND = { h: 24, gap: 4 };
const SIDES = 22;

// `count` things `size` high in a column, `gap` apart, under the part above; 0 for none.
const stacked = (count: number, size: number, gap: number): number => (count ? PART_GAP + count * size + (count - 1) * gap : 0);

// How high a card `w` wide is: its head, the made animations in as many rows as its width
// takes, and its sounds. The card is as tall as what the character has.
export function cardHeight(character: Character, reel: ReadonlyArray<ReelSlot>, w: number): number {
  const made = madeOf(reel).length;
  const perRow = Math.max(1, Math.floor((w - SIDES + ANIM.gap) / (ANIM.w + ANIM.gap)));
  return HEAD_H + stacked(Math.ceil(made / perRow), ANIM.h, ANIM.gap) + stacked(character.sounds.length, SOUND.h, SOUND.gap);
}

// A new card, its middle at `at`; `h` its height where the catalog is at hand (the dialog's),
// else its head's until the board has read the catalog (heightOf).
export const createCharacter = (at: Point, character: { id: string; name: string }, h = HEAD_H): CharacterItem => ({
  id: newId(), kind: "character", x: Math.round(at.x - CARD_W / 2), y: Math.round(at.y - h / 2), w: CARD_W, h,
  ref: character.id, name: character.name,
});

// The character `ref` names in the board's catalog; undefined before it is read, or for one it has not.
export const characterOf = (cast: CastRead | null, ref: string): Character | undefined =>
  cast?.data?.characters.find((one) => one.id === ref);

// How high a card is (kinds.tsx, `tall`): what its character has in the board's catalog `cast`,
// at the card's width; its head alone once the catalog no longer has the character; null before
// the catalog is read.
export function heightOf(card: CharacterItem, cast: CastRead | null): number | null {
  if (!cast?.data || !cast.matrix) return null;
  const character = characterOf(cast, card.ref);
  return character ? cardHeight(character, reelOf(cast.data, cast.matrix, character), card.w) : HEAD_H;
}

// The catalog read again when the window is shown again (a tie or a name changed in another
// window, or in the catalog place of this one, shows when the board does).
function useReadOnShow(isNeeded: boolean, reload: () => Promise<unknown>): void {
  useEffect(() => {
    if (!isNeeded) return undefined;
    const onShow = () => { if (document.visibilityState === "visible") reload(); };
    window.addEventListener("focus", onShow);
    document.addEventListener("visibilitychange", onShow);
    return () => { window.removeEventListener("focus", onShow); document.removeEventListener("visibilitychange", onShow); };
  }, [isNeeded]);
}

// The board's catalog: read once the board holds a card (`isNeeded`), again when the window is
// shown again, and when asked (the character dialog asks as it opens). `reload` answers whether
// it was read.
export function useBoardCast(isNeeded: boolean): Cast {
  const [read, setRead] = useState<{ data: CatalogData; matrix: Coverage } | null>(null);
  const reload = (): Promise<boolean> => api.catalog.withCoverage()
    .then((answer) => { setRead(answer); return true; })
    .catch(() => false); // unread, a card shows its last name and nothing is linked
  useEffect(() => { if (isNeeded) reload(); }, [isNeeded]);
  useReadOnShow(isNeeded, reload);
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
      const name = characterOf(cast, card.ref)?.name;
      if (name != null && name !== card.name) patch(card.id, { name }, { history: false });
    }
  }, [items, cast.data]);
}

type BoardLink = { project: string | null; board_id: string; item_ids: string[] };

// The character's links as a save takes them, its link to this board holding exactly the cards
// `now`; null when it is so already. A link left with nothing is dropped.
function linksFor(character: Character, boardId: string, now: string[]): BoardLink[] | null {
  const mine = character.boards.find((link) => link.here && link.board_id === boardId);
  const linked = mine?.item_ids ?? [];
  const missing = now.filter((id) => !linked.includes(id));
  const kept = linked.filter((id) => now.includes(id));
  if (!missing.length && kept.length === linked.length) return null;
  const ids = [...kept, ...missing];
  const others = character.boards.filter((link) => link !== mine).map(({ project, board_id, item_ids }) => ({ project, board_id, item_ids }));
  return ids.length ? [...others, { project: mine?.project ?? null, board_id: boardId, item_ids: ids }] : others;
}

// Every character whose link to the board is not what its cards on it say, with the links to
// save. The board is the truth: a linked card no longer on it is unlinked, however it went
// (taken off before the catalog was read, in another window, by an undo).
function owedLinks(data: CatalogData, boardId: string, cards: CharacterItem[]) {
  return data.characters.flatMap((character) => {
    const now = cards.filter((card) => card.ref === character.id).map((card) => card.id);
    const boards = linksFor(character, boardId, now);
    return boards ? [{ id: character.id, boards }] : [];
  });
}

// The catalog's link from a character to this board follows its cards: put on, it is linked by
// the card's id; taken off (or undone), unlinked. The catalog is read again after a write. A save
// that fails is said, and the next change or read tries it again.
export function useCastLinks(boardId: string, items: ReadonlyArray<BoardItem> | undefined, cast: Cast): void {
  const showBanner = useBanner();
  const busyRef = useRef(false);
  const cards = cardsOf(items ?? []);
  const key = cards.map((card) => `${card.id}:${card.ref}`).join(" ");
  useEffect(() => {
    if (!cast.data || !items || busyRef.current) return;
    const owed = owedLinks(cast.data, boardId, cards);
    if (!owed.length) return;
    busyRef.current = true;
    Promise.all(owed.map((body) => api.catalog.characters.save(body)))
      .then(() => { busyRef.current = false; return cast.reload(); })
      .catch((error: Error) => { busyRef.current = false; showBanner.error(error); });
  }, [key, cast.data]);
}

const isKept = (link: Link | null): link is Link => !!link && link.kind === "library" && link.ok !== false;

// The library entries a character is drawn from, each once: its portrait, its references, then
// the sheets its animations are packed in.
export function partRefs(data: CatalogData, character: Character): string[] {
  const pictures = [character.portrait, ...drawnFrom(character.references)].filter(isKept).map((link) => link.ref);
  const sheets = data.animations.filter((slot) => slot.character_id === character.id && slot.sheet_ref && slot.sheet_ok !== false)
    .map((slot) => slot.sheet_ref as string);
  return [...new Set([...pictures, ...sheets])];
}

// *lay out its parts*: the character's portrait, references and sheets as board pictures (a sheet
// plays, as any library sheet does), in a row beside its card, in a group named after it. The
// things to put on the board; none when it has no kept part.
export async function laidOut(card: CharacterItem, refs: string[], items: ReadonlyArray<BoardItem>): Promise<BoardItem[]> {
  // A part that cannot be read (removed meanwhile) is left out; the rest are laid out.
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
// pictures, its name and description as a note, from the board's catalog `cast`. Nothing of a
// character the catalog no longer has, or before the catalog is read.
export function readingsOf(card: CharacterItem, cast: CastRead | null): BoardItem[] {
  const character = characterOf(cast, card.ref);
  if (!character) return [];
  const frame = { x: card.x, y: card.y, w: card.w, h: card.h };
  const refs = [...new Set([character.portrait, ...drawnFrom(character.references)].filter(isKept).map((link) => link.ref))];
  const pictures = refs.map((ref, at): PictureItem =>
    ({ ...frame, id: `${card.id}-p${at}`, kind: "picture", source: { kind: "library", ref }, name: character.name }));
  const words: NoteItem = { ...frame, id: `${card.id}-n`, kind: "note", text: [`# ${character.name}`, character.description.trim()].filter(Boolean).join("\n\n") };
  return [...pictures, words];
}

// One column of a card's reel: an animation type the character has made (`url` plays it) or
// still owes (required, nothing to play).
export type ReelSlot = { type: AnimType; url: string | null };

// What is made of a character, as a line says it: "2 of 5 made", or "nothing made yet".
export const madeLine = (reel: ReadonlyArray<ReelSlot>): string => {
  const made = madeOf(reel).length;
  return made ? t("{made} of {all} made", { made, all: reel.length }) : t("nothing made yet");
};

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
