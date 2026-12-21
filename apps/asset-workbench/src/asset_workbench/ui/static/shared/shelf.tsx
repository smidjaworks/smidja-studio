// The shelf (board dialogs canvas 2026-12-21, B): what is kept, beside a canvas it is placed on (the
// board, a level). A canvas is filled from a shelf, a field from a dialog (PickerDialog): the canvas
// stays in view, a click adds and the shelf stays open for the next one, and a drag puts a thing in
// its place (shelf_drag.ts). It is a docked Drawer: a column of its page, closed by its ×.
//
//   <Shelf title tabs tab onTab hint onFile onClose>…the open tab…</Shelf>
//   <ShelfPictures keep empty isHere onUse />   // the shared picker in the shelf's narrow shape
//
//   tabs       [id, label] of what it offers; one alone draws no tabs
//   hint       the foot's words: what a click and a drag do
//   onFile     a picture from disk (the foot's "from disk…"); without it there is no button

import type { ComponentChildren, JSX } from "preact";
import { Drawer } from "../ui/drawer.js";
import { Tabs, tabPanel, usePanelId } from "../ui/tabs.js";
import { FromDisk } from "./picker_parts.js";
import { PickerBody } from "./picker.js";
import type { PickerItem } from "./picker.js";
import { holds } from "./shelf_drag.js";
import { t } from "../lib/i18n.js";

type ShelfProps<Id extends string> = {
  title: string;
  tabs: ReadonlyArray<readonly [Id, string]>;
  tab: Id;
  onTab: (id: Id) => void;
  hint: string;
  onFile?: ((file: File) => void) | null;
  onClose: () => void;
  children?: ComponentChildren;
};

// Enter and space on a tile are the tile's: the canvas's keys (open, pan) are not to hear them.
const keepPress = (event: KeyboardEvent): void => { if (event.key === "Enter" || event.key === " ") event.stopPropagation(); };

export function Shelf<Id extends string>({ title, tabs, tab, onTab, hint, onFile = null, onClose, children }: ShelfProps<Id>): JSX.Element {
  const panel = usePanelId();
  const hasTabs = tabs.length > 1;
  const foot = <><span class="hint grow">{hint}</span>{onFile && <FromDisk multi onTake={onFile} />}</>;
  return (
    <Drawer docked className="shelf" title={title} foot={foot} onClose={onClose}>
      {hasTabs && <Tabs label={t("what to add")} tabs={tabs} value={tab} onChange={(id) => onTab(id as Id)} panel={panel} />}
      <div class="shelf-panel" key={tab} onKeyDown={keepPress} {...(hasTabs ? tabPanel(panel, tab) : {})}>{children}</div>
    </Drawer>
  );
}

// A click that is the second of a double-click adds nothing more.
export const isRepeat = (event: MouseEvent): boolean => event.detail > 1;

type ShelfPicturesProps = {
  places?: ReadonlyArray<string>;
  keep: (item: PickerItem) => boolean;
  empty: Record<string, string>;
  isHere?: (item: PickerItem) => boolean;
  onUse: (item: PickerItem) => void;
};

const EVERY_PLACE = ["all", "library", "renders"];

// The pictures of a shelf: the assets and the renders in one list, or one of them; `isHere` marks
// one the canvas already holds.
export function ShelfPictures({ places = EVERY_PLACE, keep, empty, isHere, onUse }: ShelfPicturesProps): JSX.Element {
  return (
    <PickerBody shelf inline detail={false} place="picker.shelf" places={places} keep={keep} empty={empty}
      noteOf={(item) => (isHere?.(item) ? t("on this board") : null)}
      onClick={(item, event) => { if (!isRepeat(event)) onUse(item); }}
      onHold={(item) => holds({ what: "picture", kind: item.from, id: item.id })} />
  );
}
