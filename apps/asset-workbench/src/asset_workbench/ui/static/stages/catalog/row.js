"use strict";

// What the project's steps row holds besides the steps: the switch between the two views of a project,
// always first and always in the same place, and, in the catalog, the catalog's tabs where the steps
// would be. There is never a second row of tabs.

import { html } from "../../lib/html.js";
import { TABS } from "./state.js";

export function ViewSwitch({ view, onView }) {
  return html`<div class="view-switch fseg" role="group" aria-label="view"
    title="the steps that make and build the assets, or what the game needs and what is missing">
    <button type="button" class=${view === "workflow" ? "on" : ""} aria-pressed=${view === "workflow"}
      onClick=${() => onView("workflow")}>Workflow</button>
    <button type="button" class=${view === "catalog" ? "on" : ""} aria-pressed=${view === "catalog"}
      onClick=${() => onView("catalog")}>Catalog</button>
  </div>`;
}

export function CatalogTabs({ catalog }) {
  const { data, tab, setTab } = catalog;
  const counts = data
    ? { characters: data.characters.length, backgrounds: data.backgrounds.length, assets: data.assets.length, gaps: data.summary.gaps }
    : {};
  return html`<div class="cat-tabs" role="tablist" aria-label="catalog">
      ${TABS.map(([id, name]) => html`<button type="button" role="tab" key=${id} aria-selected=${tab === id}
        class=${tab === id ? "on" : ""} onClick=${() => setTab(id)}>
        ${name}${counts[id] != null && html`<span class="n mono">${counts[id]}</span>`}</button>`)}
    </div>
    <span class="grow"></span>
    ${data && (data.summary.gaps > 0
      ? html`<button type="button" class="cat-todo" title="open the gap list" onClick=${() => setTab("gaps")}>
          <b>${data.summary.gaps}</b> to do <span class="sep-dot">·</span> <b>${data.summary.must}</b> must</button>`
      : data.summary.characters + data.summary.backgrounds + data.summary.assets > 0
      ? html`<span class="cat-todo quiet">nothing is missing</span>` : null)}`;
}
