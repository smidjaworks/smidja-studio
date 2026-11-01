"use strict";

// One thing's own menu, the ⋯ beside it (canvas 2026-10-23, 4A): the workbench's actions on it
// (make character, assign to the catalog, ...) and, always last after a line, a red "remove…".
// Every tile, card, row and viewer that can be removed offers it here and nowhere else on
// the item; what removing does is asked by the caller's RemoveDialog. Opening the picture
// in another program is OpenIn's, beside it.

import { html } from "../lib/html.js";
import { MenuButton } from "../ui/menus.js";
import { IconMore, IconTrash } from "../ui/icons.js";
import { indexById } from "../lib/collections.js";

export const REMOVE = "remove…";

// `items`: [{ id, label, onPick, icon? }]; `onRemove` adds the remove line. `label` names the
// button for a screen reader ("more for seed 3"). With nothing to offer there is no button.
export function ItemMenu({ label = "more actions", title = "more actions", items = [], onRemove = null }) {
  const own = items.filter(Boolean);
  if (own.length === 0 && !onRemove) return null;
  const byId = indexById(own);
  const entries = [
    ...own.map(({ id, label: text, icon, disabled, desc }) => ({ id, label: text, icon, disabled, desc })),
    ...(onRemove ? [...(own.length ? ["divider"] : []), { id: "remove", label: REMOVE, icon: html`<${IconTrash} size="md" />`, danger: true }] : []),
  ];
  // A click here is about the menu, not the tile or card under it.
  const apart = (event) => event.stopPropagation();
  return html`<span class="item-menu" onClick=${apart} onDblClick=${apart}>
    <${MenuButton} icon=${html`<${IconMore} size="md" />`} label=${label} title=${title} items=${entries}
      onPick=${(id) => (id === "remove" ? onRemove() : byId.get(id).onPick())} />
  </span>`;
}
