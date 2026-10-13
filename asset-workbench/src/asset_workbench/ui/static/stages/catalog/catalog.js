"use strict";

// The catalog: what the game needs and which of it exists. It is the other view of an open
// project (the switch beside the project tabs), so it holds the project's coverage data,
// the tab on show and the drawer being edited, and hands each tab what it needs. Every
// change goes to the server and the whole catalog is read again, so the matrix, the gap
// list and the counts on the tabs can never disagree.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { AssetsTab } from "./assets.js";
import { BackgroundsTab } from "./backgrounds.js";
import { CellDrawer } from "./cell_drawer.js";
import { CharactersTab } from "./characters.js";
import { CoverageTab } from "./coverage.js";
import { GapsTab } from "./gaps.js";
import { ItemDrawer } from "./item_drawer.js";
import { SetupTab } from "./setup.js";

const TAB_KEY = "asset-workbench:catalog-tab";

function stored(key) {
  try {
    return localStorage.getItem(key);
  } catch (error) {
    return null; // storage can be blocked; the tab simply opens on coverage
  }
}

function store(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch (error) {
    // not remembered, and nothing else depends on it
  }
}

const TABS = ["coverage", "characters", "backgrounds", "assets", "gaps", "setup"];

export function CatalogView({ project }) {
  const showBanner = useBanner();
  const [data, setData] = useState(null);
  const [matrix, setMatrix] = useState(null);
  const [tab, setTab] = useState(() => (TABS.includes(stored(TAB_KEY)) ? stored(TAB_KEY) : "coverage"));
  const [drawer, setDrawer] = useState(null);

  const reload = () =>
    Promise.all([api.catalog.read(), api.catalog.coverage()])
      .then(([read, covered]) => { setData(read); setMatrix(covered); })
      .catch((error) => showBanner(error, true));

  useEffect(() => { setData(null); reload(); }, [project]);

  // Run a change, then read everything again. A refusal is shown and resolves to undefined.
  const act = (promise, message) =>
    promise
      .then((result) => { if (message) showBanner(message); return reload().then(() => result); })
      .catch((error) => showBanner(error, true));

  const choose = (name) => { setTab(name); store(TAB_KEY, name); setDrawer(null); };

  if (data === null || matrix === null) return html`<div class="empty">reading the catalog…</div>`;

  const open = (next) => setDrawer(next);
  const counts = {
    characters: data.characters.length,
    backgrounds: data.backgrounds.length,
    assets: data.assets.length,
    gaps: data.summary.gaps,
  };
  const names = { coverage: "Coverage", characters: "Characters", backgrounds: "Backgrounds", assets: "Assets", gaps: "Gaps", setup: "Setup" };
  const ctx = { data, matrix, act, open, reload, project };

  return html`<div class="cat-view">
    <div class="cat-bar">
      <div class="cat-tabs" role="tablist" aria-label="catalog">
        ${TABS.map((name) => html`<button type="button" role="tab" key=${name} aria-selected=${tab === name}
          class=${tab === name ? "on" : ""} onClick=${() => choose(name)}>
          ${names[name]}${counts[name] != null && html`<span class="n mono">${counts[name]}</span>`}</button>`)}
      </div>
      <span class="grow"></span>
      ${data.summary.gaps > 0
        ? html`<span class="hint">${data.summary.gaps} to do · ${data.summary.must} must</span>`
        : data.summary.characters + data.summary.backgrounds + data.summary.assets > 0
        ? html`<span class="hint">nothing is missing</span>` : null}
    </div>
    <div class="cat-body">
      ${tab === "coverage" && html`<${CoverageTab} ...${ctx} onGo=${choose} />`}
      ${tab === "characters" && html`<${CharactersTab} ...${ctx} />`}
      ${tab === "backgrounds" && html`<${BackgroundsTab} ...${ctx} />`}
      ${tab === "assets" && html`<${AssetsTab} ...${ctx} />`}
      ${tab === "gaps" && html`<${GapsTab} ...${ctx} />`}
      ${tab === "setup" && html`<${SetupTab} ...${ctx} />`}
    </div>
    ${drawer && (drawer.kind === "cell" || drawer.kind === "assetAnim")
      ? html`<${CellDrawer} key=${drawer.kind + drawer.ownerId + drawer.typeId} ...${ctx} drawer=${drawer} onClose=${() => setDrawer(null)} />`
      : drawer
      ? html`<${ItemDrawer} key=${drawer.kind + (drawer.id || "new")} ...${ctx} drawer=${drawer} onClose=${() => setDrawer(null)} />`
      : null}
  </div>`;
}
