// What a picture's moves do (picture_moves.tsx): the session make moves works on
// (stages/build/use_moves.ts), kept for the picture while the app is open; a clip asked for, waiting
// in its move's row; the clip a move uses; a move of one's own, which is a new animation type of
// the game. A character's moves tab (stages/catalog/moves_tab.tsx) works on its portrait the same
// way, in a session of the character's own: its owed moves ticked, the sheet's moves its own.

import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { useJobs, useProgress } from "../../state/progress.js";
import { holdSession } from "../../state/dialog_sessions.js";
import { useAction } from "../../ui/action.js";
import { clipBody, heldPicture, useAsk } from "../build/moves_ask.js";
import type { Ask } from "../build/moves_ask.js";
import { motionOf } from "../build/moves_model.js";
import type { AnimType, FrameSet, LoopRange, MoveRow, MovesCharacter } from "../build/moves_model.js";
import { useMoves } from "../build/use_moves.js";
import type { Moves } from "../build/use_moves.js";
import { pictureSource } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import { forgetAsk, noteAsk } from "./beside.js";
import { placesOf } from "./picture_moves_model.js";
import type { PictureHost, PicturePage } from "./use_picture_page.js";

// The sessions of the pages, apart from make moves' own dialogs on the same picture.
const PAGE_MOVES = "picture_moves";
const CHARACTER_MOVES = "character_moves";

type Opens = (result: FrameSet, stage: string) => void;

// Whose moves they are: a picture's alone, or a character's (made from its portrait), and the
// address the jobs bar leads back to.
export type MovesOwner = { character: MovesCharacter; back: string } | null;

const pictureBack = (item: Entry): string => `#/assets?state=all&item=${encodeURIComponent(item.id)}&view=moves`;

export function usePictureMoves(host: PictureHost, page: PicturePage, onOpen: Opens | null, owner: MovesOwner = null) {
  const { item, data } = page;
  const source = pictureSource(item, host.isHere(item));
  const character = owner?.character ?? null;
  // A new portrait is a new session: the clips chosen were made from the old one.
  const id = character ? holdSession(CHARACTER_MOVES, `${character.id}:${source.key}`, {}) : holdSession(PAGE_MOVES, source.key, {});
  const back = owner?.back ?? pictureBack(item);
  const moves = useMoves({ source, character, id, onOpen, onClose: () => {}, onReopen: () => { location.hash = back; } });
  const ask = useAsk(moves);
  const coming = page.coming.filter((one) => one.move);
  const places = data && moves.session.rows ? placesOf(moves.types, { rowOf: ask.row, session: moves.session, page: data, coming, isHere: host.isHere }) : null;
  // The moves the game still needs of the character, marked in their rows.
  const needs = new Set(character?.owed ?? []);
  return { moves, ask, places, needs, acts: useMoveActs(host, item, moves, ask) };
}

export type PictureMoves = ReturnType<typeof usePictureMoves>;
export type MoveActs = ReturnType<typeof useMoveActs>;

function useMoveActs(host: PictureHost, item: Entry, moves: Moves, ask: Ask) {
  const track = useProgress();
  const { cancel } = useJobs();
  const action = useAction();
  const { seeds } = moves.knobs;
  // Each move's clips are an edit of their own, waiting in its row.
  const render = (types: ReadonlyArray<AnimType>) => action.run(async () => {
    const image = await heldPicture(moves.source);
    for (const type of types) {
      let onLine = "";
      track(t("{name} · {move} clip", { name: moves.source.name, move: type.name }), null, {
        render: { kind: "edit", body: clipBody(moves, ask, type, image) }, stage: "assets",
        onId: (id) => { onLine = id; noteAsk({ id, sources: [item.id], total: seeds, move: type.name }); },
      }).catch((error) => { forgetAsk(onLine); if (!(error as { cancelled?: boolean }).cancelled) host.fail(error); });
    }
  });
  const choose = (type: AnimType, clip: string) =>
    moves.update((now) => ({ picks: { ...now.picks, [type.id]: clip }, ranges: { ...now.ranges, [type.id]: null } }));
  const setRange = (type: AnimType, range: LoopRange | null) => moves.update((now) => ({ ranges: { ...now.ranges, [type.id]: range } }));
  // A move listed: its row may be new (an animation type added since the session began).
  const listMove = (type: AnimType) => moves.update((now) => {
    const fresh: MoveRow = { on: true, length: 2, text: motionOf(type.name, now.faces) };
    return { rows: { ...now.rows, [type.id]: { ...fresh, ...(now.rows || {})[type.id], on: true } } };
  });
  const addOwn = async (name: string): Promise<AnimType> => {
    const made = await api.catalog.animTypes.save({ name, category: "movement", loops: false });
    await moves.readCatalog();
    listMove(made);
    return made;
  };
  return { render, choose, setRange, addOwn, list: listMove, leave: (type: AnimType) => ask.setRow(type.id, { on: false }),
    stop: (id: string) => cancel(id), seeds, isBusy: action.busy };
}
