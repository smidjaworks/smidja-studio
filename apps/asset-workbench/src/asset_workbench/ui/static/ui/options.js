"use strict";

// One of a few ways to do something, each with a title and a line on what it is for: a column
// of cards with a radio dot (role=radiogroup; the arrow keys move the choice, as a radio row's do).
// For short labels a `Segmented` or a `ChipGroup` is the one to use.
//
// label     the group's accessible name
// options   [{ id, title, body, art }]; `art` is drawn above the title (a theme's preview)
// value     the chosen id; onChange(id)
// columns   lay the cards in that many columns instead of one

import { html } from "../lib/html.js";

export function OptionCards({ label, options, value, onChange, className = "", columns = 1 }) {
  const move = (e, at) => {
    const step = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = options[(at + step + options.length) % options.length];
    onChange(next.id);
    const box = e.currentTarget.parentElement;
    requestAnimationFrame(() => box && box.querySelector('[aria-checked="true"]')?.focus());
  };
  const grid = columns > 1 ? { gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` } : undefined;
  return html`<div class=${"opt-cards" + (grid ? " grid" : "") + (className ? " " + className : "")} style=${grid}
    role="radiogroup" aria-label=${label}>
    ${options.map((o, at) => html`<button type="button" key=${o.id} role="radio" aria-checked=${value === o.id}
      tabindex=${value === o.id || (!options.some((x) => x.id === value) && at === 0) ? 0 : -1}
      class=${"opt-card" + (o.art ? " art" : "") + (value === o.id ? " on" : "")} onClick=${() => onChange(o.id)} onKeyDown=${(e) => move(e, at)}>
      ${o.art && html`<span class="opt-art" aria-hidden="true">${o.art}</span>`}
      <span class="opt-dot" aria-hidden="true"></span>
      <span class="opt-text"><b>${o.title}</b>${o.body && html`<span>${o.body}</span>`}</span>
    </button>`)}
  </div>`;
}
