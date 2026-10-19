"use strict";

// The settings dialog's Editors section: which programs the server found when it started,
// where, and a way to show or hide each, to look again, or to point at a program installed
// somewhere unusual. These apply as they are made, not with the dialog's save, because a scan
// or a path is something to try, not a value to commit.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Switch } from "../ui/components.js";
import { editorsChanged, markOf, useEditors } from "../shared/open_in.js";

function Row({ row, apply }) {
  const [typed, setTyped] = useState(row.set_path || "");
  const [busy, setBusy] = useState(false);
  const showBanner = useBanner();
  const run = (call, done) => {
    setBusy(true);
    call()
      .then((answer) => { apply(answer); if (done) showBanner(done); })
      .catch((error) => showBanner(error, true))
      .finally(() => setBusy(false));
  };
  const setPath = (path) => run(() => api.editors.setPath(row.id, path), path ? `${row.name}: using ${path}` : null);
  return html`<div class=${"editor-row" + (row.found ? "" : " missing")}>
    <span class="dd-mark" aria-hidden="true">${markOf(row.id)}</span>
    <div class="editor-main">
      <span class="editor-name">${row.name}<span class="editor-state">${row.found ? "found" : "not found"}</span></span>
      ${row.found
        ? html`<span class="editor-path" title=${row.path}>${row.path}</span>`
        : html`<span class="hint">${row.set_path ? `${row.set_path} is gone; ` : ""}not in the usual places. set its path to use it.</span>`}
    </div>
    ${row.found
      ? html`<${Switch} label="show" title=${`offer ${row.name} in the open-in menus`} checked=${row.shown}
          onChange=${(e) => run(() => api.editors.setShown(row.id, e.currentTarget.checked))} />`
      : null}
    ${row.set_path && row.found
      ? html`<button type="button" class="btn text small" disabled=${busy} onClick=${() => setPath(null)}>use the one found</button>`
      : null}
  </div>${!row.found && html`<form class="editor-set" onSubmit=${(e) => { e.preventDefault(); setPath(typed); }}>
    <input type="text" aria-label=${`${row.name} program path`} placeholder=${`path to ${row.name}'s program`}
      value=${typed} onInput=${(e) => setTyped(e.currentTarget.value)} />
    <button type="submit" class="btn tonal small" disabled=${busy || !typed.trim()}>use</button>
  </form>`}`;
}

export function EditorsSection() {
  const rows = useEditors();
  const showBanner = useBanner();
  const [scanning, setScanning] = useState(false);
  const scan = () => {
    setScanning(true);
    api.editors
      .scan()
      .then((answer) => {
        editorsChanged(answer);
        const n = answer.editors.filter((r) => r.found).length;
        showBanner(n ? `found ${n} editor${n === 1 ? "" : "s"}` : "no editor found");
      })
      .catch((error) => showBanner(error, true))
      .finally(() => setScanning(false));
  };
  if (rows === null) return null;
  const none = !rows.some((r) => r.found);
  return html`<div class="field-group-label">Editors</div>
    <p class="hint editors-note">${none
      ? "none of Aseprite, Clip Studio Paint or Photoshop was found, so the open-in buttons stay hidden. set a path below, or scan again after installing one."
      : "looked for when the workbench starts. only the ones found, and shown, are offered to open an image in a copy."}</p>
    ${rows.map((row) => html`<${Row} key=${row.id + (row.set_path || "")} row=${row} apply=${editorsChanged} />`)}
    <div class="test-row">
      <button type="button" class="btn tonal small" disabled=${scanning} onClick=${scan}>${scanning ? "looking…" : "scan again"}</button>
    </div>`;
}
