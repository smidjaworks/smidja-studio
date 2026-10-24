"use strict";

// A project is a game (canvas 2026-10-24, G3 and G4). The sources dialog lists the folders the
// open game reads: its own, which keeps its prompts, renders, library and catalog, and footage
// folders, which only bring frames (each opens as a set). The merge dialog is asked once, when
// the workbench still has the shared catalog of before: each project becomes a game, or footage
// of the project whose folder it is in, and the library, prompts and catalog go to their game.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { SelectBox } from "../ui/components.js";
import { IconFilm, IconFolder } from "../ui/icons.js";
import { FolderBrowser, useFolder } from "./folder_browser.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { plural } from "../lib/format.js";
import { RemoveDialog } from "./remove_dialog.js";

function SourceRow({ icon: Icon, label, kind, path, what, onRemove, busy }) {
  return html`<li class="src-row">
    <${Icon} size=${18} />
    <span class="src-name">
      <span>${label} <span class="src-kind">${kind}</span></span>
      <span class="src-path" title=${path}>${path}</span>
    </span>
    <span class="src-what">${what}</span>
    ${onRemove && html`<button type="button" class="btn text small" disabled=${busy} title="stop reading this folder; nothing in it is deleted"
      onClick=${onRemove}>remove…</button>`}
  </li>`;
}

// The folders the open game reads, with "+ add a folder…": the game place's sources tab, and the
// body of the sources dialog. `adding` opens straight on the folder browser (the set bar's
// "+ add footage…"); `onChanged()` tells the page the game's sets changed; `onBusy(busy)` lets a
// dialog lock while a folder is added or dropped.
export function SourcesPanel({ adding: startAdding = false, onChanged, onBusy }) {
  const showBanner = useBanner();
  const [listing, setListing] = useState(null);
  const [adding, setAdding] = useState(startAdding);
  const [removing, setRemoving] = useState(null);
  const folder = useFolder("folder");
  const { busy, run } = useAction();

  useEffect(() => { api.sources.list().then(setListing).catch((e) => showBanner(e, true)); }, []);
  useEffect(() => { if (adding) folder.browse(); }, [adding]);
  useEffect(() => { onBusy && onBusy(busy); }, [busy]);

  const changed = (answer) => { setListing(answer); onChanged && onChanged(); };
  const add = () => run(() => api.sources.add(folder.path), { onDone: (answer) => { changed(answer); setAdding(false); } });
  const remove = (id) => api.sources.remove(id).then(changed).catch((e) => { showBanner(e, true); return false; });

  return html`<div class="src-body">
    <p class="hint">The folders this game reads. The main folder keeps the game's prompts, renders, library and
      catalog; footage folders only bring frame sets, and what is built from them goes to their own out/.</p>
    ${listing && html`<ul class="src-list">
      <${SourceRow} icon=${IconFolder} label=${listing.main.label} kind="main folder" path=${listing.main.path}
        what=${plural(listing.main.sets, "set")} />
      ${listing.sources.map((s) => html`<${SourceRow} key=${s.id || s.path} icon=${IconFilm} label=${s.label} kind="footage"
        path=${s.path} what=${plural(s.sets, "set")} busy=${busy} onRemove=${s.id ? () => setRemoving(s) : null} />`)}
    </ul>`}
    ${removing && html`<${RemoveDialog} what=${`the footage folder ${removing.label}`} kind="source"
      goes=${[["frame sets this game stops listing", removing.sets]]}
      stays="Nothing in the folder is deleted: its frames and what was built from them stay on disk, and the folder can be added again."
      onConfirm=${() => remove(removing.id)} onClose=${() => setRemoving(null)} />`}
    ${adding
      ? html`<div class="src-add">
          <${FolderBrowser} folder=${folder} className="import-list" />
          <div class="src-add-foot">
            <span class="open-path" title=${folder.path}>${folder.path || "choose a folder"}</span>
            <button type="button" class="btn text" onClick=${() => setAdding(false)}>cancel</button>
            <button type="button" class="btn filled" disabled=${!folder.path || busy} onClick=${add}>add this folder</button>
          </div>
        </div>`
      : html`<button type="button" class="btn tonal src-more" onClick=${() => setAdding(true)}>+ add a folder…</button>`}
  </div>`;
}

// The same, as a dialog: the set bar's "+ add footage…".
export function SourcesDialog({ game, adding = false, onChanged, onClose }) {
  const [busy, setBusy] = useState(false);
  return html`<${Dialog} wide label=${`${game} sources`} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${`${game} · sources`} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      <${SourcesPanel} adding=${adding} onChanged=${onChanged} onBusy=${setBusy} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn tonal" onClick=${onClose}>close</button>
    </div>
  </${Dialog}>`;
}

