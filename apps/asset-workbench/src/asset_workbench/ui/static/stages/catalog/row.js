"use strict";

// The row over the catalog's page: its tabs, with counts, and a "to do" chip that opens the gap list.
// It sits where a project's steps sit, so the catalog reads as a place of its own like the others.

import { html } from "../../lib/html.js";
import { TABS } from "./state.js";
import { Tabs } from "../../ui/components.js";

export function CatalogTabs({ catalog }) {
  const { data, tab, setTab } = catalog;
  const counts = data
    ? { characters: data.characters.length, backgrounds: data.backgrounds.length, assets: data.assets.length, gaps: data.summary.gaps }
    : {};
  return html`<${Tabs} className="cat-tabs" label="catalog" value=${tab} onChange=${setTab}
      tabs=${TABS.map(([id, name]) => [id, html`${name}${counts[id] != null && html`<span class="n mono">${counts[id]}</span>`}`])} />
    <span class="grow"></span>
    ${data && (data.summary.gaps > 0
      ? html`<button type="button" class="cat-todo" title="open the gap list" onClick=${() => setTab("gaps")}>
          <b>${data.summary.gaps}</b> to do <span class="sep-dot">·</span> <b>${data.summary.must}</b> must</button>`
      : data.summary.characters + data.summary.backgrounds + data.summary.assets > 0
      ? html`<span class="cat-todo quiet">nothing is missing</span>` : null)}`;
}
