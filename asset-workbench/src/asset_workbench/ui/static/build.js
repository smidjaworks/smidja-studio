"use strict";

// The build half's page: sprite-workbench's own pick, edit, pack and animate
// pages, mounted here rather than copied. Their code is served from its package
// under /build-ui/ (see web/routes/build_ui.py) and loaded the first time a
// build step is opened, so a session that only makes images never pays for it.
// They take a stage ({input, count, ...}), and call back when something is
// saved; this module supplies those from /build/state.json and keeps a bar of
// frame sets above them.

import { useEffect, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import { useBanner } from "./banner.js";
import { Switch } from "./components.js";
import * as api from "./api.js";

const PAGES = {
  pick: ["/build-ui/stages/pick.js", "PickStage"],
  edit: ["/build-ui/stages/edit/index.js", "EditStage"],
  pack: ["/build-ui/stages/pack.js", "PackStage"],
  animate: ["/build-ui/stages/animate.js", "AnimateStage"],
};

// One import per page for the life of the session.
const loading = {};
function loadPage(name) {
  if (!loading[name]) {
    const [url, exported] = PAGES[name];
    loading[name] = import(url).then((module) => module[exported]);
    loading[name].catch(() => { delete loading[name]; });
  }
  return loading[name];
}

// The "replace earlier output" switch rides on every write sprite-workbench's
// pages make, as a header its api.js reads (and the server turns into an
// overwrite). Off whenever no build page is on screen.
function sendOverwrite(on) {
  window.SPRITE_EXTRA_HEADERS = on ? { "X-Overwrite": "1" } : {};
}

function SetBar({ state, replace, onReplace, onOpen, onNewSet }) {
  const active = state.sets.find((s) => s.name === state.active);
  return html`<div class="setbar">
    <span class="setbar-label">frame set</span>
    <select class="setbar-select" aria-label="frame set" value=${state.active || ""}
      onChange=${(e) => onOpen(e.currentTarget.value)}>
      ${state.sets.map((s) => html`<option key=${s.name} value=${s.name}>${s.name} · ${s.count} frames</option>`)}
    </select>
    ${active && active.external && html`<span class="setbar-note">a folder of frames, not built from renders</span>`}
    <span class="grow"></span>
    <${Switch} label="replace earlier output"
      title="let a save overwrite what an earlier save wrote"
      checked=${replace} onChange=${(e) => onReplace(e.currentTarget.checked)} />
    <button class="btn tonal small" onClick=${onNewSet}>new set from renders…</button>
  </div>`;
}

export function BuildStage({ name, version, onSaved, onContinue, onNewSet }) {
  const showBanner = useBanner();
  const [state, setState] = useState(null);
  const [Page, setPage] = useState(null);
  const [tick, setTick] = useState(0);
  const [replace, setReplace] = useState(false);

  useEffect(() => {
    let current = true;
    loadPage(name)
      .then((component) => { if (current) setPage(() => component); })
      .catch((e) => showBanner(e, true));
    return () => { current = false; };
  }, [name]);

  useEffect(() => {
    let current = true;
    api.build
      .state()
      .then((data) => {
        if (!current) return;
        // A set was built before this page was opened (a restart forgets which
        // was open): open the newest rather than ask for what is obvious.
        if (data.active === null && data.sets.length > 0) {
          api.build.open(data.sets[0].name).then(() => setTick((t) => t + 1)).catch((e) => showBanner(e, true));
          return;
        }
        setState(data);
      })
      .catch((e) => { if (current) showBanner(e, true); });
    return () => { current = false; };
  }, [name, version, tick]);

  useEffect(() => {
    sendOverwrite(replace);
    return () => sendOverwrite(false);
  }, [replace]);

  const open = (setName) =>
    api.build
      .open(setName)
      .then(() => { setTick((t) => t + 1); if (onSaved) onSaved(); })
      .catch((e) => showBanner(e, true));

  if (state === null) return html`<div class="empty">loading…</div>`;
  if (state.sets.length === 0) {
    return html`<div class="empty-state">
      <div>nothing to build from yet</div>
      <button class="btn filled" onClick=${onNewSet}>build sprites from renders</button>
    </div>`;
  }

  const stages = state.stages;
  const input = stages && stages[name] ? stages[name].input : "";
  return html`<div class="project">
    <${SetBar} state=${state} replace=${replace} onReplace=${setReplace}
      onOpen=${open} onNewSet=${onNewSet} />
    <div class="project build-scope">
      ${!stages || !(stages.pick.count || stages.pack.count)
        ? html`<div class="empty">no frames in this set</div>`
        : Page
        ? html`<${Page} key=${name + ":" + input} stage=${stages[name]}
            onSaved=${() => { setTick((t) => t + 1); if (onSaved) onSaved(); }}
            onContinue=${onContinue} />`
        : html`<div class="empty">loading…</div>`}
    </div>
  </div>`;
}
