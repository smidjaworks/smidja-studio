"use strict";

// The workbench page: the chain state from the server, one stage at a time.

import { render } from "./vendor/preact.module.js";
import { useEffect, useState } from "./vendor/hooks.module.js";
import { folderName, html } from "./html.js";
import { getJson } from "./api.js";
import { PickStage } from "./stages/pick.js";
import { PackStage } from "./stages/pack.js";
import { AnimateStage } from "./stages/animate.js";

const PAGES = { pick: PickStage, pack: PackStage, animate: AnimateStage };

function App() {
  const [state, setState] = useState(null);
  const [stage, setStage] = useState(() => {
    const asked = new URLSearchParams(location.search).get("stage");
    return asked in PAGES ? asked : "pick";
  });
  // Bumped after a save, so the whole chain -- including which folder each
  // later stage now reads -- is re-fetched from the server.
  const [version, setVersion] = useState(0);

  useEffect(() => {
    getJson("/state.json").then(setState).catch(() => {});
  }, [version]);

  useEffect(() => {
    if (state) document.title = "sprite-workbench - " + folderName(state.input);
  }, [state]);

  if (!state) return html`<div class="empty">loading…</div>`;

  const Page = PAGES[stage] || PickStage;
  const current = state.stages[stage];
  const any = state.stages.pick.count || state.stages.pack.count;

  return html`
    <header class="app-bar">
      <div class="row">
        <span class="title">sprite-workbench</span>
        <span class="subtitle" title=${state.input}>${state.input}</span>
        <span class="grow"></span>
        <nav class="tabs">
          ${Object.keys(PAGES).map(
            (name) => html`<button
              key=${name}
              class=${"btn tab " + (name === stage ? "tonal on" : "text")}
              onClick=${() => setStage(name)}
            >
              ${name}
            </button>`
          )}
        </nav>
      </div>
    </header>
    <main>
      ${any
        ? html`<${Page}
            key=${stage + ":" + current.input}
            stage=${current}
            onSaved=${() => setVersion((v) => v + 1)}
          />`
        : html`<div class="empty">no frames found in ${state.input}</div>`}
    </main>
  `;
}

render(html`<${App} />`, document.getElementById("app"));
