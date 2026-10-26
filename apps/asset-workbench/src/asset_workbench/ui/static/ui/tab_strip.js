"use strict";

// A place's own tabs (generate's run tabs, the board's boards), on one strip under the project
// tabs: each tab its name, a word after it and a count, the active one underlined in its colour
// (`--kind`), × to close it when there is more than one, then "+ new … ▾" and what the place
// puts at the strip's end. What a tab is and what its menu does stay with the place.

import { html } from "../lib/html.js";
import { MenuButton } from "./components.js";
import { IconChevronDown, IconPlus, IconX } from "./icons.js";
import { t } from "../lib/i18n.js";

// A tab: { id, name, sub?, count?, countTitle?, kind?, lead?, tail?, title?, closeLabel? }.
// kind   a class suffix (`k-image`) that sets the underline's colour
// lead   what goes before the name (generate's pipeline icon or render ring)
// tail   what goes in the count's place (generate's done / total)
// onClose(id) when given, and when there are two tabs or more, puts × on each; onMenu(id, at)
// is the tab's right-click, onRename(id) its double-click.
export function TabStrip({ label, className = "", tabs, active, onOpen, onClose = null, closeTitle = "close this tab",
  onMenu = null, onRename = null, newLabel, newTitle, newItems, onNew, end = null }) {
  return html`<div class=${"run-tabs" + (className ? " " + className : "")} aria-label=${label}>
    ${tabs.map((tab) => {
      const on = tab.id === active;
      return html`<span key=${tab.id} class=${"run-tab" + (on ? " on" : "") + (tab.kind ? " " + tab.kind : "")} title=${tab.title}>
        <button type="button" class="rt-open" aria-pressed=${on} onClick=${() => !on && onOpen(tab.id)}
          onDblClick=${onRename && (() => onRename(tab.id))}
          onContextMenu=${onMenu && ((e) => { e.preventDefault(); onMenu(tab.id, { x: e.clientX, y: e.clientY }); })}>
          ${tab.lead}
          <b class="rt-name">${tab.name}</b>
          ${tab.sub && html`<span class="rt-task">· ${tab.sub}</span>`}
          ${tab.tail || (tab.count != null && html`<span class="rt-count" title=${tab.countTitle}>${tab.count}</span>`)}
        </button>
        ${onClose && tabs.length > 1 && html`<button type="button" class="close" title=${closeTitle}
          aria-label=${tab.closeLabel || t("close {name}", { name: tab.name })} onClick=${() => onClose(tab.id)}><${IconX} size="sm" /></button>`}
      </span>`;
    })}
    <${MenuButton} className="run-tab-new" title=${newTitle}
      label=${html`<${IconPlus} size="sm" /> ${newLabel} <${IconChevronDown} size="sm" />`}
      items=${newItems} onPick=${onNew} />
    <span class="grow"></span>
    ${end}
  </div>`;
}
