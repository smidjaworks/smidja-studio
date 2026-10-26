"use strict";

// The settings dialog's programs tab: which programs the server found, where, and a way to
// show or hide each, to detect one again, or to point at a program installed somewhere
// unusual. These apply as they are made, not with the dialog's save, because a detection or a
// path is something to try, not a value to commit.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { Switch, TextField } from "../ui/components.js";
import { editorsChanged, editorsInfo, markOf, useEditors } from "../shared/open_in.js";
import { useAction } from "../ui/action.js";
import { t } from "../lib/i18n.js";

function Row({ row, apply }) {
  const [typed, setTyped] = useState(row.set_path || "");
  const { busy, run: act } = useAction();
  // Whether a detect has already come up empty, so the row can say "still not" rather than stay silent.
  const [tried, setTried] = useState(false);
  const run = (call, done) => act(call, { say: done, onDone: apply });
  const detect = () =>
    act(() => api.editors.scanOne(row.id), {
      onDone: (answer) => { setTried(true); apply(answer); },
      say: (answer) => (answer.editors.find((r) => r.id === row.id)?.found ? t("{name}: found", { name: row.name }) : t("{name}: not found", { name: row.name })),
    });
  const setPath = (path) => run(() => api.editors.setPath(row.id, path), path ? t("{name}: using {path}", { name: row.name, path }) : null);
  return html`<div class=${"editor-row" + (row.found ? "" : " missing")}>
    <span class="dd-mark" aria-hidden="true">${markOf(row)}</span>
    <div class="editor-main">
      <span class="editor-head">
        <span class="editor-name">${row.name}<span class="editor-state">${row.found ? t("found") : t("not found")}</span></span>
        <button type="button" class="btn tonal small editor-find" aria-label=${t("detect {name}", { name: row.name })}
          disabled=${busy} onClick=${detect}>${busy ? t("detecting…") : t("detect")}</button>
      </span>
      ${row.found
        ? html`<span class="editor-path" title=${row.path}>${row.path}${row.source === "set" ? t(" (set by hand)") : ""}</span>`
        : html`<span class="hint">${row.set_path ? t("{path} is gone; ", { path: row.set_path }) : ""}${tried ? t("still not in the usual places. set its path to use it.") : t("not in the usual places. set its path to use it.")}</span>`}
    </div>
    ${row.found
      ? html`<${Switch} label=${t("show")} title=${t("offer {name} in the open-in menus", { name: row.name })} checked=${row.shown}
          onChange=${(e) => run(() => api.editors.setShown(row.id, e.currentTarget.checked))} />`
      : null}
    ${row.set_path && row.found
      ? html`<button type="button" class="btn text small" disabled=${busy} onClick=${() => setPath(null)}>${t("use the one found")}</button>`
      : null}
  </div>${!row.found && html`<form class="editor-set" onSubmit=${(e) => { e.preventDefault(); setPath(typed); }}>
    <${TextField} bare className="" label=${t("{name} program path", { name: row.name })} placeholder=${t("path to {name}'s program", { name: row.name })}
      value=${typed} onInput=${(e) => setTyped(e.currentTarget.value)} />
    <button type="submit" class="btn tonal small" disabled=${busy || !typed.trim()}>${t("use")}</button>
  </form>`}`;
}

export function EditorsSection() {
  const rows = useEditors();
  if (rows === null) return null;
  const none = !rows.some((r) => r.found);
  const { file, problems } = editorsInfo();
  return html`<p class="hint editors-note">${none
      ? t("no program was found, so the open-in buttons stay hidden. detect one after installing it, or set its path.")
      : t("only the programs found, and shown, are offered to open an image in a copy. changes here apply at once; they do not wait for save.")}
      ${file ? t(" to add a program or a folder to search, edit {file}, then detect.", { file }) : ""}</p>
    ${problems.map((problem) => html`<p class="hint editors-note" role="alert" key=${problem}>${problem}</p>`)}
    ${rows.map((row) => html`<${Row} key=${row.id + (row.set_path || "")} row=${row} apply=${editorsChanged} />`)}`;
}
