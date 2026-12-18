// On a row of the layers strip (canvas 2026-10-25, D): make, rename and lay out layers, then clear or
// delete one. A builder as menus.tsx's are: what the menu is about and `acts`, ContextMenu's props.

import { keyOf } from "../../../lib/keymap.js";
import { tidyMenu } from "../../../ui/menus.js";
import type { EditMenu, RunItem } from "./menus.js";
import type { LayerKindName, Slot } from "./model/types.js";
import { t, tn } from "../../../lib/i18n.js";

export type LayerMenuActs = {
  add: (kind: LayerKindName) => void;
  duplicate: (id: string) => void;
  rename: (id: string) => void;
  mergeDown: (id: string) => void;
  solo: (id: string) => void;
  toggle: (id: string) => void;
  clearHere: (id: string) => void;
  clearChecked: (id: string) => void;
  remove: (id: string) => void;
};

// `slot` is the layout's entry; `checked` how many other frames are checked.
type LayerMenuAbout = { slot: Slot; solo: boolean; canMerge: boolean; canRemove: boolean; checked: number; busy: boolean };

export function layerMenu({ slot, solo, canMerge, canRemove, checked, busy }: LayerMenuAbout, acts: LayerMenuActs): EditMenu {
  return {
    label: t("{name} menu", { name: slot.name }),
    head: <><span>{slot.name}</span><span>{slot.kind === "mask" ? t("mask") : t("pixels")}</span></>,
    items: tidyMenu<RunItem>([
      { id: "new", label: t("new paint layer above"), key: keyOf("edit", "newLayer"), run: () => acts.add("pixels") },
      { id: "new-mask", label: t("new mask above"), run: () => acts.add("mask") },
      { id: "duplicate", label: t("duplicate"), key: keyOf("edit", "duplicateLayer"), disabled: busy, run: () => acts.duplicate(slot.id) },
      { id: "rename", label: t("rename…"), key: keyOf("edit", "renameLayer"), run: () => acts.rename(slot.id) },
      "divider",
      { id: "merge", label: t("merge down"), key: keyOf("edit", "mergeDown"), disabled: !canMerge || busy, run: () => acts.mergeDown(slot.id) },
      { id: "solo", label: solo ? t("show all layers") : t("show only this"), desc: t("alt+click the eye"), run: () => acts.solo(slot.id) },
      { id: "visible", label: slot.visible ? t("hide") : t("show"), key: keyOf("edit", "toggleLayer"), run: () => acts.toggle(slot.id) },
      "divider",
      { id: "clear", label: t("clear on this frame"), run: () => acts.clearHere(slot.id) },
      checked > 0 && { id: "clear-checked", label: tn(checked, "clear on the {n} checked frame", "clear on the {n} checked frames"), run: () => acts.clearChecked(slot.id) },
      { id: "delete", label: t("remove layer"), danger: true, disabled: !canRemove, run: () => acts.remove(slot.id) },
    ]),
  };
}
