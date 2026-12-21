// The board's shelf (shelf.tsx) as the board holds it: whether it is open, on which tab, and where
// the next thing goes. Opened from the board's menu, its first thing goes at the point the menu was
// opened at; every other goes in free space near the middle of the view, and one dragged goes where
// it is let go. It stays open until it is closed.

import { useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { readImageFile } from "../../shared/picker.js";
import { pictureSource, rememberPicture } from "../../shared/picturepicker.js";
import type { HeldThing } from "../../shared/shelf_drag.js";
import { CARD_W, cardHeight, cardsOf, createCharacter, reelOf } from "./cast.js";
import type { Cast } from "./cast.js";
import type { DocState } from "./board_doc.js";
import type { Edits } from "./board_edits.js";
import type { ViewState } from "./board_view.js";
import { pickedItem } from "./kinds.js";
import type { BoardPicture, ShelfTab } from "./kinds.js";
import type { BoardItem, Point } from "./model.js";

type ShelfOptions = { docs: DocState; edits: Edits; views: ViewState; cast: Cast };

export function useBoardShelf({ docs, edits, views, cast }: ShelfOptions) {
  const showBanner = useBanner();
  const [isOpen, setOpen] = useState(false);
  const [tab, setTab] = useState<ShelfTab>("pictures");
  const next = useRef<Point | null>(null);
  // `spot`: where it was let go; without one, the menu's point once, then free space.
  const put = (make: (at: Point) => BoardItem, spot: Point | null): void => {
    const point = spot ?? next.current;
    if (!spot) next.current = null;
    const middle = views.centreOfView();
    if (point) edits.add(make(point));
    else edits.add(make(middle), { near: middle });
  };
  const ask = (body: BodyOf<"chooseBoardPicture">, spot: Point | null): Promise<unknown> => api.board.picture(body)
    .then((answer: BoardPicture) => put((at) => pickedItem(answer, at), spot))
    .catch((error) => showBanner.error(error));
  const putKept = (thing: { kind: string; id: string }, spot: Point | null = null): void => {
    ask(pictureSource({ ...thing, name: "" }), spot).then(() => rememberPicture(thing));
  };
  // A character has one card on a board: one already there is not put on twice.
  const putCharacter = (id: string, spot: Point | null = null): void => {
    const { data, matrix } = cast;
    const character = data?.characters.find((one) => one.id === id);
    if (!data || !matrix || !character || cardsOf(docs.current().items).some((card) => card.ref === id)) return;
    put((at) => createCharacter(at, character, cardHeight(character, reelOf(data, matrix, character), CARD_W)), spot);
  };
  const putFile = (file: File): void => {
    readImageFile(file).then((read) => ask({ upload: { name: read.name, data: read.data } }, null)).catch((error) => showBanner.error(error));
  };
  const drop = (thing: HeldThing, spot: Point): void => {
    if (thing.what === "character") putCharacter(thing.id, spot);
    else if (thing.kind) putKept({ kind: thing.kind, id: thing.id }, spot);
  };
  // `at` null: free space; `on` null: the tab last open.
  const open = (on: ShelfTab | null, at: Point | null): void => {
    next.current = at;
    if (on) setTab(on);
    setOpen(true);
  };
  return { isOpen, tab, setTab, open, close: () => setOpen(false), putKept, putCharacter, putFile, drop };
}

export type BoardShelfState = ReturnType<typeof useBoardShelf>;
