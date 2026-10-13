"use strict";

// A field that points at a file the workbench already holds: a library entry (a sheet, an
// animation, a still) or one of the project's frame sets. It stores only the pointer; nothing is
// copied, and a pointer whose target has gone is shown as broken rather than dropped.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { IconX } from "../../ui/icons.js";
import * as api from "../../lib/api.js";

const KIND_WORD = { library: "library", frameset: "frame set" };

export function describeLink(link) {
  return link ? `${KIND_WORD[link.kind]} · ${link.ref}` : "";
}

function LinkDialog({ current, onPick, onClose }) {
  const [kind, setKind] = useState(current?.kind || "library");
  const [entries, setEntries] = useState(null);
  const [sets, setSets] = useState(null);
  const [query, setQuery] = useState("");
  useEffect(() => {
    api.library.list().then((d) => setEntries(d.entries)).catch(() => setEntries([]));
    api.build.sets().then((d) => setSets(d.sets)).catch(() => setSets([]));
  }, []);
  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const needle = query.trim().toLowerCase();
  const library = (entries || []).filter((e) => e.exists !== false)
    .filter((e) => !needle || `${e.label || ""} ${e.prompt || ""} ${e.kind}`.toLowerCase().includes(needle));
  const framesets = (sets || []).filter((s) => !needle || s.name.toLowerCase().includes(needle));

  return html`<div class="dialog-scrim cat-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog wide" role="dialog" aria-label="choose a file to link">
      <div class="dialog-header">
        <span>link a file</span>
        <button type="button" class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body cat-link-body">
        <div class="cat-link-bar">
          <div class="fseg" role="group" aria-label="what to link">
            <button type="button" class=${kind === "library" ? "on" : ""} aria-pressed=${kind === "library"} onClick=${() => setKind("library")}>library</button>
            <button type="button" class=${kind === "frameset" ? "on" : ""} aria-pressed=${kind === "frameset"} onClick=${() => setKind("frameset")}>frame sets</button>
          </div>
          <input type="search" class="plib-search" aria-label="search" placeholder="search" value=${query}
            onInput=${(e) => setQuery(e.currentTarget.value)} />
        </div>
        ${kind === "library"
          ? entries === null ? html`<p class="hint">reading the library…</p>`
            : library.length === 0 ? html`<p class="hint">nothing in the library matches; save sheets and animations to it from the build steps</p>`
            : html`<div class="cat-linklist">${library.map((entry) => html`<button type="button" key=${entry.id} class="cat-linkrow"
                onClick=${() => onPick({ kind: "library", ref: entry.id })}>
                <img src=${api.library.thumbUrl(entry.id, 96)} alt="" loading="lazy" />
                <span><b>${entry.label || entry.prompt || entry.id}</b><span class="hint">${entry.kind} · ${entry.project || ""}</span></span>
              </button>`)}</div>`
          : sets === null ? html`<p class="hint">reading the frame sets…</p>`
            : framesets.length === 0 ? html`<p class="hint">this project has no frame sets yet</p>`
            : html`<div class="cat-linklist">${framesets.map((set) => html`<button type="button" key=${set.name} class="cat-linkrow"
                onClick=${() => onPick({ kind: "frameset", ref: set.name })}>
                <span><b>${set.name}</b><span class="hint">${set.count} frame${set.count === 1 ? "" : "s"}</span></span>
              </button>`)}</div>`}
      </div>
    </div>
  </div>`;
}

export function LinkField({ label, value, onChange }) {
  const [choosing, setChoosing] = useState(false);
  return html`<div class="knob cat-field">
    <span class="knob-label">${label}</span>
    <div class="cat-link">
      ${value
        ? html`<span class=${"cat-linkname" + (value.ok === false ? " broken" : "")} title=${value.ok === false ? "the file this points at is gone" : ""}>
            ${describeLink(value)}${value.ok === false ? " (missing)" : ""}</span>`
        : html`<span class="hint">nothing linked</span>`}
      <button type="button" class="btn tonal small" onClick=${() => setChoosing(true)}>${value ? "change" : "link a file"}</button>
      ${value && html`<button type="button" class="btn text small" onClick=${() => onChange(null)}>clear</button>`}
    </div>
    ${choosing && html`<${LinkDialog} current=${value} onClose=${() => setChoosing(false)}
      onPick=${(link) => { setChoosing(false); onChange(link); }} />`}
  </div>`;
}
