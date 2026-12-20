// "sets on this sheet", at the top of the sheet page's settings card: the open set's row and each
// set (or picture) joining it, tinted as its frames are on the preview, dragged into the order the
// sheet packs them in; each joining row names the animation it brings and comes off with ×. "+ add"
// offers the other frame sets and "a picture…"; a picture file dropped on the list joins as one.

import type { JSX } from "preact";
import { IconX } from "../../../ui/icons.js";
import { IconButton } from "../../../ui/icon_button.js";
import { MenuButton } from "../../../ui/menus.js";
import { ReorderList } from "../../../ui/reorder.js";
import { TextField } from "../../../ui/fields.js";
import * as api from "../api.js";
import { SheetPictureDialog } from "./pack_picture.js";
import { A_PICTURE, rowName, tint } from "./pack_model.js";
import type { JoinedRow } from "./pack_model.js";
import { OWN } from "./pack_sets.js";
import type { SetRow, useSheetSets } from "./pack_sets.js";
import { t, tn } from "../../../lib/i18n.js";

type Sets = ReturnType<typeof useSheetSets>;
type Value = { currentTarget: { value: string } };

type SetsCardProps = {
  sets: Sets;
  // The open set's folder name, and how many frames it has.
  name: string;
  own: number;
  // The frames on the sheet, all sets'.
  count: number;
  exporting: boolean;
};

export function SetsCard({ sets, name, own, count, exporting }: SetsCardProps): JSX.Element {
  const { joined } = sets;
  const addItems: MenuItem[] = [
    ...sets.available.map((o) => ({ id: o.name, label: o.name, desc: tn(o.count, "{n} frame", "{n} frames") })),
    ...(sets.available.length ? ["divider" as const] : []),
    { id: A_PICTURE, label: t("a picture…"), desc: t("one image from the renders, assets or disk; or drop it on this list") },
  ];
  return (
    <>
      <div class="card-label" id="pack-sets">{t("sets on this sheet")}</div>
      <div class={"pack-sets-drop" + (sets.dropOver ? " over" : "")} {...sets.drop}>
        <ReorderList className="pack-sets" label={t("sets on this sheet")} items={sets.rows}
          keyOf={(row: SetRow) => (row === OWN ? "+own" : (row as JoinedRow).set)}
          onMove={sets.move} renderItem={(row: SetRow, at: number) => (row === OWN
            ? <OwnSetRow at={at} name={name} count={own} joining={joined.length > 0} animation={sets.own}
                onAnimation={(value) => sets.change(joined, value)} />
            : <JoinedSetRow at={at} row={row as JoinedRow} onTakeOff={sets.takeOff}
                onAnimation={(value) => sets.change(joined.map((r) => (r.set === (row as JoinedRow).set ? { ...r, animation: value } : r)))} />)} />
        {sets.dropOver && <p class="hint pack-drop-hint">{t("drop to add it as one picture: one cell, an animation of one frame")}</p>}
      </div>
      <div class="pack-sets-foot">
        <MenuButton label={t("+ add")} caret
          title={t("another frame set's frames after these, or one picture, each with an animation of its own: a character's idle, run and attack on one sheet")}
          items={addItems} onPick={sets.add} />
        {joined.length > 0 && <span class="hint">{exporting ? t("{n} frames · one sheet, one set of engine files", { n: count })
          : t("{n} frames · one sheet, one atlas", { n: count })}</span>}
      </div>
      {sets.pickingPicture && <SheetPictureDialog onClose={() => sets.setPickingPicture(false)}
        onKept={(kept: { picture: string }) => { sets.setPickingPicture(false); sets.addPicture(kept); }} />}
    </>
  );
}

type OwnSetRowProps = {
  at: number;
  name: string;
  count: number;
  // Other sets join it: it names the animation it brings then.
  joining: boolean;
  animation: string;
  onAnimation: (name: string) => void;
};

function OwnSetRow({ at, name, count, joining, animation, onAnimation }: OwnSetRowProps): JSX.Element {
  return (
    <div class="pack-set" style={tint(at)}>
      <span class="pack-set-tint"></span>
      <span class="pack-set-name" title={name}>{name}</span>
      <span class="pack-set-count">{count}</span>
      {joining && <>
        <TextField bare label={t("animation {name} brings", { name })} className="select text pack-set-anim"
          value={animation} placeholder={name} maxLength={64}
          onInput={(e: Value) => onAnimation(e.currentTarget.value)} />
        <span class="pack-set-gap" aria-hidden="true"></span>
      </>}
    </div>
  );
}

type JoinedSetRowProps = { at: number; row: JoinedRow; onAnimation: (name: string) => void; onTakeOff: (set: string) => void };

function JoinedSetRow({ at, row, onAnimation, onTakeOff }: JoinedSetRowProps): JSX.Element {
  const shown = row.picture ? `${row.picture}.png` : row.set;
  return (
    <div class="pack-set" style={tint(at)}>
      {row.picture
        ? <img class="pack-set-pic" src={api.pack.pictureUrl(row.picture)} alt="" />
        : <span class="pack-set-tint"></span>}
      <span class="pack-set-name" title={shown}>{shown}</span>
      {row.picture && <span class="pack-set-kind">{t("a picture")}</span>}
      <span class="pack-set-count">{row.count}</span>
      <TextField bare label={t("animation {name} brings", { name: rowName(row) })} className="select text pack-set-anim"
        value={row.animation} placeholder={rowName(row)} maxLength={64}
        onInput={(e: Value) => onAnimation(e.currentTarget.value)} />
      <IconButton icon={IconX} size="sm" label={t("take {name} off the sheet", { name: rowName(row) })} hint={t("take it off the sheet")}
        onClick={() => onTakeOff(row.set)} />
    </div>
  );
}
