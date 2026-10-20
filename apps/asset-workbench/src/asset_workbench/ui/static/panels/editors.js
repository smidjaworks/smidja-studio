"use strict";

// The settings dialog's programs tab: which programs the server found, where, and a way to
// show or hide each, to detect one again, or to point at a program installed somewhere
// unusual. These apply as they are made, not with the dialog's save, because a detection or a
// path is something to try, not a value to commit.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Switch } from "../ui/components.js";
import { editorsChanged, editorsInfo, markOf, useEditors } from "../shared/open_in.js";

function Row({ row, apply }) {
  const [typed, setTyped] = useState(row.set_path || "");
  const [busy, setBusy] = useState(false);
  // Whether a detect has already come up empty, so the row can say "still not" rather than stay silent.
  const [tried, setTried] = useState(false);
  const showBanner = useBanner();
  const run = (call, done) => {
    setBusy(true);
    call()
      .then((answer) => { apply(answer); if (done) showBanner(done); })
      .catch((error) => showBanner(error, true))
      .finally(() => setBusy(false));
  };
  const detect = () => {
    setBusy(true);
    api.editors
      .scanOne(row.id)
      .then((answer) => {
        setTried(true);
        apply(answer);
        const now = answer.editors.find((r) => r.id === row.id);
        showBanner(now?.found ? `${row.name}: found` : `${row.name}: not found`);
      })
      .catch((error) => showBanner(error, true))
      .finally(() => setBusy(false));
  };
  const setPath = (path) => run(() => api.editors.setPath(row.id, path), path ? `${row.name}: using ${path}` : null);
  return html`<div class=${"editor-row" + (row.found ? "" : " missing")}>
    <span class="dd-mark" aria-hidden="true">${markOf(row)}</span>
    <div class="editor-main">
      <span class="editor-head">
        <span class="editor-name">${row.name}<span class="editor-state">${row.found ? "found" : "not found"}</span></span>
        <button type="button" class="btn tonal small editor-find" aria-label=${`detect ${row.name}`}
          disabled=${busy} onClick=${detect}>${busy ? "detecting…" : "detect"}</button>
      </span>
      ${row.found
        ? html`<span class="editor-path" title=${row.path}>${row.path}${row.source === "set" ? " (set by hand)" : ""}</span>`
        : html`<span class="hint">${row.set_path ? `${row.set_path} is gone; ` : ""}${tried ? "still not" : "not"} in the usual places. set its path to use it.</span>`}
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
  if (rows === null) return null;
  const none = !rows.some((r) => r.found);
  const { file, problems } = editorsInfo();
  return html`<p class="hint editors-note">${none
      ? "no program was found, so the open-in buttons stay hidden. detect one after installing it, or set its path."
      : "only the programs found, and shown, are offered to open an image in a copy. changes here apply at once; they do not wait for save."}
      ${file ? ` to add a program or a folder to search, edit ${file}, then detect.` : ""}</p>
    ${problems.map((problem) => html`<p class="hint editors-note" role="alert" key=${problem}>${problem}</p>`)}
    ${rows.map((row) => html`<${Row} key=${row.id + (row.set_path || "")} row=${row} apply=${editorsChanged} />`)}`;
}
