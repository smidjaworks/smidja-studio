// What a level is filled from (board dialogs canvas 2026-12-21, B): the shared Shelf in the place of
// the inspector, opened by *prop…*, *character or NPC…* and *background layer…* (menus.tsx). It
// offers the pictures as props or as background layers, and the catalog's slots that have a sheet. A
// click adds one where the menu was opened, then in the middle of the camera; a drag puts it where it
// is let go; the shelf stays open for the next. A picture that takes another's place is chosen in a
// dialog instead (picture.tsx): that fills a field.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { EmptyState, GoTo, NoMatch } from "../../ui/empty.js";
import { TextField } from "../../ui/fields.js";
import { isRepeat, Shelf, ShelfPictures } from "../../shared/shelf.js";
import { holds } from "../../shared/shelf_drag.js";
import { isPictureItem } from "../../shared/pipeline_kind.js";
import type { EditorState } from "./editor_state.js";
import type { LevelShelfTab } from "./menus.js";
import { statusMeta } from "../../shared/catalog_status.js";
import type { Slot } from "./model.js";
import { t } from "../../lib/i18n.js";

const TABS: ReadonlyArray<readonly [LevelShelfTab, string]> = [
  ["prop", t("props")], ["character", t("characters")], ["layer", t("background layers")],
];
const EMPTY = {
  all: t("no pictures yet; render something, or add a file from disk"),
  library: t("nothing kept in assets yet; keep some renders there first"),
  renders: t("no renders held in this game yet; render something, or pick from assets"),
};

// A slot's first frame, fitted into a 40 px square.
function SlotPicture({ slot }: { slot: Slot }): JSX.Element | null {
  const draw = slot.draw;
  if (!draw) return null;
  const frame = draw.frames[0];
  const scale = 40 / Math.max(frame.w, frame.h);
  return <span style={`width:${frame.w * scale}px;height:${frame.h * scale}px;background-image:url("${draw.image}");` +
    `background-size:${(draw.sheet_w ?? 0) * scale}px ${(draw.sheet_h ?? 0) * scale}px;background-position:${-frame.x * scale}px ${-frame.y * scale}px`}></span>;
}

function SlotRow({ slot, onAdd }: { slot: Slot; onAdd: () => void }): JSX.Element {
  return (
    <button type="button" class="lv-slot" draggable onDragStart={holds({ what: "slot", id: slot.id })} onClick={(e) => { if (!isRepeat(e)) onAdd(); }}>
      <span class="lv-slot-pic"><SlotPicture slot={slot} /></span>
      <span class="lv-slot-text"><b>{slot.owner}</b><span class="hint">{slot.animation}{slot.direction ? ` · ${slot.direction}` : ""}</span></span>
      <span class={"chip" + (slot.status === "approved" ? " ok" : " warn")}>{statusMeta(slot.status).label}</span>
    </button>
  );
}

const matches = (slot: Slot, query: string): boolean => `${slot.owner} ${slot.animation} ${slot.direction || ""}`.toLowerCase().includes(query);

// The characters' and NPCs' slots that have a sheet; what is placed stays a pointer to its slot.
function ShelfSlots({ slots, onAdd }: { slots: Slot[]; onAdd: (slot: Slot) => void }): JSX.Element {
  const [search, setSearch] = useState("");
  if (!slots.length) {
    return <EmptyState inline needs title={t("needs a character with a sheet")} action={<GoTo href="#/catalog">{t("catalog")}</GoTo>}>{t("A pack or animate save of a slot's frame set gives it one, or assign a kept sheet to it in the catalog.")}</EmptyState>;
  }
  const query = search.trim().toLowerCase();
  const shown = slots.filter((slot) => matches(slot, query));
  return (
    <>
      <TextField bare type="search" ariaLabel={t("search a character or an animation")} placeholder={t("search a character or an animation")}
        value={search} onInput={(e) => setSearch(e.currentTarget.value)} />
      {shown.length
        ? <div class="stack gap-6">{shown.map((slot) => <SlotRow key={slot.id} slot={slot} onAdd={() => onAdd(slot)} />)}</div>
        : <NoMatch inline title={t("no character matches “{query}”", { query })} onClear={() => setSearch("")} />}
    </>
  );
}

export function LevelShelf({ editor }: { editor: EditorState }): JSX.Element | null {
  const { ui, edits, doc } = editor;
  const tab = ui.shelf;
  if (!tab) return null;
  const hint = tab === "layer" ? t("click to add it behind the others") : t("click to add, or drag to a place");
  return (
    <Shelf title={t("add to the level")} tabs={TABS} tab={tab} onTab={ui.setShelf} hint={hint}
      onFile={tab === "character" ? null : edits.putFile} onClose={() => ui.setShelf(null)}>
      {tab === "character"
        ? <ShelfSlots slots={doc.slots} onAdd={(slot) => edits.addSprite(slot)} />
        : <ShelfPictures keep={isPictureItem} empty={EMPTY} onUse={(item) => edits.putKept({ kind: item.from, id: item.id })} />}
    </Shelf>
  );
}
