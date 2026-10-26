// @ts-check
"use strict";

// A rail of places drawn from a list of items, the shape nav.json declares: one button each, an
// icon over its label, the current one lit. An item's `group` is a class on its button and the
// last of a run of one group also gets `<group>-last` ("foot" sits at the rail's foot, apart from
// the rest); an item's `heading` names the run it starts, drawn above it (a hidden item hands
// its heading to the next one shown); `badges` puts a count on an item by id, `hidden` leaves ids
// out. What an item opens is the caller's: `onPick(id)`. The items' paths are the router's (lib/route.js).
//
// An item's icon is named, not imported: "sparkles" is ui/icons.js's IconSparkles, "arrow-left"
// its IconArrowLeft (tests/ui/test_nav.py fails on a name icons.js does not have).

import { html } from "../lib/html.js";
import * as icons from "./icons.js";
import { t, tw } from "../lib/i18n.js";

/**
 * @typedef {{
 *   id: string,
 *   label: string,
 *   icon: string,
 *   path: string,
 *   title?: string,
 *   group?: string,
 *   heading?: string,
 *   half?: "make" | "build",
 *   aliases?: string[],
 * }} NavItem
 */

/** @param {string} name kebab-case, as nav.json names it */
export function iconOf(name) {
  const pascal = String(name || "").split("-").map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join("");
  return /** @type {Record<string, any>} */ (icons)["Icon" + pascal] || null;
}

// items     the rail's items, in order
// current   the lit item's id (null lights none)
// label     the nav's accessible name
/**
 * @param {{
 *   items: NavItem[],
 *   current: string | null,
 *   onPick: (id: string) => void,
 *   badges?: Record<string, { count: number, title: string }>,
 *   hidden?: string[],
 *   label?: string,
 * }} props
 */
export function NavRail({ items, current, onPick, badges = {}, hidden = [], label = t("places") }) {
  /** @type {NavItem[]} */
  const shown = [];
  /** @type {string | undefined} */
  let carried;
  for (const item of items) {
    if (hidden.includes(item.id)) carried = item.heading ?? carried;
    else {
      shown.push({ ...item, heading: item.heading ?? carried });
      carried = undefined;
    }
  }
  return html`<nav class="places" aria-label=${label}>
    ${shown.map(({ id, label, icon, title = "", group, heading }, i) => {
      const Icon = iconOf(icon);
      const badge = badges[id];
      const last = group && shown[i + 1]?.group !== group;
      return [heading && html`<div class="place-head" key=${"head-" + id}><span>${tw(heading)}</span></div>`,
        html`<button type="button" key=${id}
        class=${"place place-" + id + (group ? " " + group : "") + (last ? ` ${group}-last` : "") + (current === id ? " on" : "")}
        aria-current=${current === id ? "page" : undefined}
        title=${badge ? `${tw(title)} · ${badge.title}` : tw(title)} onClick=${() => onPick(id)}>
        ${Icon && html`<${Icon} size=${20} />`}<span class="place-label">${tw(label)}</span>
        ${badge && html`<span class="place-badge mono">${badge.count > 9 ? "9+" : badge.count}</span>`}
      </button>`];
    })}
  </nav>`;
}
