// One thing's own menu, the ⋯ beside it (canvas 2026-10-23, 4A): the workbench's actions on it
// (make character, assign to the catalog, ...) and, always last after a line, a red "remove…".
// Every tile, card, row and viewer that can be removed offers it here and nowhere else on
// the item; what removing does is asked by the caller's RemoveDialog. Opening the picture
// in another program is OpenIn's, beside it.

import type { ComponentChildren, JSX } from "preact";
import { MenuButton } from "../ui/menus.js";
import { IconMore, IconTrash } from "../ui/icons.js";
import { indexById } from "../lib/collections.js";
import { t, tw, w } from "../lib/i18n.js";

// The menus' last row, drawn with tw().
export const REMOVE = w("remove…");


// One of the workbench's own actions on the item.
export type ItemAction = {
  id: string;
  label: ComponentChildren;
  onPick: () => void;
  icon?: ComponentChildren;
  disabled?: boolean;
  desc?: string;
  // The head it stands under with the actions that share it ("make from this picture", "keep").
  group?: string;
};

type ItemMenuProps = {
  label?: string;
  title?: string;
  items?: ReadonlyArray<ItemAction | null | undefined | false>;
  onRemove?: (() => void) | null;
};

// The menu's rows: the actions, then a line and the red remove when there is one.
function menuEntries(own: ItemAction[], hasRemove: boolean): MenuItem[] {
  const actions: MenuItem[] = own.map(({ id, label, icon, disabled, desc, group }) => ({ id, label, icon, disabled, desc, group }));
  if (!hasRemove) return actions;
  const remove: MenuItem = { id: "remove", label: tw(REMOVE), icon: <IconTrash size="md" />, danger: true };
  return [...actions, ...(own.length ? ["divider" as const] : []), remove];
}

// `items`: [{ id, label, onPick, icon? }]; `onRemove` adds the remove line. `label` names the
// button for a screen reader ("more for seed 3"). With nothing to offer there is no button.
export function ItemMenu({ label = t("more actions"), title = t("more actions"), items = [], onRemove = null }: ItemMenuProps): JSX.Element | null {
  const own = items.filter((item): item is ItemAction => !!item);
  if (own.length === 0 && !onRemove) return null;
  const byId = indexById(own);
  // A click here is about the menu, not the tile or card under it.
  const apart = (event: MouseEvent) => event.stopPropagation();
  const handlePick = (id: string) => {
    if (id === "remove") onRemove?.();
    else byId.get(id)?.onPick();
  };
  return <span class="item-menu" onClick={apart} onDblClick={apart}>
    <MenuButton icon={<IconMore size="md" />} label={label} title={title} items={menuEntries(own, !!onRemove)}
      onPick={handlePick} />
  </span>;
}
