// "assign a sheet…" on a character's slot, where who, which anim type and which direction are the
// button pressed (dialogs canvas 2026-12-17): a menu under it of the animations on the newest sheets,
// and a pick assigns. One called like the anim type comes first and the one assigned now is ticked.
// *all sheets…* is the dialog (assign_dialog.tsx), for an older sheet or one to look at first; it
// also opens by itself when there is nothing to list.

import type { JSX } from "preact";
import { useEffect } from "../vendor/hooks.module.js";
import { ContextMenu } from "../ui/menus.js";
import { OptionThumb } from "../ui/anchored_list.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { folderName } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import type { Point } from "../lib/pointer.js";
import { fpsOf, slotsOf } from "./assign_model.js";
import type { SheetAnimation, Slot } from "./assign_model.js";

export type { Point };
// A slot to fill: whose, which anim type and directions, and where its button was pressed.
export type SlotAsk = { character: { id: string; name: string }; animTypeId: string; directions: string[]; at: Point };

// Under the button an event is from, where its menu opens.
export function underButton(event: { currentTarget: HTMLElement }): Point {
  const box = event.currentTarget.getBoundingClientRect();
  return { x: Math.round(box.left), y: Math.round(box.bottom) + 4 };
}

// *assign a sheet…* on an empty slot: its menu opens under it.
export function AssignButton({ onAssign }: { onAssign: (at: Point) => void }): JSX.Element {
  return <button type="button" class="btn tonal small" aria-haspopup="menu" onClick={(event) => onAssign(underButton(event))}>{t("assign a sheet…")}</button>;
}

// The newest sheets looked into, and the most animations listed.
const SHEETS = 8;
const ROWS = 10;

type Sheet = Answer<"listLibrary">["entries"][number];
type Row = { id: string; sheet: Sheet; animation: SheetAnimation; isCurrent: boolean };
type Choices = { rows: Row[]; typeName: string };

async function readChoices({ character, animTypeId, directions }: SlotAsk): Promise<Choices> {
  const [catalog, sheets] = await Promise.all([api.catalog.read(), api.library.search("kind:sheet", { sort: "newest", limit: SHEETS })]);
  const named = await Promise.all(sheets.entries.map((sheet) =>
    api.catalog.animations.ofSheet(sheet.id).then((answer) => answer.animations).catch(() => [])));
  const slots = slotsOf(catalog, animTypeId, { character_id: character.id }).filter((slot) => directions.includes(slot.direction));
  const isCurrent = (sheet: Sheet, animation: SheetAnimation) =>
    slots.some((slot: Slot) => slot.sheet_ref === sheet.id && slot.anim_name === animation.name);
  const typeName = catalog.anim_types.find((one) => one.id === animTypeId)?.name ?? "";
  const rows = sheets.entries.flatMap((sheet, at) => named[at].map((animation) =>
    ({ id: `${sheet.id}:${animation.name}`, sheet, animation, isCurrent: isCurrent(sheet, animation) })));
  const likeType = (row: Row) => (row.animation.name.toLowerCase() === typeName.toLowerCase() ? 0 : 1);
  return { typeName, rows: rows.sort((a, b) => likeType(a) - likeType(b)).slice(0, ROWS) };
}

const itemOf = ({ id, sheet, animation, isCurrent }: Row): MenuItem => ({
  id, label: animation.name, group: t("animations in this game"), on: isCurrent, icon: <OptionThumb src={api.library.thumbUrl(sheet.id, 64)} />,
  desc: [folderName(sheet.file), tn(animation.count, "{n} frame", "{n} frames"), `${fpsOf(animation)} fps`].join(" · "),
});

type AssignMenuProps = {
  ask: SlotAsk;
  onAssign: (assigned: Promise<unknown>, said: string) => void;
  onAll: () => void;
  onClose: () => void;
};

export function AssignMenu({ ask, onAssign, onAll, onClose }: AssignMenuProps): JSX.Element | null {
  const { answer, error } = useAnswer<Choices>(() => readChoices(ask), []);
  const rows = answer?.rows ?? [];
  const hasNone = !!error || (!!answer && rows.length === 0);
  useEffect(() => { if (hasNone) onAll(); }, [hasNone]);
  if (rows.length === 0) return null;
  // Choosing is the yes: the slot's own button was pressed, so what it pointed at gives way.
  const assign = ({ sheet, animation }: Row) => onAssign(api.catalog.animations.assign({
    entry_id: sheet.id, character_id: ask.character.id, anim_type_id: ask.animTypeId, directions: ask.directions,
    use: "sheet", animation: animation.name, replace: true,
  }), t("{animation} is {name}'s {type} now", { animation: animation.name, name: ask.character.name, type: answer?.typeName }));
  const pick = (id: string) => {
    const row = rows.find((one) => one.id === id);
    if (row) assign(row);
    else if (id === "new") location.hash = "#/projects/sheet";
    else onAll();
  };
  const items: MenuItem[] = [...rows.map(itemOf), "divider",
    { id: "new", label: t("make a sheet from a frame set…") }, { id: "all", label: t("all sheets…") }];
  return <ContextMenu at={ask.at} label={t("assign an animation")} items={items} onPick={pick} onClose={onClose} />;
}
