// @ts-check
"use strict";

import { html } from "../lib/html.js";
import { t } from "../lib/i18n.js";

// A row of tabs over one panel at a time: for a dialog whose parts are different things, where
// .fseg (two to four views of the same thing) would be the wrong shape. Left and right move
// between the tabs, as a tablist does. `tabs` is [[id, label, marked?]]; a marked tab shows a dot.
// `vertical` stands them in a column (a settings side list): up and down move, and a string in
// `tabs` is a group's head over the tabs after it.
/**
 * @param {{
 *   label: string,
 *   tabs: ReadonlyArray<[string, Children, boolean?] | string>,
 *   value: string,
 *   onChange: (id: string) => void,
 *   className?: string,
 *   vertical?: boolean,
 * }} props
 */
export function Tabs({ label, tabs, value, onChange, className = "", vertical = false }) {
  const ids = tabs.flatMap((tab) => (typeof tab === "string" ? [] : [tab[0]]));
  const move = (e, id) => {
    const on = vertical ? ["ArrowDown", "ArrowUp"] : ["ArrowRight", "ArrowLeft"];
    const step = e.key === on[0] ? 1 : e.key === on[1] ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = ids[(ids.indexOf(id) + step + ids.length) % ids.length];
    onChange(next);
    e.currentTarget.parentElement.querySelector(`[data-tab="${next}"]`)?.focus();
  };
  return html`<div class=${"tabstrip" + (vertical ? " vertical" : "") + (className ? " " + className : "")} role="tablist"
    aria-label=${label} aria-orientation=${vertical ? "vertical" : undefined}>
    ${tabs.map((tab) => typeof tab === "string"
      ? html`<span key=${"head:" + tab} class="tabstrip-head" role="presentation">${tab}</span>`
      : html`<button type="button" role="tab" key=${tab[0]} data-tab=${tab[0]}
      class=${"tabstrip-tab" + (tab[0] === value ? " on" : "")} aria-selected=${tab[0] === value}
      tabindex=${tab[0] === value ? 0 : -1} onClick=${() => onChange(tab[0])} onKeyDown=${(e) => move(e, tab[0])}>
      ${tab[1]}${tab[2] && html`<span class="tabstrip-dot" title=${t("unsaved changes")}></span>`}</button>`)}
  </div>`;
}
