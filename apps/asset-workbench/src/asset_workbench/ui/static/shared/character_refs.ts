// A catalog character's gallery (canvas 2026-11-17, G2a): what each picture of it is. Only a
// reference is drawn from, so only a reference goes where a render is made from the character
// (generate with a character, a board's character card, make… on a card); promotional and concept
// art stays with the character. The server filters the same way (catalog/repository/refs.py).

import { w } from "../lib/i18n.js";

export type RefRole = Schema<"RefRole">;
type GalleryLink = Schema<"CharacterRef">;

export const DRAWN_FROM: RefRole = "reference";

// The roles a person sets, in order, with their words; `other` is kept but never offered.
export const ROLE_WORDS: ReadonlyArray<[RefRole, string]> = [
  ["reference", w("reference")],
  ["promotional", w("promotional")],
  ["concept", w("concept")],
];

export const isDrawnFrom = (link: Pick<GalleryLink, "role">): boolean => (link.role || DRAWN_FROM) === DRAWN_FROM;

// The pictures a character is drawn from: its gallery's references, in order.
export const drawnFrom = <L extends Pick<GalleryLink, "role">>(links: ReadonlyArray<L> | null | undefined): L[] =>
  (links || []).filter(isDrawnFrom);
