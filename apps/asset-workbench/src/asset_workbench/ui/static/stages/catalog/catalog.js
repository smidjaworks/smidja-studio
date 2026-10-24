"use strict";

// The catalog's page: whichever tab is on show, and the drawer being edited. The data and the tab are
// held by `useCatalog` (state.js) in the app, because the row above the page shows the tabs and their
// counts; this is only the body under that row.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { AssetsTab } from "./assets.js";
import { BackgroundsTab } from "./backgrounds.js";
import { CellDrawer } from "./cell_drawer.js";
import { CharactersTab } from "./characters.js";
import { CoverageTab } from "./coverage.js";
import { GapsTab } from "./gaps.js";
import { ItemDrawer } from "./item_drawer.js";
import { LineupTab } from "./lineup.js";
import { SetupTab } from "./setup.js";
import { Loading } from "../../ui/empty.js";

export function CatalogView({ catalog, onOpenSet, onUseProject }) {
  const [drawer, setDrawer] = useState(null);
  const { data, matrix, tab, setTab, act, reload } = catalog;
  if (data === null || matrix === null) return html`<${Loading}>reading the catalog…<//>`;

  const go = (name) => { setTab(name); setDrawer(null); };
  const ctx = { data, matrix, act, open: setDrawer, reload, onOpenSet, onUseProject };
  const close = () => setDrawer(null);

  return html`<div class="cat-view">
    <div class="cat-body">
      ${tab === "coverage" && html`<${CoverageTab} ...${ctx} onGo=${go} />`}
      ${tab === "characters" && html`<${CharactersTab} ...${ctx} />`}
      ${tab === "lineup" && html`<${LineupTab} ...${ctx} />`}
      ${tab === "backgrounds" && html`<${BackgroundsTab} ...${ctx} />`}
      ${tab === "assets" && html`<${AssetsTab} ...${ctx} />`}
      ${tab === "gaps" && html`<${GapsTab} ...${ctx} />`}
      ${tab === "setup" && html`<${SetupTab} ...${ctx} />`}
    </div>
    ${drawer && (drawer.kind === "cell" || drawer.kind === "assetAnim")
      ? html`<${CellDrawer} key=${drawer.kind + drawer.ownerId + drawer.typeId} ...${ctx} drawer=${drawer} onClose=${close} />`
      : drawer
      ? html`<${ItemDrawer} key=${drawer.kind + (drawer.id || "new")} ...${ctx} drawer=${drawer} onClose=${close} />`
      : null}
  </div>`;
}
