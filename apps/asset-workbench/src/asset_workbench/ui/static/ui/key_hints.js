// @ts-check
"use strict";

import { html } from "../lib/html.js";
import { hintsFor, useKeymapVersion } from "../lib/keymap.js";
import { useKnob } from "../lib/knobs.js";
import { t } from "../lib/i18n.js";

// The bar of keyboard shortcuts pinned under a grid or a view. `scope` draws the keymap's actions
// of that scope as they are bound now (lib/keymap.js; `only` picks and orders them by id);
// `lead` and `keys` are [[key, what]] drawn before and after them (a gesture: "dbl-click", "drag").
// `className` adds to `.key-hints` (the compare view un-pins it). `dock` (a selection bar) floats
// just above the bar, out of the flow, so showing it moves no tile.
/**
 * @param {{
 *   keys?: ReadonlyArray<[Children, Children]>,
 *   scope?: string | null,
 *   only?: ReadonlyArray<string> | null,
 *   lead?: ReadonlyArray<[Children, Children]>,
 *   className?: string,
 *   dock?: Children,
 * }} props
 */
export function KeyHints({ keys = [], scope = null, only = null, lead = [], className = "", dock }) {
  useKeymapVersion();
  // Settings › behaviour can turn the hints off; the bar then only carries its dock.
  const shown = useKnob("shell", "hints", true);
  if (!shown && !dock) return null;
  const all = shown ? [...lead, ...(scope ? hintsFor(scope, only) : []), ...keys] : [];
  return html`<div class=${"key-hints" + (shown ? "" : " quiet") + (className ? " " + className : "")} aria-label=${t("keyboard shortcuts")}>
    ${all.map(([key, what], i) => html`<span key=${i}><kbd>${key}</kbd> ${what}</span>`)}
    ${dock && html`<div class="bulk-dock">${dock}</div>`}
  </div>`;
}
