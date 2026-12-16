// What a picture's moves work out apart from drawing (picture_moves.tsx): which moves are listed,
// the clips of each, the one it goes on the sheet with, and what is still to be made. A move is one
// of the game's animation types; its words and its length are make moves' own
// (stages/build/moves_model.ts), so the page and the dialog ask the same.

import type { AnimType, AskedMove, MoveRow, MovesSession } from "../build/moves_model.js";
import type { Entry } from "./assets_model.js";
import type { Coming } from "./beside.js";
import type { PicturePageData } from "./picture_sides_model.js";

// A pick that says a move stays off the sheet, though it has clips: the clip shown, so marked.
const OFF = "off:";
export const offSheet = (clip: string): string => OFF + clip;
const pickedClip = (pick: string): string => (pick.startsWith(OFF) ? pick.slice(OFF.length) : pick);

// One move: its clips, the one shown (the one chosen, else the newest), whether that one goes on
// the sheet (only a render of this project can), and what is on its way to it.
export type MovePlace = { type: AnimType; row: MoveRow; takes: Entry[]; shown: Entry | null; canBuild: boolean; isPicked: boolean; coming: Coming[] };

// A clip as the build half takes it: its render in this project.
export const clipOf = (take: Entry): string => take.render_id || "";

type PlacesFrom = { rowOf: (id: string) => MoveRow; session: MovesSession; page: PicturePageData; coming: ReadonlyArray<Coming>; isHere: (take: Entry) => boolean };

function placeOf(type: AnimType, { rowOf, session, page, isHere, ...from }: PlacesFrom): MovePlace {
  const coming = from.coming.filter((one) => one.move === type.name);
  const takes = page.moves[type.name] ?? [];
  const pick = session.picks[type.id] || "";
  const chosen = takes.find((take) => !!pick && clipOf(take) === pickedClip(pick)) ?? null;
  const shown = chosen ?? takes[takes.length - 1] ?? null;
  // Nobody has chosen: the newest goes on the sheet, once nothing more is coming.
  const canBuild = !!shown && isHere(shown) && !!clipOf(shown);
  const isPicked = canBuild && !pick.startsWith(OFF) && (!!chosen || !coming.length);
  return { type, row: rowOf(type.id), takes, shown, canBuild, isPicked, coming };
}

/** The moves listed, in the game's order: those chosen, and any with a clip. */
export function placesOf(types: ReadonlyArray<AnimType>, from: PlacesFrom): MovePlace[] {
  return types.map((type) => placeOf(type, from))
    .filter(({ row, takes, coming: waiting }) => row.on || takes.length > 0 || waiting.length > 0);
}

export const isMissing = ({ takes, coming }: MovePlace): boolean => !takes.length && !coming.length;

// How many moves there is a clip of.
export const countMoves = (page: PicturePageData): number => Object.keys(page.moves).length;

/** The session as the sheet's step reads it: the picked moves, each with its clip (it looks at no other's). */
export function sheetOf(places: ReadonlyArray<MovePlace>, sentOf: (id: string) => string, picks: MovesSession["picks"]): Pick<MovesSession, "asked" | "picks"> {
  const picked = places.filter((place) => place.isPicked);
  const asked: AskedMove[] = picked.map(({ type }) => ({ id: type.id, name: type.name, loops: !!type.loops, instruction: sentOf(type.id) }));
  return { asked, picks: { ...picks, ...Object.fromEntries(picked.map(({ type, shown }) => [type.id, shown ? clipOf(shown) : ""])) } };
}