function has(row) {
  const parts = [];
  if (row.library) parts.push(plural(row.library, "library image"));
  if (row.prompts) parts.push(plural(row.prompts, "saved prompt"));
  parts.push(plural(row.sets, "set"));
  return parts.join(", ");
}

// `proposal` is /games/merge.json; `onDone()` after the games are made (the page reloads its lists).
export function MergeDialog({ proposal, onDone, onLater }) {
  const [becomes, setBecomes] = useState(() => Object.fromEntries(proposal.rows.map((r) => [r.id, r.becomes || ""])));
  const games = proposal.rows.filter((r) => !becomes[r.id]);
  const [restTo, setRestTo] = useState("");
  const rest = games.some((g) => g.id === restTo) ? restTo : games[0]?.id || "";
  const { busy, run } = useAction();
  const labelOf = (id) => proposal.rows.find((r) => r.id === id)?.label || id;
  const moves = proposal.moves;
  const catalogCount = Object.values(moves.catalog).reduce((a, b) => a + b, 0);
  const saved = [moves.library && plural(moves.library, "library image"), moves.prompts && plural(moves.prompts, "saved prompt")]
    .filter(Boolean).join(" and ") || "nothing saved yet";

  const make = (choice) => run(() => api.games.merge(
    Object.fromEntries(Object.entries(choice).map(([id, game]) => [id, game || null])), rest || null), { onDone });

  return html`<${Dialog} wide label="projects are games now" locked=${busy} onClose=${onLater}>
    <${DialogHeader} title="projects are games now" disabled=${busy} closeTitle="not now" onClose=${onLater} />
    <div class="dialog-body merge-body">
      <p class="hint">Each game keeps its own library, prompts, catalog and frame sets. Folders that live inside
        another project join it as footage.</p>
      <div class="merge-grid" role="table" aria-label="what each project becomes">
        <div class="merge-head" role="row"><span role="columnheader">project today</span><span role="columnheader">what it has</span>
          <span role="columnheader">becomes</span></div>
        ${proposal.rows.map((row) => html`<div class="merge-row" role="row" key=${row.id}>
          <span class="src-name" role="cell"><span>${row.label}</span><span class="src-path" title=${row.path}>${row.path}</span></span>
          <span class="src-what" role="cell">${has(row)}</span>
          <span role="cell"><${SelectBox} label=${`${row.label} becomes`} value=${becomes[row.id]}
            options=${[
              { value: "", label: "its own game" },
              // Footage joins a game that stays one; a project that has footage stays a game.
              ...(Object.values(becomes).includes(row.id) ? []
                : proposal.rows.filter((g) => g.id !== row.id && !becomes[g.id]).map((g) => ({ value: g.id, label: `${g.label} · footage` }))),
            ]}
            onChange=${(e) => { const value = e.currentTarget.value; setBecomes((now) => ({ ...now, [row.id]: value })); }} /></span>
        </div>`)}
      </div>
      <div class="merge-note">
        What moves: ${saved}, each to the game its project becomes${catalogCount ? html`, the catalog (${catalogCount} ${catalogCount === 1 ? "entry" : "entries"})` : ""} and the item
        history. ${proposal.rest.length > 0 && html`${proposal.rest.map((r) => r.label).join(", ")} match${proposal.rest.length === 1 ? "es" : ""} no
        project; ${proposal.rest.length === 1 ? "it goes" : "they go"} with the catalog to`}
        ${!proposal.rest.length && catalogCount ? "The catalog goes to" : ""}
        ${(proposal.rest.length > 0 || catalogCount > 0) && games.length > 1
          ? html` <${SelectBox} label="the rest goes to" value=${rest} options=${games.map((g) => ({ value: g.id, label: g.label }))}
              onChange=${(e) => setRestTo(e.currentTarget.value)} />.`
          : (proposal.rest.length > 0 || catalogCount > 0) ? html` <b>${labelOf(rest)}</b>.` : ""}
        A copy of the old catalog file is kept, and the activity calendar stays as it is.
      </div>
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onLater}>not now</button>
      <span class="grow"></span>
      <button type="button" class="btn tonal" disabled=${busy}
        onClick=${() => make(Object.fromEntries(proposal.rows.map((r) => [r.id, ""])))}>each its own game</button>
      <button type="button" class="btn filled" disabled=${busy || games.length === 0} onClick=${() => make(becomes)}>
        ${busy ? "making…" : `make ${plural(games.length, "game")}`}</button>
    </div>
  </${Dialog}>`;
}
