"use strict";

// The build half's page: sprite-workbench's own pick, edit, pack and animate
// pages, mounted here rather than copied. Their code is served from its package
// under /build-ui/ (see web/routes/build_ui.py) and loaded the first time a
// build step is opened, so a session that only makes images never pays for it.
// They take a stage ({input, count, ...}), and call back when something is
// saved; this module supplies those from /build/state.json and keeps a bar of
// frame sets above them.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { Switch } from "../../ui/components.js";
import * as api from "../../lib/api.js";
import { ImportSheet } from "./framesource.js";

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

// The "replace without asking" switch rides on every write sprite-workbench's
// pages make, as a header its api.js reads (and the server turns into an
// overwrite). Off whenever no build page is on screen.
function sendOverwrite(on) {
  window.SPRITE_EXTRA_HEADERS = on ? { "X-Overwrite": "1" } : {};
}

// The refusal of a save that would overwrite, as a question: "<file> already
// exists" and where. The save is held until the person answers.
function ReplaceAsk({ message, onAnswer }) {
  const [what, ...rest] = message.split(";")[0].split(" already exists");
  const leaf = what.split(/[\\/]/).pop();
  return html`<div class="replace-ask" role="alert">
    <div class="replace-ask-text">
      <b>${leaf} already exists</b>
      <span>${what === leaf ? "" : "in " + what.slice(0, what.length - leaf.length).replace(/[\\/]+$/, "") + ", "}from an earlier save. Replace it?</span>
    </div>
    <button class="btn tonal small" onClick=${() => onAnswer(false)}>keep the old one</button>
    <button class="btn filled small" autofocus onClick=${() => onAnswer(true)}>replace</button>
  </div>`;
}

function SetBar({ state, replace, onReplace, onOpen, onNewSet, onImport }) {
  const active = state.sets.find((s) => s.name === state.active);
  return html`<div class="setbar">
    <span class="setbar-label">frame set</span>
    <select class="setbar-select" aria-label="frame set" value=${state.active || ""}
      onChange=${(e) => onOpen(e.currentTarget.value)}>
      ${state.sets.map((s) => html`<option key=${s.name} value=${s.name}>${s.name} · ${s.count} frames</option>`)}
    </select>
    ${active && active.external && html`<span class="setbar-note">a folder of frames, not built from renders</span>`}
    <span class="grow"></span>
    <${Switch} label="replace without asking"
      title="let every save overwrite what an earlier save wrote, without asking first"
      checked=${replace} onChange=${(e) => onReplace(e.currentTarget.checked)} />
    <button class="btn tonal small" onClick=${() => onImport("folder")}>import frames…</button>
    <button class="btn tonal small" onClick=${onNewSet}>new set from renders…</button>
  </div>`;
}

export function BuildStage({ name, version, onSaved, onContinue, onNewSet, onStart }) {
  const showBanner = useBanner();
  const [state, setState] = useState(null);
  const [Page, setPage] = useState(null);
  const [tick, setTick] = useState(0);
  const track = useProgress();
  const fresh = useRef(true);
  const [replace, setReplace] = useState(false);
  // The import sheet, open on a source ("folder" or "video"), or null.
  const [importing, setImporting] = useState(null);
  // A save the server refused because it would overwrite, waiting on the person.
  const [asking, setAsking] = useState(null);

  useEffect(() => {
    let current = true;
    loadPage(name)
      .then((component) => { if (current) setPage(() => component); })
      .catch((e) => showBanner(e, true));
    return () => { current = false; };
  }, [name]);

  useEffect(() => {
    let current = true;
    // A set not seen yet is measured frame by frame on this call, so it is
    // watched; reloads after a save find it held and would only flash the strip.
    const watched = fresh.current;
    fresh.current = false;
    (watched
      ? track("measuring frames", (id) => api.build.state(id), { stage: "build" })
      : api.build.state())
      .then((data) => {
        if (!current) return;
        // A set was built before this page was opened (a restart forgets which
        // was open): open the newest rather than ask for what is obvious.
        if (data.active === null && data.sets.length > 0) {
          api.build.open(data.sets[0].name).then(() => { fresh.current = true; setTick((t) => t + 1); }).catch((e) => showBanner(e, true));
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

  // sprite-workbench's api.js asks this before giving up on a refused overwrite;
  // the save it holds is sent again, allowed to replace, if the answer is yes.
  useEffect(() => {
    window.SPRITE_ON_EXISTS = (message) =>
      new Promise((resolve) => setAsking({ message, resolve }));
    return () => { delete window.SPRITE_ON_EXISTS; };
  }, []);
  const answer = (yes) => {
    if (asking) asking.resolve(yes);
    setAsking(null);
  };

  const open = (setName) =>
    api.build
      .open(setName)
      .then(() => { fresh.current = true; setTick((t) => t + 1); if (onSaved) onSaved(); })
      .catch((e) => showBanner(e, true));

  if (state === null) return html`<div class="empty">loading…</div>`;
  const taken = new Set(state.sets.map((s) => s.name));
  const sheet = importing && html`<${ImportSheet} source=${importing} sets=${taken}
    onClose=${() => setImporting(null)}
    onDone=${(result) => {
      setImporting(null);
      fresh.current = true;
      showBanner(`imported ${result.name}: ${result.frames.length} frame${result.frames.length === 1 ? "" : "s"}` +
        (result.notes.length ? ` · ${result.notes.join("; ")}` : ""));
      setTick((t) => t + 1);
      if (onSaved) onSaved();
      if (name !== "pick" && onStart) onStart("pick");
    }} />`;
  if (state.sets.length === 0) {
    // Nothing to build from yet: three ways to get frames, none of them needing the make half.
    return html`<div class="empty-state start-build">
      <div>start with some frames</div>
      <div class="start-doors">
        <button class="btn filled" onClick=${() => setImporting("folder")}>from a folder of images</button>
        <button class="btn filled" onClick=${() => setImporting("video")}>from a video</button>
        <button class="btn tonal" onClick=${onNewSet}>from your renders</button>
      </div>
      ${sheet}
    </div>`;
  }

  const stages = state.stages;
  const input = stages && stages[name] ? stages[name].input : "";
  return html`<div class="project">
    <${SetBar} state=${state} replace=${replace} onReplace=${setReplace}
      onOpen=${open} onNewSet=${onNewSet} onImport=${setImporting} />
    ${asking && html`<${ReplaceAsk} message=${asking.message} onAnswer=${answer} />`}
    <div class="project build-scope">
      ${!stages || !(stages.pick.count || stages.pack.count)
        ? html`<div class="empty">no frames in this set</div>`
        : Page
        ? html`<${Page} key=${name + ":" + input} stage=${stages[name]}
            onSaved=${() => { setTick((t) => t + 1); if (onSaved) onSaved(); }}
            onContinue=${onContinue} />`
        : html`<div class="empty">loading…</div>`}
    </div>
    ${sheet}
  </div>`;
}
