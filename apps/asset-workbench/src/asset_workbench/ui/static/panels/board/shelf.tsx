// What is kept, beside the board (board dialogs canvas 2026-12-21, B): the dock's *add…* opens the
// shared Shelf with the pictures, the animations and sheets, the sounds and the catalog's
// characters. A click adds one near the middle of the view, a drag puts it where it is let go
// (board_parts.tsx, dropOn), and the shelf stays open (use_board_shelf.ts).

import type { JSX } from "preact";
import { Shelf, ShelfPictures } from "../../shared/shelf.js";
import { ShelfSounds } from "../../shared/shelf_sounds.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import type { PickerItem } from "../../shared/picker.js";
import { t } from "../../lib/i18n.js";
import type { BoardDoc } from "./model.js";
import { cardsOf } from "./cast.js";
import type { BoardState } from "./board_state.js";
import { CastShelf } from "./character_pick.js";
import type { ShelfTab } from "./kinds.js";

const TABS: ReadonlyArray<readonly [ShelfTab, string]> = [
  ["pictures", t("pictures")], ["animations", t("animations")], ["sounds", t("sounds")], ["characters", t("characters")],
];

const EMPTY_PICTURES = {
  all: t("no pictures yet; render something, or drop a file on the board"),
  library: t("nothing kept in assets yet; keep some renders there first"),
  renders: t("no renders held in this game yet; render something, or pick from assets"),
};
const EMPTY_ANIMATIONS = { library: t("no animations or sheets kept in assets yet; a sheet saved to the assets is one") };

const plays = (item: PickerItem): boolean => item.kind === "animation" || item.kind === "sheet";
const isStill = (item: PickerItem): boolean => isPicture(item) && !plays(item);
const isPlaying = (item: PickerItem): boolean => isPicture(item) && plays(item);

// The assets this board's pictures and sounds point at.
const keptOn = (doc: BoardDoc): Set<string> => new Set(doc.items.flatMap((item) =>
  ((item.kind === "picture" || item.kind === "sound") && item.source.kind === "library" ? [item.source.ref] : [])));

function ShelfTabBody({ board, doc }: { board: BoardState; doc: BoardDoc }): JSX.Element {
  const { shelf, cast } = board;
  const here = keptOn(doc);
  const isHere = (item: PickerItem): boolean => item.from === "library" && here.has(item.id);
  const add = (item: PickerItem): void => shelf.putKept({ kind: item.from, id: item.id });
  if (shelf.tab === "characters") return <CastShelf cast={cast} there={new Set(cardsOf(doc.items).map((card) => card.ref))} onPut={shelf.putCharacter} />;
  if (shelf.tab === "sounds") return <ShelfSounds isHere={(id) => here.has(id)} onAdd={add} />;
  return shelf.tab === "animations"
    ? <ShelfPictures places={["library"]} keep={isPlaying} empty={EMPTY_ANIMATIONS} isHere={isHere} onUse={add} />
    : <ShelfPictures keep={isStill} empty={EMPTY_PICTURES} isHere={isHere} onUse={add} />;
}

export function BoardShelf({ board, doc }: { board: BoardState; doc: BoardDoc }): JSX.Element | null {
  const { shelf } = board;
  if (!shelf.isOpen) return null;
  return (
    <Shelf title={t("add to the board")} tabs={TABS} tab={shelf.tab} onTab={shelf.setTab} hint={t("click to add, or drag to a place")}
      onFile={shelf.tab === "pictures" ? shelf.putFile : null} onClose={shelf.close}>
      <ShelfTabBody board={board} doc={doc} />
    </Shelf>
  );
}
